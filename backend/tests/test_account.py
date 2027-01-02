import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from sqlalchemy import inspect, text

from app import prepare_database
from conftest import SPOTIFY, TOKEN_URL, sign_in
from models import User, db


def test_login_sends_the_user_to_spotify(client):
    url = urlsplit(client.get("/login").location)
    query = parse_qs(url.query)
    assert url.netloc == "accounts.spotify.com"
    assert query["client_id"] == ["client"]
    assert query["redirect_uri"] == ["http://127.0.0.1:5000/callback"]
    assert "user-library-read" in query["scope"][0]


def test_sign_in_creates_the_user_once(client, app, net):
    sign_in(client, net)
    sign_in(client, net, display_name="Ann with a new name", id="renamed")  # only account_id never changes
    assert User.query.count() == 1
    profile = client.get("/profile").get_json()
    assert (profile["id"], profile["language"], profile["display_name"]) == ("acc-ann", None, "Ann with a new name")  # no language yet: the browser decides


def test_two_accounts_are_two_users(client, net):
    sign_in(client, net)
    sign_in(client, net, account_id="acc-bob")
    assert {user.spotify_id for user in User.query} == {"acc-ann", "acc-bob"}


def test_profile_without_account_id(client, net):
    assert sign_in(client, net, account_id=None).location == "/"
    assert client.get("/profile").get_json()["id"] == "ann"


def test_spotify_does_not_give_the_profile(client, net):
    """403 is the answer for a user whom the owner of the app has not added in the dashboard."""
    sign_in(client, net)
    client.post("/logout")
    state = parse_qs(urlsplit(client.get("/login").location).query)["state"][0]
    net.on(f"{SPOTIFY}/me", {}, 403)
    assert client.get(f"/callback?code=abc&state={state}").location == "/?error=no_profile"
    assert client.get("/albums").status_code == 401


def test_database_of_an_earlier_version_gets_the_new_column(app):
    db.drop_all()
    db.session.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email VARCHAR(120) UNIQUE, language VARCHAR(4), view_mode VARCHAR)'))
    db.session.execute(text("INSERT INTO \"user\" (id, email, language) VALUES (7, 'ann@example.com', 'uk')"))
    db.session.commit()
    prepare_database()
    prepare_database()
    assert "spotify_id" in {column["name"] for column in inspect(db.engine).get_columns("user")}
    assert (User.query.one().id, User.query.one().language, User.query.one().spotify_id) == (7, "uk", None)


def test_callback_without_login_is_refused(client, net):
    assert client.get("/callback?code=abc").location.endswith("?error=unexpected_callback")


def test_callback_with_a_foreign_state_is_refused(client, net):
    client.get("/login")
    assert client.get("/callback?code=abc&state=foreign").location.endswith("?error=unexpected_callback")
    assert net.calls == []


@pytest.mark.parametrize("query, error", [("error=denied", "access_denied"), ("", "no_code")])
def test_callback_reports_what_went_wrong(client, net, query, error):
    state = parse_qs(urlsplit(client.get("/login").location).query).get("state", [""])[0]
    assert client.get(f"/callback?{query}&state={state}").location.endswith(f"?error={error}")


def test_callback_when_spotify_refuses_the_code(client, net):
    net.on(TOKEN_URL, {"error": "invalid_grant"}, 400)
    state = parse_qs(urlsplit(client.get("/login").location).query).get("state", [""])[0]
    assert client.get(f"/callback?code=abc&state={state}").location.endswith("?error=token_failed")
    assert client.get("/profile").status_code == 401


@pytest.mark.parametrize("path, address", [("/profile", "me"), ("/albums", "me/albums"), ("/analyze_album/a1", "albums/a1/tracks")])
def test_expired_token_is_renewed_on_every_page(ann, net, path, address):
    net.on(TOKEN_URL, {"access_token": "token-2"})
    net.on_each(f"{SPOTIFY}/{address}", ({}, 401), ({"items": []}, 200))
    assert ann.get(path).status_code != 401
    assert net.calls[-1][2]["headers"]["Authorization"] == "Bearer token-2"


def test_new_refresh_token_replaces_the_old_one(ann, net):
    sent = lambda: [call[2]["data"]["refresh_token"] for call in net.calls if call[2].get("data", {}).get("grant_type") == "refresh_token"]
    net.on_each(TOKEN_URL, ({"access_token": "token-2", "refresh_token": "refresh-2"}, 200), ({"access_token": "token-3"}, 200))
    for _ in range(3):
        net.on_each(f"{SPOTIFY}/me/albums", ({}, 401), ({"items": []}, 200))
        assert ann.get("/albums").status_code == 200
    assert sent() == ["refresh-1", "refresh-2", "refresh-2"]


def test_session_that_cannot_be_renewed_asks_for_a_new_login(ann, net):
    net.on(TOKEN_URL, {"error": "invalid_grant"}, 400)
    net.on(f"{SPOTIFY}/me", {}, 401)
    net.on(f"{SPOTIFY}/me/albums", {}, 401)
    calls = len(net.calls)
    assert ann.get("/profile").status_code == ann.get("/albums").status_code == 401
    assert len(net.calls) == calls + 4  # each page asks Spotify and the token service once


def test_logout_ends_the_session(ann):
    assert ann.post("/logout").status_code == 200
    assert ann.get("/profile").status_code == 401


def test_language_and_view_mode_are_saved(ann, user):
    assert ann.post("/profile/settings", json={"viewMode": "list"}).status_code == 200
    assert ann.get("/profile").get_json()["language"] is None  # a choice of the view does not choose the language
    assert ann.post("/profile/settings", json={"language": "uk"}).status_code == 200
    profile = ann.get("/profile").get_json()
    assert (profile["language"], profile["viewMode"]) == ("uk", "list")


def test_unknown_language_and_view_mode_are_refused(ann, user):
    assert ann.post("/profile/settings", json={"language": "de"}).status_code == 400
    assert ann.post("/profile/settings", json={"viewMode": "spiral"}).status_code == 400
    assert (user.language, user.view_mode) == (None, "grid")


PRIVATE = [
    "/profile", "/liked-songs", "/playlists", "/playlists/p1", "/playlists/p1/tracks", "/albums", "/albums/a1",
    "/albums/a1/tracks", "/artists", "/artists/r1", "/artists/r1/top-tracks", "/podcasts", "/podcasts/s1",
    "/podcasts/s1/episodes", "/my-episodes", "/get_lyrics_quota", "/lyrics_topics/t1", "/analyze_album/a1",
    "/analyze_playlist/p1", "/artist_info/id/r1", "/api/search?query=x", "/api/ratings", "/api/track/t1",
    "/spotify/top-artists", "/spotify/top-tracks", "/similar_artists/Ann", "/track_sound/t1",
    "/artist_latest_release/Ann", "/genre_evolution/Ann",
]


@pytest.mark.parametrize("path", PRIVATE)
def test_private_pages_need_a_session(client, net, path):
    assert client.get(path).status_code == 401
    assert net.calls == []


@pytest.mark.parametrize("path", ["/profile/settings", "/api/ratings", "/spotify/recommendations"])
def test_private_changes_need_a_session(client, net, path):
    assert client.post(path, json={}).status_code == 401


def test_interface_is_served_for_its_own_addresses(client):
    assert client.get("/").data == b"the interface"
    assert client.get("/MyMusicTrends").data == b"the interface"
    assert client.get("/api/unknown").status_code == 404


@pytest.mark.parametrize("path", ["/albums/a1", "/playlists/p1", "/artists/r1", "/podcasts/s1"])
def test_opening_the_address_of_an_item_gives_the_page_not_its_data(ann, path):
    chrome = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
    page = ann.get(path, headers={"Accept": chrome})
    assert page.data == b"the interface"
    assert "Accept" in page.vary


def test_token_never_reaches_the_browser(ann):
    assert "token-1" not in ann.get("/profile").text


def test_silent_service_gives_no_details(ann, monkeypatch):
    def fail(url, **kwargs):
        raise requests.ConnectionError("secret address")
    monkeypatch.setattr(requests, "get", fail)
    answer = ann.get("/albums")
    assert answer.status_code == 502
    assert "secret" not in answer.text


def test_production_needs_a_secret_key():
    def start(**settings):
        return subprocess.run([sys.executable, "-c", "import app"], cwd=Path(__file__).parents[1], capture_output=True, text=True,
                              env=os.environ | {"FLASK_ENV": "production"} | settings)
    refused = start(SECRET_KEY="")
    assert refused.returncode != 0 and "Set SECRET_KEY" in refused.stderr
    assert start(SECRET_KEY="long and random").returncode == 0
