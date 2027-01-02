import pytest

from conftest import LASTFM, SPOTIFY


def artist(name, followers=9000, **extra):
    return {"id": f"id-{name}", "name": name, "followers": {"total": followers}, "images": [{"url": f"{name}.jpg"}],
            "external_urls": {"spotify": f"spotify/{name}"}, **extra}


def search(net, *found):
    net.on(f"{SPOTIFY}/search", lambda query: {"artists": {"items": [
        a for a in found if query["q"].lower() in a["name"].lower()]}})


def test_similar_artists(ann, net):
    names = ["Rain", "Small", "rain", "Nobody"]
    net.on(LASTFM, {"similarartists": {"artist": [{"name": n} for n in names]}})
    search(net, artist("Rain Choir"), artist("Rain"), artist("Small", followers=10))
    assert ann.get("/similar_artists/Ann").get_json() == [
        {"id": "id-Rain", "name": "Rain", "spotify_url": "spotify/Rain", "image": "Rain.jpg"}]


def test_similar_artists_without_followers(ann, net):
    """Keys made after February 2026 get no followers from Spotify."""
    new_form = artist("Rain")
    del new_form["followers"]
    net.on(LASTFM, {"similarartists": {"artist": [{"name": "Rain"}]}})
    search(net, new_form)
    assert [a["name"] for a in ann.get("/similar_artists/Ann").get_json()] == ["Rain"]
    assert ann.get("/artist_info/name/Rain").get_json()["followers"] is None


def test_similar_artists_unknown_to_lastfm(ann, net):
    net.on(LASTFM, {"error": 6})
    assert ann.get("/similar_artists/Ann").status_code == 404


@pytest.mark.parametrize("path", ["id/id-Rain", "name/rain"])
def test_artist_info(ann, net, path):
    net.on(f"{SPOTIFY}/artists/id-Rain", artist("Rain"))
    search(net, artist("Rain Choir"), artist("Rain"))
    net.on(LASTFM, {"artist": {"bio": {"content": 'Sings <b>loud</b>. <a href="#">Read more on Last.fm</a> licence'}}})
    assert ann.get(f"/artist_info/{path}").get_json() == {
        "name": "Rain", "image": "Rain.jpg", "followers": 9000, "bio": "Sings loud.", "spotify_url": "spotify/Rain"}


def test_artist_info_errors(ann, net):
    search(net)
    assert ann.get("/artist_info/name/ghost").status_code == 404
    assert ann.get("/artist_info/colour/red").status_code == 400


def album(name, date):
    return {"id": f"id-{name}", "name": name, "release_date": date, "album_type": "album",
            "external_urls": {"spotify": f"spotify/{name}"}, "images": []}


def test_latest_release_compares_dates_of_any_precision(ann, net):
    search(net, artist("Rain"))
    net.on(f"{SPOTIFY}/artists/id-Rain/albums", {"items": [album("old", "2019"), album("new", "2024-05"), album("mid", "2023-12-31")]})
    assert ann.get("/artist_latest_release/Rain").get_json() == {
        "id": "id-new", "name": "new", "release_date": "2024-05", "release_type": "album", "spotify_url": "spotify/new", "image": None}


def test_genre_evolution_counts_each_song_once_a_year(ann, net):
    search(net, artist("Rain"))
    net.on(f"{SPOTIFY}/artists/id-Rain/albums", {"items": [album("b", "2021-03-01"), album("a", "2020"), album("c", "2021")]})
    for name, songs in {"a": ["One"], "b": ["Two", "Three"], "c": ["two ", "Four"]}.items():
        net.on(f"{SPOTIFY}/albums/id-{name}/tracks", {"items": [{"name": s} for s in songs]})
    tags = {"One": ["Rock"], "Two": ["Pop", "seen live"], "Three": ["Pop", "Folk"], "Four": []}
    net.on(LASTFM, lambda query: {"toptags": {"tag": [{"name": n} for n in tags[query["track"].strip().capitalize()]]}})
    assert ann.get("/genre_evolution/Rain").get_json() == {
        "2020": {"totalTracks": 1, "genres": {"Rock": 1}},
        "2021": {"totalTracks": 3, "genres": {"Pop": 2, "Folk": 1}},
    }


def test_years_are_not_counted_from_a_part_of_the_albums(ann, net):
    search(net, artist("Rain"))
    net.on(f"{SPOTIFY}/artists/id-Rain/albums", {"items": [album("a", "2020"), album("b", "2021")]})
    net.on(f"{SPOTIFY}/albums/id-a/tracks", {"items": [{"name": "One"}]})
    net.on(f"{SPOTIFY}/albums/id-b/tracks", {"error": "no"}, 503)
    net.on(LASTFM, {})
    assert ann.get("/genre_evolution/Rain").status_code == 503


def test_name_with_a_slash(ann, net):
    search(net, artist("AC/DC"))
    net.on(f"{SPOTIFY}/artists/id-AC/DC/albums", {"items": [album("Powerage", "1978")]})
    net.on(f"{SPOTIFY}/albums/id-Powerage/tracks", {"items": [{"name": "Sin City"}]})
    net.on(LASTFM, {"similarartists": {"artist": [{"name": "AC/DC"}]}})
    assert ann.get("/similar_artists/AC%2FDC").get_json()[0]["name"] == "AC/DC"
    assert ann.get("/artist_info/name/AC%2FDC").get_json()["name"] == "AC/DC"
    assert ann.get("/artist_latest_release/AC%2FDC").get_json()["name"] == "Powerage"
    assert ann.get("/genre_evolution/AC%2FDC").get_json() == {"1978": {"totalTracks": 1, "genres": {}}}


@pytest.mark.parametrize("path", ["/artist_latest_release/ghost", "/genre_evolution/ghost"])
def test_unknown_artist(ann, net, path):
    search(net)
    assert ann.get(path).status_code == 404
