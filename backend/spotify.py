"""Requests to Spotify on behalf of the signed-in user."""
import os

from dotenv import load_dotenv
from flask import jsonify, session

import external

load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI")

API = "https://api.spotify.com/v1"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPE = "user-read-private user-library-read playlist-read-private playlist-read-collaborative user-follow-read user-read-playback-position user-top-read"


def need_token():
    """For blueprints that only make sense after sign-in."""
    if not session.get("access_token"):
        return jsonify({"error": "Unauthorized"}), 401


def call(path, **params):
    """path is an address inside the API, or the full address of the next page. An expired token is renewed once."""
    url = path if path.startswith("https://") else f"{API}/{path}"
    ask = lambda: external.get(url, headers={"Authorization": f"Bearer {session['access_token']}"}, params=params or None)
    reply = ask()
    return ask() if reply.status_code == 401 and refresh_token() else reply


def every(path, part=lambda data: data, **params):
    """All items of a list, page by page. part finds the list in the answer. What Spotify does not give counts as empty."""
    items = []
    while path:
        page = part(call(path, **params).json())
        items, path, params = items + page.get("items", []), page.get("next"), {}
    return items


def find_artist(name):
    """The artist with exactly this name, or the first one that Spotify offers."""
    found = call("search", q=name, type="artist", limit=5).json().get("artists", {}).get("items", [])
    return next((a for a in found if a["name"].lower() == name.lower()), found[0] if found else None)


def picture(item):
    return item["images"][0]["url"] if item.get("images") else None


def request_token(**form):
    return external.post(TOKEN_URL, data=form | {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET})


def refresh_token():
    if not session.get("refresh_token"):
        return False
    reply = request_token(grant_type="refresh_token", refresh_token=session["refresh_token"])
    if reply.status_code != 200:
        return False
    tokens = reply.json()
    session["access_token"] = tokens["access_token"]
    session["refresh_token"] = tokens.get("refresh_token") or session["refresh_token"]  # a new one replaces the old one
    return True
