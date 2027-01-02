"""The demo must open every page without keys and without a single request to the network."""
import base64
import json
from itertools import combinations
from xml.etree import ElementTree

import pytest

import covers
import demo
from calculate_consistency_score import calculate_consistency_score


@pytest.fixture
def visitor(client, net, monkeypatch):
    monkeypatch.setattr(demo, "ENABLED", True)
    yield client
    assert net.calls == []


def get(client, path):
    answer = client.get(path)
    assert answer.status_code == 200, path
    return answer.get_json()


def test_visitor_is_signed_in_and_told_that_it_is_a_demo(visitor):
    profile = get(visitor, "/profile")
    assert (profile["demo"], profile["display_name"], profile["id"]) == (True, "Demo Listener", "demo")


@pytest.mark.parametrize("path", ["liked-songs", "playlists", "albums", "artists", "podcasts", "my-episodes"])
def test_library_is_full(visitor, path):
    assert get(visitor, f"/{path}")["total"] >= 2


def test_every_album_and_playlist_is_analysed(visitor):
    for kind in ("album", "playlist"):
        for item in get(visitor, f"/{kind}s")["items"]:
            assert get(visitor, f"/{kind}s/{item['id']}")["name"] == item["name"]
            tracks = get(visitor, f"/{kind}s/{item['id']}/tracks")["items"]
            result = get(visitor, f"/analyze_{kind}/{item['id']}")
            assert len(result["track_names"]) == len(tracks)
            assert len(set(result["track_clusters"])) > 1
            assert 0 < result["consistency_score"] < 1


def test_number_of_groups_follows_the_sound(visitor):
    """The two pictures in the README: four groups in the playlist, two in the album."""
    groups = lambda path: len(set(get(visitor, path)["track_clusters"]))
    assert groups(f"/analyze_playlist/{demo.ref('Late Shift')}") == 4
    assert groups(f"/analyze_album/{demo.ref('Paper Weather')}") == 2


def test_every_artist_page(visitor):
    for artist in get(visitor, "/artists")["items"]:
        name = artist["name"]
        assert get(visitor, f"/artists/{artist['id']}/top-tracks")["tracks"]
        assert "invented" in get(visitor, f"/artist_info/name/{name}")["bio"]
        assert get(visitor, f"/artist_latest_release/{name}")["release_date"] >= "2022"
        assert len(get(visitor, f"/similar_artists/{name}")) >= 2
        genres = get(visitor, f"/genre_evolution/{name}")
        assert len(genres) == 3 and all(year["genres"] for year in genres.values())


def test_podcasts(visitor):
    for show in get(visitor, "/podcasts")["items"]:
        assert get(visitor, f"/podcasts/{show['id']}")["name"] == show["name"]
        assert get(visitor, f"/podcasts/{show['id']}/episodes")["total"] == show["total_episodes"]


def test_lyrics_and_topics(visitor):
    for song, (verse, *topics) in demo.VERSES.items():
        artist = demo.ALBUMS[demo.ALBUM_OF[song]][0]
        answer = visitor.get("/get_lyrics", query_string={"song": song, "artist": artist}).get_json()
        assert answer["lyrics"] == verse
        assert [len(words.split(", ")) for words in topics] == [3, 3]
    for language, words in zip(("en", "uk"), topics):
        assert visitor.post("/analyze_lyrics", json={"lyrics": verse, "language": language}).get_json()["topics"] == words.split(", ")
    assert visitor.get("/get_lyrics?song=Tunnel&artist=Harbour Static").status_code == 404


def test_ratings_and_search(visitor):
    assert len(get(visitor, "/api/ratings")) == len(demo.RATED)
    found = get(visitor, "/api/search?query=neon")["tracks"][0]
    assert found["name"] == "Neon Umbrella"
    assert get(visitor, f"/api/track/{found['id']}") == found
    assert get(visitor, "/api/search?type=album&query=slow")["albums"][0]["name"] == "Slow Satellites"
    assert get(visitor, "/api/search?query=aunt veras  orchard")["tracks"] == []
    assert get(visitor, "/api/search?query=Osmo aunt veras")["tracks"][0]["name"] == "Aunt Vera's Piano"  # any order, no apostrophe


def test_tops_and_recommendations(visitor):
    tops = {period: get(visitor, f"/spotify/top-tracks?time_range={period}")["items"] for period in ("short_term", "long_term")}
    assert tops["short_term"][0]["name"] != tops["long_term"][0]["name"]
    artists = get(visitor, "/spotify/top-artists")["items"]
    answer = visitor.post("/spotify/recommendations", json={"topTracks": tops["short_term"], "topArtists": artists}).get_json()
    assert answer["tracks"] and answer["artists"]
    library = {demo.ref(s) for s in demo.LIKED} | {demo.ref(s) for *_, saved, songs in demo.ALBUMS.values() if saved for s, _ in songs} | {demo.ref(s) for _, songs in demo.PLAYLISTS.values() for s in songs}
    assert len(answer["tracks"]) >= 6 and not {t["id"] for t in answer["tracks"]} & library
    assert all(track["because"] in demo.TOP_TRACKS for track in answer["tracks"])
    assert not {a["id"] for a in answer["artists"]} & {a["id"] for a in artists}
    for track in answer["tracks"]:  # "like Kitchen Light" stands next to the chart, so both songs have to sound alike: danceability, energy and mood
        own, like = demo.features(track["id"]), demo.features(demo.ref(track["because"]))
        assert max(abs(own - like)[[1, 2, 8]]) < 0.2, (track["name"], track["because"])


def test_even_the_least_similar_songs_get_69_percent():
    """The README warns about this narrow scale."""
    songs = [demo.features(demo.ref(song)) for song in demo.MOOD_OF]
    assert round(100 * min(calculate_consistency_score(pair) for pair in combinations(songs, 2))) == 69


def test_an_album_with_real_sound(visitor):
    album = next(a for a in get(visitor, "/albums")["items"] if a["name"] == "Made of Numbers")
    tracks = get(visitor, f"/albums/{album['id']}/tracks")["items"]
    assert [track["recording"] for track in tracks] == ["plucked-strings.mp3", "four-on-the-floor.mp3", "slow-pads.mp3"]
    analysed = get(visitor, f"/analyze_album/{album['id']}")["track_features"]
    assert [track["features"][:9] for track in analysed] == [demo.RECORDED[track["name"]]["numbers"][:9] for track in tracks]
    assert "recording" not in demo.track("Kitchen Light")


def test_every_name_has_its_own_picture():
    """The pictures are drawn by code. The interface reads their main color, so each one has to be a whole SVG with a size."""
    albums = [demo.album(name)["images"][0]["url"] for name in demo.ALBUMS]
    others = [make(name)["images"][0]["url"] for make, names in ((demo.playlist, demo.PLAYLISTS), (demo.podcast, demo.SHOWS), (demo.artist, demo.ARTISTS)) for name in names]
    assert len(set(albums + others)) == len(albums + others)
    assert covers.cover("Barn Tapes") == covers.cover("Barn Tapes") != covers.cover("Bass Notes")
    for url in albums + others + [covers.cover("Demo Listener", person=True)[0]["url"]]:
        picture = ElementTree.fromstring(base64.b64decode(url.removeprefix("data:image/svg+xml;base64,")))
        assert picture.get("width") == picture.get("height") == "400" and len(picture) > 3


def test_a_playlist_shows_the_records_of_its_first_songs():
    picture = ElementTree.fromstring(base64.b64decode(demo.playlist("Late Shift")["images"][0]["url"].split(",")[1]))
    assert len(picture) == 4 and all(part.tag.endswith("svg") for part in picture)


def test_demo_names_are_unique():
    names = [*demo.MOOD_OF, *demo.ARTISTS]
    ids = [demo.ref(name) for name in names]
    assert len(set(ids)) == len(ids)
    assert json.dumps(demo.album("Paper Weather"))
