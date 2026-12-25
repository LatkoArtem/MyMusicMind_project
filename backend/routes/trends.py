"""Top artists and tracks, and recommendations built from them."""
import os
from datetime import datetime, timezone

import requests
from flask import Blueprint, jsonify, request

from spotify import get_spotify_headers

LASTFM_API_KEY = os.getenv("LASTFM_API_KEY")

bp = Blueprint("trends", __name__)


@bp.route("/spotify/top-artists")
def top_artists():
    headers = get_spotify_headers()
    if not headers:
        return jsonify({"error": "Not authenticated with Spotify"}), 401

    time_range = request.args.get("time_range", "short_term")
    limit = int(request.args.get("limit", 20))

    res = requests.get(
        "https://api.spotify.com/v1/me/top/artists",
        headers=headers,
        params={"time_range": time_range, "limit": limit}
    )
    if res.status_code != 200:
        return jsonify({"error": "Failed to fetch top artists"}), res.status_code
    return jsonify(res.json())


@bp.route("/spotify/top-tracks")
def top_tracks():
    headers = get_spotify_headers()
    if not headers:
        return jsonify({"error": "Not authenticated with Spotify"}), 401

    time_range = request.args.get("time_range", "short_term")
    limit = int(request.args.get("limit", 50))

    res = requests.get(
        "https://api.spotify.com/v1/me/top/tracks",
        headers=headers,
        params={"time_range": time_range, "limit": limit}
    )
    if res.status_code != 200:
        return jsonify({"error": "Failed to fetch top tracks"}), res.status_code
    return jsonify(res.json())


# Last.fm recomendations
recommendations_cache = {}


def fetch_lastfm_similar_tracks(track_name, artist_name, limit=5):
    try:
        artist = requests.utils.quote(artist_name)
        track = requests.utils.quote(track_name)
        url = f"https://ws.audioscrobbler.com/2.0/?method=track.getsimilar&artist={artist}&track={track}&api_key={LASTFM_API_KEY}&format=json&limit={limit}"
        res = requests.get(url)
        data = res.json()
        return data.get("similartracks", {}).get("track", [])
    except:
        return []


def fetch_lastfm_similar_artists(artist_name, limit=5):
    try:
        artist = requests.utils.quote(artist_name)
        url = f"https://ws.audioscrobbler.com/2.0/?method=artist.getsimilar&artist={artist}&api_key={LASTFM_API_KEY}&format=json&limit={limit}"
        res = requests.get(url)
        data = res.json()
        return data.get("similarartists", {}).get("artist", [])
    except:
        return []


def fetch_spotify_item(query, type_, access_token):
    url = f"https://api.spotify.com/v1/search?q={requests.utils.quote(query)}&type={type_}&limit=1"
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(url, headers=headers)
    if r.status_code != 200:
        return None
    data = r.json()
    if type_ == "track":
        return data.get("tracks", {}).get("items", [None])[0]
    elif type_ == "artist":
        return data.get("artists", {}).get("items", [None])[0]
    return None


@bp.route("/spotify/recommendations", methods=["POST"])
def get_recommendations():
    """
    Очікує JSON:
    {
        "user_id": "...",
        "topTracks": [...],
        "topArtists": [...],
        "spotifyAccessToken": "..."
    }
    """
    body = request.json
    user_id = body.get("user_id")
    topTracks = (body.get("topTracks", []) or [])[:25]
    topArtists = (body.get("topArtists", []) or [])[:10]
    access_token = body.get("spotifyAccessToken")

    if not all([user_id, access_token]):
        return jsonify({"error": "user_id та spotifyAccessToken обов'язкові"}), 400

    top_track_ids = set(t["id"] for t in topTracks if t.get("id"))
    top_artist_ids = set(a["id"] for a in topArtists if a.get("id"))

    similar_tracks = []
    for t in topTracks:
        similar_tracks += fetch_lastfm_similar_tracks(t["name"], t["artists"][0]["name"], limit=5)

    similar_artists = []
    for a in topArtists:
        similar_artists += fetch_lastfm_similar_artists(a["name"], limit=3)

    spotify_tracks = []
    seen_track_ids = set()
    for t in similar_tracks:
        track_item = fetch_spotify_item(f"{t['name']} {t['artist']['name']}", "track", access_token)
        if track_item and track_item["id"] not in seen_track_ids and track_item["id"] not in top_track_ids:
            spotify_tracks.append(track_item)
            seen_track_ids.add(track_item["id"])

    spotify_artists = []
    seen_artist_ids = set()
    for a in similar_artists:
        artist_item = fetch_spotify_item(a["name"], "artist", access_token)
        if artist_item and artist_item["id"] not in seen_artist_ids and artist_item["id"] not in top_artist_ids:
            spotify_artists.append(artist_item)
            seen_artist_ids.add(artist_item["id"])

    last_updated = datetime.now(timezone.utc).isoformat()
    result = {
        "tracks": spotify_tracks,
        "artists": spotify_artists,
        "last_updated": last_updated
    }

    recommendations_cache[user_id] = result

    return jsonify(result)
