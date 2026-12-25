from urllib.parse import parse_qs, urlsplit

import pytest

from conftest import SPOTIFY, TOKEN_URL, sign_in
from models import User


def test_login_sends_the_user_to_spotify(client):
    url = urlsplit(client.get("/login").location)
    query = parse_qs(url.query)
    assert url.netloc == "accounts.spotify.com"
    assert query["client_id"] == ["client"]
    assert query["redirect_uri"] == ["http://127.0.0.1:5000/callback"]
    assert "user-library-read" in query["scope"][0]


def test_sign_in_creates_the_user_once(client, app, net):
    sign_in(client, net)
    sign_in(client, net)
    assert User.query.count() == 1
    profile = client.get("/profile").get_json()
    assert (profile["email"], profile["language"], profile["display_name"]) == ("ann@example.com", "en", "Ann")


def test_callback_without_login_is_refused(client, net):
    assert client.get("/callback?code=abc").location.endswith("?error=unexpected_callback")


@pytest.mark.parametrize("query, error", [("error=denied", "access_denied"), ("", "no_code")])
def test_callback_reports_what_went_wrong(client, net, query, error):
    state = parse_qs(urlsplit(client.get("/login").location).query).get("state", [""])[0]
    assert client.get(f"/callback?{query}&state={state}").location.endswith(f"?error={error}")


def test_callback_when_spotify_refuses_the_code(client, net):
    net.on(TOKEN_URL, {"error": "invalid_grant"}, 400)
    state = parse_qs(urlsplit(client.get("/login").location).query).get("state", [""])[0]
    assert client.get(f"/callback?code=abc&state={state}").location.endswith("?error=token_failed")
    assert client.get("/profile").status_code == 401


def test_expired_token_is_refreshed(ann, net):
    net.on(TOKEN_URL, {"access_token": "token-2"})
    net.on_each(f"{SPOTIFY}/me", ({}, 401), ({"display_name": "Ann again"}, 200))
    assert ann.get("/profile").get_json()["display_name"] == "Ann again"
    assert net.calls[-1][2]["headers"]["Authorization"] == "Bearer token-2"


def test_logout_ends_the_session(ann):
    assert ann.post("/logout").status_code == 200
    assert ann.get("/profile").status_code == 401


def test_language_and_view_mode_are_saved(ann, user):
    assert ann.post("/profile/set-language", json={"language": "uk"}).status_code == 200
    assert ann.post("/viewmode", json={"viewMode": "list"}).status_code == 200
    assert (user.language, user.view_mode) == ("uk", "list")
    ann.post("/profile/update", json={"viewMode": "grid", "language": "en"})
    assert (user.language, user.view_mode) == ("en", "grid")


def test_unknown_language_and_view_mode_are_refused(ann, user):
    assert ann.post("/profile/set-language", json={"language": "de"}).status_code == 400
    assert ann.post("/viewmode", json={"viewMode": "spiral"}).status_code == 400
    assert (user.language, user.view_mode) == ("en", "grid")


PRIVATE = [
    "/profile", "/liked-songs", "/playlists", "/playlists/p1", "/playlists/p1/tracks", "/albums", "/albums/a1",
    "/albums/a1/tracks", "/artists", "/artists/r1", "/artists/r1/top-tracks", "/podcasts", "/podcasts/s1",
    "/podcasts/s1/episodes", "/my-episodes", "/get_lyrics_quota", "/lyrics_topics/t1", "/analyze_album/a1",
    "/analyze_playlist/p1", "/artist_info/id/r1", "/api/search?query=x", "/api/ratings", "/api/track/t1",
    "/spotify/top-artists", "/spotify/top-tracks",
]


@pytest.mark.parametrize("path", PRIVATE)
def test_private_pages_need_a_session(client, net, path):
    assert client.get(path).status_code == 401
    assert net.calls == []


@pytest.mark.parametrize("path", ["/profile/update", "/profile/set-language", "/viewmode", "/api/ratings"])
def test_private_changes_need_a_session(client, net, path):
    assert client.post(path, json={}).status_code == 401


def test_interface_is_served_for_its_own_addresses(client):
    assert client.get("/").data == b"the interface"
    assert client.get("/MyMusicTrends").data == b"the interface"
    assert client.get("/api/unknown").status_code == 404
