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
