import os

import numpy as np
import pytest

from calculate_consistency_score import calculate_consistency_score, calculate_mean_feature_vector
from cluster_tracks import analyze_tracks, classify_track_multi
from conftest import SPOTIFY
from models import AlbumTrackFeature, AnalyzedAlbum, AnalyzedPlaylist

CALM = [0.9, 0.2, 0.1, 0.0, 0.1, -25.0, 0.04, 70.0, 0.2] + [0.0] * 32
LOUD = [0.0, 0.8, 0.9, 0.0, 0.1, -4.0, 0.1, 150.0, 0.9] + [0.0] * 32


def near(vector, step):
    return [value + step * 0.001 for value in vector]


def track(name, **extra):
    return {"id": f"id-{name}", "name": name, "artists": [{"name": "Ann"}], **extra}


@pytest.fixture
def album(audio, net):
    names = ["calm 1", "calm 2", "calm 3", "loud 1", "loud 2", "loud 3"]
    audio.vectors = {n: near(CALM if "calm" in n else LOUD, i) for i, n in enumerate(names)}
    tracks = [track(n) for n in names]
    net.on(f"{SPOTIFY}/albums/a1/tracks", {"items": tracks + tracks[:1], "next": None})
    return names


def test_album_is_grouped_by_sound(ann, album):
    answer = ann.get("/analyze_album/a1").get_json()
    clusters = answer["track_clusters"]
    assert answer["track_names"] == album
    assert len(set(clusters[:3])) == len(set(clusters[3:])) == 1 and clusters[0] != clusters[3]
    assert [t["cluster"] for t in answer["track_features"]] == clusters
    assert answer["track_features"][0]["tags"] == classify_track_multi(CALM[:9])
    assert answer["track_features"][5]["tags"] == classify_track_multi(LOUD[:9])
    assert answer["feature_vector"][0] == pytest.approx(0.4525, abs=1e-4)
    assert 0 < answer["consistency_score"] < 1
    assert answer["cached"] is False
    assert os.listdir("audio_temp") == []


def test_second_analysis_comes_from_the_database(ann, album, net):
    first = ann.get("/analyze_album/a1").get_json()
    calls = len(net.calls)
    second = ann.get("/analyze_album/a1").get_json()
    assert second.pop("cached") is True and first.pop("cached") is False
    order = lambda t: t["track_id"]
    assert sorted(second.pop("track_features"), key=order) == sorted(first.pop("track_features"), key=order)
    assert second["consistency_score"] == first["consistency_score"]
    assert second["feature_vector"] == first["feature_vector"]
    assert len(net.calls) == calls


def test_names_and_numbers_stay_in_step_when_a_track_has_no_audio(ann, album, audio):
    del audio.vectors["calm 2"]
    answer = ann.get("/analyze_album/a1").get_json()
    assert answer["track_names"] == ["calm 1", "calm 3", "loud 1", "loud 2", "loud 3"]
    assert {t["track_name"]: t["features"][0] > 0.5 for t in answer["track_features"]} == {
        "calm 1": True, "calm 3": True, "loud 1": False, "loud 2": False, "loud 3": False}


def test_album_without_audio(ann, net, audio):
    net.on(f"{SPOTIFY}/albums/a1/tracks", {"items": [track("silent")], "next": None})
    answer = ann.get("/analyze_album/a1")
    assert (answer.status_code, answer.get_json()) == (400, {"error": "No audio features extracted"})
    assert AnalyzedAlbum.query.count() == AlbumTrackFeature.query.count() == 0


def test_playlist_is_analysed_up_to_its_fiftieth_track(ann, net, audio):
    tracks = [track(f"n{i}") for i in range(55)]
    audio.vectors = {t["name"]: near(CALM, i) for i, t in enumerate(tracks)}
    unusable = [{"track": None}, {"track": {"id": None, "name": "local file"}}, {"track": tracks[0]}]  # the last one is a repeat
    items = [{"track": tracks[0]}, *unusable, *({"track": t} for t in tracks[1:])]
    net.on(f"{SPOTIFY}/playlists/p1/items", {"items": items, "next": None})
    answer = ann.get("/analyze_playlist/p1").get_json()
    assert answer["track_names"] == [f"n{i}" for i in range(50)]
    assert len(answer["track_features"]) == len(answer["track_clusters"]) == 50
    assert AnalyzedPlaylist.query.one().consistency_score == answer["consistency_score"]


@pytest.mark.parametrize("path, address", [
    ("/analyze_album/a1", "albums/a1/tracks"), ("/analyze_playlist/p1", "playlists/p1/items")])
def test_spotify_does_not_give_the_tracks(ann, net, path, address):
    net.on(f"{SPOTIFY}/{address}", {}, 404)
    assert ann.get(path).status_code == 400


def test_consistency_of_equal_opposite_and_single_tracks():
    lowest = [0] * 5 + [-60, 0, 40, 0, -600, -300, -200, -150] + [-120] * 9 + [0] * 12 + [10] * 7
    highest = [1] * 5 + [0, 1, 250, 1, 200, 300, 200, 150] + [120] * 9 + [1] * 12 + [60] * 7
    assert calculate_consistency_score([CALM]) == 1.0
    assert calculate_consistency_score([CALM, CALM]) == 1.0
    assert calculate_consistency_score([lowest, highest]) == 0.0
    assert calculate_consistency_score([lowest, lowest, highest]) == pytest.approx(1 / 3, abs=1e-4)


def test_mean_vector_keeps_the_original_scale():
    assert calculate_mean_feature_vector([[0.0, -10.0], [1.0, -20.0]]) == [0.5, -15.0]


def test_one_or_two_tracks_make_one_group():
    assert [t["cluster"] for t in analyze_tracks(np.array([CALM, LOUD]))] == [0, 0]


def test_tags_follow_the_numbers():
    assert classify_track_multi(CALM[:9]) == [
        "Acoustic / Unplugged", "Low Energy / Mellow", "Very Quiet / Ambient", "Not Danceable",
        "Slow / Relaxed Tempo", "Melancholic / Soft Sadness", "Ambient / Chill / Calm", "Meditative / Background Music",
    ]
    assert classify_track_multi(LOUD[:9]) == [
        "High Energy / Intense", "Very Loud / Club-Level", "Groovy / Danceable", "Upbeat / Workout Suitable",
        "Very Happy / Joyful", "Workout / Cardio / Running",
    ]


def test_groups_and_tags_use_only_the_first_nine_numbers():
    others = [[(-1) ** i * 100.0] * 32 for i in range(6)]  # these split the tracks into odd and even
    tracks = np.array([near(CALM if i < 3 else LOUD, i)[:9] + others[i] for i in range(6)])
    result = analyze_tracks(tracks)
    groups = [t["cluster"] for t in result]
    assert len(set(groups[:3])) == len(set(groups[3:])) == 1 and groups[0] != groups[3]
    assert [t["tags"] for t in result] == [classify_track_multi(CALM[:9])] * 3 + [classify_track_multi(LOUD[:9])] * 3


def test_equal_tracks_are_one_group():
    assert [t["cluster"] for t in analyze_tracks(np.array([CALM] * 4))] == [0, 0, 0, 0]
