import pytest

from conftest import SPOTIFY, sign_in

TRACK = {"id": "t1", "name": "Rain", "artists": [{"name": "Ann"}, {"name": "Bob"}], "album": {"images": [{"url": "c.jpg"}]}}
ALBUM = {"id": "a1", "name": "Drops", "artists": [{"name": "Ann"}], "images": []}
RATING = {"spotify_id": "t1", "type": "track", "name": "Rain", "scores": [7, 8, 9, 6, 5], "finalScore": 53}


@pytest.fixture
def spotify(net):
    net.on(f"{SPOTIFY}/tracks/t1", TRACK)
    net.on(f"{SPOTIFY}/albums/a1", ALBUM)
    net.on(f"{SPOTIFY}/search", lambda query: {"tracks": {"items": [TRACK]}, "albums": {"items": [ALBUM]}})
    return net


def test_rating_is_saved_and_changed(ann, spotify):
    rating_id = ann.post("/api/ratings", json=RATING).get_json()["id"]
    assert ann.get("/api/ratings").get_json() == [{
        "id": rating_id, "name": "Rain", "type": "track", "artist": "Ann, Bob", "scores": [7, 8, 9, 6, 5],
        "total_score": 53, "coverUrl": "c.jpg", "spotify_id": "t1"}]
    ann.patch(f"/api/ratings/{rating_id}", json={"scores": [1, 1, 1, 1, 1], "totalScore": 6})
    changed = ann.get("/api/ratings").get_json()[0]
    assert (changed["scores"], changed["total_score"]) == ([1, 1, 1, 1, 1], 6)


def test_ratings_belong_to_their_author(app, ann, spotify):
    rating_id = ann.post("/api/ratings", json=RATING).get_json()["id"]
    bob = app.test_client()
    sign_in(bob, spotify, account_id="acc-bob")
    assert bob.get("/api/ratings").get_json() == []
    assert bob.patch(f"/api/ratings/{rating_id}", json={"scores": [1, 1, 1, 1, 1], "totalScore": 6}).status_code == 403
    assert app.test_client().patch(f"/api/ratings/{rating_id}", json={}).status_code == 401


def test_two_people_rate_the_same_track(app, ann, spotify):
    bob = app.test_client()
    sign_in(bob, spotify, account_id="acc-bob")
    for person in (ann, bob):
        assert person.post("/api/ratings", json=RATING).status_code == 200
        assert len(person.get("/api/ratings").get_json()) == 1


def test_rating_again_changes_the_old_mark(ann, spotify):
    first = ann.post("/api/ratings", json=RATING).get_json()["id"]
    second = ann.post("/api/ratings", json=RATING | {"finalScore": 60}).get_json()["id"]
    assert first == second
    assert [r["total_score"] for r in ann.get("/api/ratings").get_json()] == [60]


@pytest.mark.parametrize("change", [
    {"scores": [11, 1, 1, 1, 1]}, {"scores": [1, 1]}, {"scores": "12345"}, {"finalScore": 1000}, {"finalScore": None},
    {"type": "../me"}, {"spotify_id": ""}])
def test_broken_rating_is_refused(ann, spotify, change):
    calls = len(spotify.calls)
    assert ann.post("/api/ratings", json=RATING | change).status_code == 400
    assert len(spotify.calls) == calls


def test_rating_needs_an_existing_item(ann, spotify):
    spotify.on(f"{SPOTIFY}/tracks/t1", {}, 404)
    assert ann.post("/api/ratings", json=RATING).status_code == 404
    assert ann.get("/api/ratings").get_json() == []


def test_search_and_item(ann, spotify):
    rain = {"id": "t1", "name": "Rain", "artist": "Ann, Bob", "coverUrl": "c.jpg"}
    drops = {"id": "a1", "name": "Drops", "artist": "Ann", "coverUrl": ""}
    assert ann.get("/api/search?query=x").get_json() == {"tracks": [rain]}
    assert ann.get("/api/search?type=album&query=x").get_json() == {"albums": [drops]}
    assert ann.get("/api/search?query=").get_json() == {"tracks": []}
    assert ann.get("/api/track/t1").get_json() == rain
    assert ann.get("/api/album/a1").get_json() == drops
    assert ann.get("/api/playlist/p1").status_code == 400
