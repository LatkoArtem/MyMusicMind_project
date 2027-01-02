"""The way from a song to 41 numbers. YouTube and ReccoBeats are replaced, and the parts of a song are written
as WAV and not as MP3, so that the tests do not need ffmpeg."""
import io
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile
import yt_dlp
from pydub import AudioSegment

import demo
from features_extractor import extract_features_from_full_track, extract_low_level_features, split_audio_to_chunks
from yt_download_audio import download_audio

RECCOBEATS = "https://api.reccobeats.com/v1/analysis/audio-features"
NAMES = ["acousticness", "danceability", "energy", "instrumentalness", "liveness", "loudness", "speechiness", "tempo", "valence"]
RATE = 22050


def tone(hertz, seconds):
    return 0.5 * np.sin(2 * np.pi * hertz * np.arange(RATE * seconds) / RATE)


def reply(first):
    """Nine numbers, each different, sent in another order than the project keeps them."""
    return {name: first + i for i, name in reversed(list(enumerate(NAMES)))}


@pytest.fixture
def wav(monkeypatch):
    export = AudioSegment.export
    monkeypatch.setattr(AudioSegment, "export", lambda part, path, format: export(part, path, format="wav"))


@pytest.fixture
def song(tmp_path, wav):
    """A mono song of 100 seconds. The middle 90 seconds are three tones: A, C and E."""
    path = tmp_path / "song.wav"
    soundfile.write(path, np.concatenate([tone(100, 5), tone(440, 30), tone(261.63, 30), tone(329.63, 30), tone(100, 5)]), RATE)
    return path


def test_song_becomes_the_mean_of_three_parts(song, net):
    net.on_each(RECCOBEATS, (reply(0), 200), (reply(3), 200), (reply(12), 200))
    numbers = extract_features_from_full_track(str(song))
    assert len(numbers) == 41
    assert numbers[:9].tolist() == [5 + i for i in range(9)]  # (0 + 3 + 12) / 3, in the order of NAMES

    parts = [soundfile.read(io.BytesIO(call[2]["files"]["audioFile"])) for call in net.calls]
    assert [len(sound) / rate for sound, rate in parts] == [30, 30, 30]
    assert [np.abs(np.fft.rfft(sound[:, 0])).argmax() / 30 for sound, _ in parts] == pytest.approx([440, 261.63, 329.63], abs=0.1)
    assert [sound.shape[1] for sound, _ in parts] == [2, 2, 2]  # ReccoBeats refuses mono
    assert os.listdir(song.parent) == ["song.wav"]


def test_short_song_is_sent_whole(song, net):
    soundfile.write(song, tone(440, 10), RATE)
    net.on(RECCOBEATS, reply(1))
    assert extract_features_from_full_track(str(song))[:9].tolist() == [1 + i for i in range(9)]
    assert len(net.calls) == 1


def test_part_without_an_answer_is_left_out(song, net):
    net.on_each(RECCOBEATS, ({}, 429), (reply(0), 200), ({}, 400), (reply(4), 200))  # asked again after 429, not after 400
    assert extract_features_from_full_track(str(song))[:9].tolist() == [2 + i for i in range(9)]
    assert len(net.calls) == 4


def test_song_that_reccobeats_does_not_accept(song, net):
    net.on(RECCOBEATS, {}, 400)
    assert extract_features_from_full_track(str(song)) is None
    assert os.listdir(song.parent) == ["song.wav"]


def test_librosa_reads_a_real_sound(tmp_path):
    soundfile.write(tmp_path / "a4.wav", tone(440, 3), RATE)
    numbers = extract_low_level_features(tmp_path / "a4.wav")
    mfcc, chroma, contrast = numbers[:13], numbers[13:25], numbers[25:]
    assert (len(mfcc), len(chroma), len(contrast)) == (13, 12, 7)
    assert chroma.argmax() == 9  # 440 Hz is the note A, the tenth of the twelve that start from C


@pytest.mark.parametrize("name", demo.RECORDED)
def test_numbers_of_the_demo_belong_to_its_recordings(tmp_path, wav, name):
    """librosa counts its 32 numbers anew from the published file. They were saved from MP3 parts, so they differ a little."""
    sound, rate = soundfile.read(Path(__file__).parents[2] / "frontend" / "public" / "sound" / demo.RECORDED[name]["file"])
    soundfile.write(tmp_path / "song.wav", sound, rate)
    numbers = np.mean([extract_low_level_features(part) for part in split_audio_to_chunks(str(tmp_path / "song.wav"))], axis=0)
    saved = demo.RECORDED[name]["numbers"]
    assert len(saved) == 41 and round(len(sound) / rate) == 60
    assert np.abs(numbers[1:] - saved[10:]).max() < 3 and abs(numbers[0] - saved[9]) < 15


class YouTube(yt_dlp.YoutubeDL):
    """The real yt-dlp chooses the name of the file, by the rules for Windows. Only the download is replaced."""
    asked, has_the_song = [], True

    def __init__(self, options):
        super().__init__(options | {"windowsfilenames": True})

    def download(self, queries):
        self.asked.extend(queries)
        if not self.has_the_song:
            raise yt_dlp.utils.DownloadError("not found")
        path = self.prepare_filename({"id": "1", "title": "A video", "ext": "webm"})
        with open(yt_dlp.utils.replace_extension(path, "mp3", "webm"), "wb") as file:
            file.write(b"sound")


@pytest.mark.parametrize("song, artist", [("Losing My Religion", "R.E.M."), ("Back/Black", "AC/DC"), ("100% Pure Love", "fun.")])
def test_download_searches_by_song_and_artist(tmp_path, monkeypatch, song, artist):
    monkeypatch.setattr(yt_dlp, "YoutubeDL", YouTube)
    path = download_audio(song, artist, str(tmp_path))
    assert YouTube.asked[-1] == f"ytsearch1:{song} {artist} audio"
    assert os.listdir(tmp_path) == [os.path.basename(path)] == ["audio.mp3"]


def test_song_that_is_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(yt_dlp, "YoutubeDL", YouTube)
    monkeypatch.setattr(YouTube, "has_the_song", False)
    assert download_audio("Silence", "Nobody", str(tmp_path)) is None
