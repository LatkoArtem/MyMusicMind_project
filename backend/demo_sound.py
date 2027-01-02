"""The album of the demo that has real sound: three short tracks made by this code, so nobody else's rights are involved.

python backend/demo_sound.py

Writes the recordings to frontend/public/sound and measures them the way the app measures any music: ffmpeg cuts them into
parts, ReccoBeats and librosa turn the parts into 41 numbers. The numbers go to demo_sound.json. Needs ffmpeg and the network.
"""
import json
from functools import cache
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

HERE = Path(__file__).resolve().parent
RECORDINGS = HERE.parent / "frontend" / "public" / "sound"
NUMBERS = HERE / "demo_sound.json"
RATE, SECONDS = 44100, 60
noise = np.random.RandomState(7).normal  # the same noise every time: the same recording


def hertz(note):
    """note is a MIDI number: 69 is the A of 440 Hz."""
    return 440 * 2 ** ((note - 69) / 12)


def times(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def only(kind, hertz, sound):
    return sosfilt(butter(2, hertz, kind, fs=RATE, output="sos"), sound)


@cache
def string(note, seconds=3.0, bright=3000):
    """A plucked string: a burst of noise goes round a loop as long as the wave and loses its high part (Karplus and Strong)."""
    wanted, count = RATE / hertz(note), int(seconds * RATE)
    loop = round(wanted - 0.5)
    pick = only("lowpass", bright, noise(0, 1, loop))
    back = np.zeros(loop + 2)
    back[0], back[-2:] = 1, -0.498
    sound = lfilter([1], back, np.append(pick - pick.mean(), np.zeros(count - loop)))
    place = np.arange(count)
    sound = np.interp(place * (loop + 0.5) / wanted, place, sound)  # the loop is a whole number of samples, this corrects the pitch
    return sound * np.minimum(1, (seconds - times(seconds)) * 20)


@cache
def wave(note, seconds, soft, attack, release):
    """A note with overtones. The larger soft is, the darker the sound. Three slightly different pitches make it wide."""
    t = times(seconds)
    sound = sum(np.sin(2 * np.pi * k * hertz(note) * bend * t + k * bend * 9) / k ** soft
                for bend in (0.997, 1, 1.003) for k in range(1, 24) if k * hertz(note) < 15000)
    return sound / 3 * np.minimum(1, t / attack) * np.minimum(1, (seconds - t) / release)


def kick():
    t = times(0.4)
    return np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 32)))) * np.exp(-t * 9)


def brush(seconds, low, high):
    return only("bandpass", (low, high), noise(0, 1, int(seconds * RATE))) * np.exp(-times(seconds) * 6 / seconds)


def mix(parts, room, wet, drive=0):
    """parts: (second, loudness, place from -1 on the left to 1 on the right, sound). room: how long the echo lasts, wet: how loud it is.
    drive: how hard the peaks are pressed down, so that the rest gets louder."""
    out = np.zeros((2, SECONDS * RATE))
    for start, loud, place, sound in parts:
        first = int(start * RATE)
        sound = sound[:max(out.shape[1] - first, 0)]
        out[:, first:first + len(sound)] += loud * sound * np.array([[1 - place], [1 + place]]) ** 0.5
    t = times(room * 2)
    for side in out:
        echo = only("lowpass", 4500, noise(0, 1, len(t))) * np.exp(-t * 3.5 / room)
        side += wet * fftconvolve(side, echo / np.sqrt((echo ** 2).sum()))[:len(side)]
    fade = np.minimum(1, np.minimum(times(SECONDS) * 50, (SECONDS - times(SECONDS)) / 4))
    out /= np.abs(out).max()
    if drive:
        out = np.tanh(out * drive)
    return out / np.abs(out).max() * 0.89 * fade


def plucked_strings():
    beat, parts = 60 / 96, []
    chords = [(48, 43, 60, 64, 67), (43, 47, 59, 62, 67), (45, 40, 60, 64, 69), (41, 48, 60, 65, 69)]
    tune = [(76, 79), (74, 71), (72, 76), (77, 72), (79, 76), (74, 79), (76, 72), (69, 72)]
    for bar in range(22):
        low, fifth, *high = chords[bar % 4]
        for step in range(4):  # the thumb keeps the beat on two low strings, the fingers answer between the beats
            when = (bar * 4 + step) * beat
            parts.append((when, 0.95, -0.2, string(fifth if step % 2 else low, 1.6, 2200)))
            parts.append((when + beat / 2 + 0.01 + noise(0, 0.004), 0.4, 0.15, string(high[(step * 2 + bar) % 3], 2, 2600)))
        if bar >= 2:
            first, second = tune[bar % 8]
            parts += [(bar * 4 * beat, 0.6, 0.3, string(first, 3, 4500)), ((bar * 4 + 2) * beat, 0.5, 0.3, string(second, 3, 4500))]
    return mix(parts, 0.9, 0.2)


def four_on_the_floor():
    beat, parts = 60 / 124, []
    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (60, 64, 67, 71), (55, 59, 62, 65)]
    drum, hat, clap = kick(), brush(0.07, 7000, 14000), brush(0.22, 900, 5000)
    for n in range(int((SECONDS - 1) / beat)):
        bar, place = n // 4, n % 4
        chord = chords[bar // 2 % 4]
        parts.append((n * beat, 1.0, 0, drum))
        if bar >= 2:
            parts.append(((n + 0.5) * beat, 0.16, 0.25, hat))
            parts.append(((n + 0.5) * beat, 0.5, 0, wave(chord[0] - 24, beat * 0.45, 1.3, 0.005, 0.05)))
            parts.append(((n + 0.75) * beat, 0.35, 0, wave(chord[0] - 12, beat * 0.22, 1.3, 0.005, 0.04)))
        if bar >= 4:
            parts.append(((n + 0.25) * beat, 0.06, -0.3, hat))
            if place % 2:
                parts.append((n * beat, 0.3, 0, clap))
            for when in ((0, 0.75) if place % 2 == 0 else (0.5,)):
                parts += [((n + when) * beat, 0.13, side, wave(note, 0.2, 1.1, 0.004, 0.12)) for note, side in zip(chord, (-0.5, -0.2, 0.2, 0.5))]
        if bar >= 8 and place == 0:
            parts.append((n * beat, 0.16, 0.1, wave(chord[bar % 4] + 12, beat * 3.5, 1.6, 0.02, 0.4)))
    return mix(parts, 0.5, 0.12, drive=3)


def slow_pads():
    parts = []
    for n, chord in enumerate(((38, 57, 62, 66, 73), (35, 54, 62, 66, 69), (43, 55, 59, 66, 74), (33, 52, 61, 64, 69)) * 2):
        for place, note in zip((0, -0.6, 0.5, -0.2, 0.7), chord):
            parts.append((n * 7.3, 0.5 if note < 50 else 0.24, place, wave(note, 9.5, 2.3, 3, 4)))
        parts.append((n * 7.3 + 3 + noise(0, 0.5), 0.1, 0.4, wave(chord[-1] + 12, 5, 3, 0.4, 4)))
    return mix(parts, 3.5, 0.6)


TRACKS = {"Plucked Strings": plucked_strings, "Four on the Floor": four_on_the_floor, "Slow Pads": slow_pads}


if __name__ == "__main__":
    from pydub import AudioSegment

    import demo
    from features_extractor import extract_features_from_full_track

    demo.ENABLED = False  # in demo mode external.py lets nothing out, and this time ReccoBeats has to hear the recordings
    RECORDINGS.mkdir(parents=True, exist_ok=True)
    numbers = {}
    for song, play in TRACKS.items():
        path = RECORDINGS / f"{song.lower().replace(' ', '-')}.mp3"
        samples = (play().T * 32767).astype(np.int16)
        AudioSegment(samples.tobytes(), sample_width=2, frame_rate=RATE, channels=2).export(path, format="mp3", bitrate="96k")
        numbers[song] = {"file": path.name, "numbers": extract_features_from_full_track(str(path)).tolist()}
        print(song, f"{path.stat().st_size / 1024:.0f} KB", numbers[song]["numbers"][:9])
    NUMBERS.write_text(json.dumps(numbers, indent=1) + "\n", newline="\n")
