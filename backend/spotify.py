"""Requests to Spotify on behalf of the signed-in user."""
import os
import time

from dotenv import load_dotenv
from flask import g, jsonify, session

import external

load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI")

API = "https://api.spotify.com/v1"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPE = "user-read-private user-library-read playlist-read-private playlist-read-collaborative user-follow-read user-read-playback-position user-top-read"
PATIENCE = 30  # seconds that one page waits for Spotify when it asks to slow down, over all its requests. It may ask for hours, and nobody waits that long


def need_token():
    """For blueprints that only make sense after sign-in."""
    if not session.get("access_token"):
        return jsonify({"error": "Unauthorized"}), 401


class Refused(Exception):
    """Spotify did not give a part of a list, so the whole list is not known. app.py turns it into an answer."""


def call(path, **params):
    """path is an address inside the API, or the full address of the next page. An expired token is renewed once.

    After many requests Spotify answers 429 and says how long to wait. A short wait is kept, a long one is the answer.
    """
    url = path if path.startswith("https://") else f"{API}/{path}"
    ask = lambda: external.get(url, headers={"Authorization": f"Bearer {session['access_token']}"}, params=params or None)
    reply = ask()
    if reply.status_code == 401 and refresh_token():
        reply = ask()
    while reply.status_code == 429 and (pause := max(1, int(reply.headers.get("Retry-After", 5)))) <= (left := g.get("patience", PATIENCE)):
        g.patience = left - pause
        time.sleep(pause)
        reply = ask()
    return reply


def every(path, part=lambda data: data, closed=(), **params):
    """All items of a list, page by page. part finds the list in the answer. closed: the answers that mean an empty list.

    Any other refusal is an error: half of a library would look like the whole one.
    """
    items = []
    while path:
        reply = call(path, **params)
        if reply.status_code in closed:
            break
        if reply.status_code != 200:
            raise Refused(reply.status_code)
        page = part(reply.json())
        items, path, params = items + page.get("items", []), page.get("next"), {}
    return items


def find_artist(name):
    """The artist with exactly this name, or the first one that Spotify offers."""
    reply = call("search", q=name, type="artist", limit=5)
    if reply.status_code != 200:
        raise Refused(reply.status_code)
    found = reply.json().get("artists", {}).get("items", [])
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
