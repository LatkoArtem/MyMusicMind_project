import pytest

from conftest import SPOTIFY

# route, Spotify address, one item as Spotify sends it, the same item as the interface gets it
LISTS = [
    ("/liked-songs", "me/tracks", {"track": {"id": "t1"}}, {"track": {"id": "t1"}}),
    ("/playlists", "me/playlists", {"id": "p1", "tracks": {"total": 3}}, {"id": "p1", "tracks": {"total": 3}}),
    ("/playlists", "me/playlists", {"id": "p1", "items": {"total": 3}}, {"id": "p1", "items": {"total": 3}, "tracks": {"total": 3}}),
    ("/playlists", "me/playlists", {"id": "p1"}, {"id": "p1", "tracks": {"total": None}}),
    ("/albums", "me/albums", {"album": {"id": "a1"}}, {"id": "a1"}),
    ("/podcasts", "me/shows", {"show": {"id": "s1"}}, {"id": "s1"}),
    ("/my-episodes", "me/episodes", {"episode": {"id": "e1"}}, {"id": "e1"}),
    ("/albums/a1/tracks", "albums/a1/tracks", {"id": "t1"}, {"id": "t1"}),
    ("/podcasts/s1/episodes", "shows/s1/episodes", {"id": "e1"}, {"id": "e1"}),
]


@pytest.mark.parametrize("path, address, sent, received", LISTS)
def test_every_page_of_a_list_is_collected(ann, net, path, address, sent, received):
    url = f"{SPOTIFY}/{address}"
    net.on(url, lambda query: {"items": [sent], "total": 2, "next": None if "page" in query else f"{url}?page=2"})
    assert ann.get(path).get_json() == {"items": [received, received], "total": 2}
    assert net.calls[-1][2]["headers"] == {"Authorization": "Bearer token-1"}


@pytest.mark.parametrize("path, address, sent, received", LISTS)
def test_spotify_error_is_passed_on(ann, net, path, address, sent, received):
    net.on(f"{SPOTIFY}/{address}", {"error": "limit"}, 429)
    answer = ann.get(path)
    assert answer.status_code == 429
    assert "error" in answer.get_json()


def test_followed_artists(ann, net):
    url = f"{SPOTIFY}/me/following"
    net.on(url, lambda query: {"artists": {"items": [{"id": "r1"}], "total": 2,
                                           "next": None if "after" in query else f"{url}?after=r1"}})
    assert ann.get("/artists").get_json() == {"items": [{"id": "r1"}, {"id": "r1"}], "total": 2}


@pytest.mark.parametrize("path, address", [
    ("/albums/a1", "albums/a1"), ("/artists/r1", "artists/r1"), ("/podcasts/s1", "shows/s1"),
    ("/artists/r1/top-tracks", "artists/r1/top-tracks"),
])
def test_details_are_passed_on(ann, net, path, address):
    net.on(f"{SPOTIFY}/{address}", {"id": "x", "tracks": []})
    assert ann.get(path).get_json() == {"id": "x", "tracks": []}


@pytest.mark.parametrize("tracks, track", [("tracks", "track"), ("items", "item")])
def test_playlist_in_the_old_and_the_2026_form(ann, net, tracks, track):
    net.on(f"{SPOTIFY}/playlists/p1", {"id": "p1", tracks: {"total": 1}})
    net.on(f"{SPOTIFY}/playlists/p1/items", {"items": [{track: {"id": "t1"}}], "total": 1})
    assert ann.get("/playlists/p1").get_json()["tracks"]["total"] == 1
    assert ann.get("/playlists/p1/tracks").get_json() == {"items": [{"track": {"id": "t1"}}], "total": 1}


def test_top_tracks_are_searched_when_spotify_does_not_give_them(ann, net):
    own, foreign = ({"id": f"t{i}", "artists": [{"id": f"r{i}"}]} for i in (1, 2))
    net.on(f"{SPOTIFY}/artists/r1/top-tracks", {}, 403)
    net.on(f"{SPOTIFY}/artists/r1", {"id": "r1", "name": "Ann"})
    net.on(f"{SPOTIFY}/search", {"tracks": {"items": [own, foreign]}})
    assert ann.get("/artists/r1/top-tracks").get_json() == {"tracks": [own]}
