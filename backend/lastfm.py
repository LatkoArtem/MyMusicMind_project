"""Last.fm: biographies, tags, similar artists and similar tracks."""
import logging
import os

import requests
from dotenv import load_dotenv

import external

load_dotenv()

API = "https://ws.audioscrobbler.com/2.0/"


def call(method, **params):
    """The answer of Last.fm, or {} when it is silent or sends something unreadable."""
    try:
        return external.get(API, params=params | {"method": method, "api_key": os.getenv("LASTFM_API_KEY"), "format": "json"}).json()
    except (requests.RequestException, ValueError) as error:
        logging.warning("Last.fm %s failed: %s", method, type(error).__name__)
        return {}


def similar_artists(artist, limit):
    return call("artist.getsimilar", artist=artist, limit=limit).get("similarartists", {}).get("artist", [])


def similar_tracks(artist, track, limit):
    return call("track.getsimilar", artist=artist, track=track, limit=limit).get("similartracks", {}).get("track", [])
