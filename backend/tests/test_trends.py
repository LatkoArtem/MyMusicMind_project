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
    net.on(f"{SPOTIFY}/search", lambda query: {"tracks": {"items": [{"id": query["q"].split()[0]}]},
                                               "artists": {"items": [{"id": query["q"]}]}})
    answer = ann.post("/spotify/recommendations", json={
        "user_id": 1, "spotifyAccessToken": "token-1",
        "topTracks": [{"id": "Rain", "name": "Rain", "artists": [{"name": "Ann"}]}],
        "topArtists": [{"id": "Ann", "name": "Ann"}],
    }).get_json()
    assert (answer["tracks"], answer["artists"]) == ([{"id": "Snow"}], [{"id": "Bob"}])
