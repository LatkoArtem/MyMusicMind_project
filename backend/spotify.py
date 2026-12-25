"""What every route needs to talk to Spotify as the signed-in user."""
import os

import requests
from dotenv import load_dotenv
from flask import session

load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI")


SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_URL = "https://api.spotify.com/v1/me"
SCOPE = "user-read-private user-read-email user-library-read playlist-read-private playlist-read-collaborative user-follow-read user-library-modify user-read-playback-state user-read-currently-playing streaming app-remote-control user-read-playback-position user-top-read"


# ---------- Token refresh function ----------
def refresh_spotify_access_token():
    refresh_token = session.get("refresh_token")
    if not refresh_token:
        return None

    response = requests.post(
        SPOTIFY_TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    if response.status_code != 200:
        return None

    tokens = response.json()
    session["access_token"] = tokens["access_token"]
    return tokens["access_token"]


def get_spotify_headers():
    access_token = session.get("access_token")
    if not access_token:
        return None
    return {
        "Authorization": f"Bearer {access_token}"
    }


SPOTIFY_SEARCH_URL = "https://api.spotify.com/v1/search"


def get_spotify_token():
    return session.get("access_token")


def get_current_user_id():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return user_id
