import time

import pytest

from conftest import LASTFM, SPOTIFY


@pytest.mark.parametrize("path, address, limit", [
    ("/spotify/top-artists", "me/top/artists", 20), ("/spotify/top-tracks", "me/top/tracks", 50)])
def test_top_lists(ann, net, path, address, limit):
    net.on(f"{SPOTIFY}/{address}", lambda query: {"items": [query]})
    assert ann.get(path).get_json() == {"items": [{"time_range": "short_term", "limit": limit}]}
    assert ann.get(f"{path}?time_range=long_term&limit=3").get_json() == {"items": [{"time_range": "long_term", "limit": 3}]}


def test_recommendations_are_new_and_do_not_repeat(ann, net):
    net.on(LASTFM, lambda query: {
        "similartracks": {"track": [{"name": n, "artist": {"name": "Bob"}} for n in ("Rain", "Snow", "Snow")]},
        "similarartists": {"artist": [{"name": n} for n in ("Ann", "Bob", "Bob")]},
    })
    found = lambda name: {"id": name, "name": name, "artists": [{"name": "Bob"}], "album": {"id": f"album of {name}"}}
    net.on(f"{SPOTIFY}/search", lambda query: {"tracks": {"items": [found(query["q"].split()[0])]},
                                               "artists": {"items": [{"id": query["q"]}]}})
    library(net)
    answer = ann.post("/spotify/recommendations", json={
        "topTracks": [{"id": "Rain", "name": "Rain", "artists": [{"name": "Bob"}]}],
        "topArtists": [{"id": "Ann", "name": "Ann"}],
    }).get_json()
    assert answer["tracks"] == [found("Snow") | {"because": "Rain"}]
    assert answer["artists"] == [{"id": "Bob", "because": "Ann"}]


def library(net, liked=(), albums=(), playlists={}, followed=()):
    song = lambda name: {"id": f"another id of {name}", "name": name, "artists": [{"name": "Bob"}]}
    net.on(f"{SPOTIFY}/me/tracks", {"items": [{"track": song(name)} for name in liked]})
    net.on(f"{SPOTIFY}/me/albums", {"items": [{"album": {"id": f"album of {name}"}} for name in albums]})
    net.on(f"{SPOTIFY}/me/playlists", {"items": [{"id": key} for key in playlists]})
    for key, names in playlists.items():
        net.on(f"{SPOTIFY}/playlists/{key}/items", {"items": [{"item": song(name)} for name in names] + [{"item": None}]})
    net.on(f"{SPOTIFY}/me/following", {"artists": {"items": [{"id": name} for name in followed]}})


def test_what_is_already_in_the_library_is_not_new(ann, net):
    """A liked song, a song of a saved album and a song of a playlist are left out, also under another id. So are followed artists."""
    names = ["Liked", "Saved", "Listed", "Heard", "New"]
    net.on(LASTFM, lambda query: {"similartracks": {"track": [{"name": n, "artist": {"name": "Bob"}} for n in names]},
                                  "similarartists": {"artist": [{"name": n} for n in ("Followed", "Stranger")]}})
    net.on(f"{SPOTIFY}/search", lambda query: {
        "tracks": {"items": [{"id": "x", "name": query["q"].split()[0], "artists": [{"name": "Bob"}], "album": {"id": f"album of {query['q'].split()[0]}"}}]},
        "artists": {"items": [{"id": query["q"]}]}})
    library(net, liked=["Liked"], albums=["Saved"], playlists={"p1": ["Listed"]}, followed=["Followed"])
    # the top is longer than the 25 tracks that lead to new music, and all of it is known
    top = [{"id": str(n), "name": f"Top {n}", "artists": [{"name": "Bob"}]} for n in range(30)] + [{"id": "31", "name": "Heard", "artists": [{"name": "Bob"}]}]
    answer = ann.post("/spotify/recommendations", json={"topTracks": top, "topArtists": [{"id": "a", "name": "Ann"}]}).get_json()
    assert [track["name"] for track in answer["tracks"]] == ["New"]
    assert [artist["id"] for artist in answer["artists"]] == ["Stranger"]


def new_song(net):
    """Last.fm and the search of Spotify know one song close to the top: New."""
    net.on(LASTFM, {"similartracks": {"track": [{"name": "New", "artist": {"name": "Bob"}}]}})
    net.on(f"{SPOTIFY}/search", {"tracks": {"items": [{"id": "x", "name": "New", "artists": [{"name": "Bob"}], "album": {"id": "album of New"}}]}})


TOP = {"topTracks": [{"id": "1", "name": "Top", "artists": [{"name": "Bob"}]}], "topArtists": []}


def test_a_short_wait_that_spotify_asks_for_is_kept(ann, net, monkeypatch):
    """Without the second request the liked songs would look empty, and a liked song would be called new."""
    slept = []
    monkeypatch.setattr(time, "sleep", slept.append)
    new_song(net)
    library(net)
    liked = {"items": [{"track": {"id": "another id", "name": "New", "artists": [{"name": "Bob"}]}}]}
    net.on_each(f"{SPOTIFY}/me/tracks", ({"error": "slow down"}, 429, {"Retry-After": "3"}), (liked, 200))
    assert ann.post("/spotify/recommendations", json=TOP).get_json()["tracks"] == []
    assert slept == [3]


@pytest.mark.parametrize("part", ["me/tracks", "me/albums", "me/playlists", "me/following", "playlists/p1/items"])
@pytest.mark.parametrize("status, headers", [(429, {"Retry-After": "80000"}), (429, {}), (500, {})])
def test_nothing_is_called_new_when_a_part_of_the_library_is_unknown(ann, net, part, status, headers):
    new_song(net)
    library(net, playlists={"p1": []})
    net.on(f"{SPOTIFY}/{part}", {"error": "no"}, status, headers)
    answer = ann.post("/spotify/recommendations", json=TOP)
    assert (answer.status_code, answer.get_json()) == (status, {"error": f"Spotify answered {status}"})


@pytest.mark.parametrize("status", [429, 500])
def test_a_refused_search_is_not_an_empty_one(ann, net, status):
    new_song(net)
    library(net)
    net.on(f"{SPOTIFY}/search", {"error": "no"}, status)
    assert ann.post("/spotify/recommendations", json=TOP).status_code == status


def test_one_page_waits_for_spotify_only_so_long(ann, net, monkeypatch):
    """Spotify lets every second search through. What was found before the patience ended is shown."""
    slept = []
    monkeypatch.setattr(time, "sleep", slept.append)
    net.on(LASTFM, lambda query: {"similartracks": {"track": [{"name": f"{query['track']}{n}", "artist": {"name": "Bob"}} for n in range(5)]}})
    library(net)
    song = lambda query: {"tracks": {"items": [{"id": query["q"], "name": query["q"], "artists": [{"name": "Bob"}], "album": {"id": "new"}}]}}
    net.on_each(f"{SPOTIFY}/search", *[({"error": "slow down"}, 429, {"Retry-After": "7"}), (song, 200)] * 30)
    top = [{"id": str(n), "name": f"Top {n} ", "artists": [{"name": "Bob"}]} for n in range(25)]
    answer = ann.post("/spotify/recommendations", json={"topTracks": top, "topArtists": []})
    assert slept == [7] * 4 and len(answer.get_json()["tracks"]) == 4


def test_a_playlist_that_spotify_hides_does_not_stop_the_search(ann, net):
    new_song(net)
    library(net, playlists={"p1": []})
    net.on(f"{SPOTIFY}/playlists/p1/items", {"error": "no"}, 404)
    assert [track["name"] for track in ann.post("/spotify/recommendations", json=TOP).get_json()["tracks"]] == ["New"]
