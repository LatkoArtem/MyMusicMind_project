import os
import re
import requests
import json
import time
import numpy as np
import logging
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
from flask import Flask, request, redirect, session, jsonify
# from flask_cors import CORS, cross_origin
from flask_session import Session
from dotenv import load_dotenv
from spotify import CLIENT_ID, CLIENT_SECRET, REDIRECT_URI, SPOTIFY_AUTH_URL, SPOTIFY_TOKEN_URL, SPOTIFY_API_URL, SPOTIFY_SEARCH_URL, SCOPE, refresh_spotify_access_token, get_spotify_headers, get_spotify_token, get_current_user_id
from groq_client import get_song_themes_from_groq
from models import db, User, UserLyricsTopic, AnalyzedAlbum, AnalyzedPlaylist, AlbumTrackFeature, PlaylistTrackFeature, Rating
from utils import hash_lyrics, is_request_allowed
from cache_lyrics import get_cached_lyrics, set_cached_lyrics, get_cached_lyrics_by_track_id, set_cached_lyrics_by_track_id
from yt_download_audio import download_audio
from sqlalchemy.exc import IntegrityError
from features_extractor import extract_features_from_full_track
from calculate_consistency_score import calculate_mean_feature_vector, calculate_consistency_score
from cluster_tracks import analyze_tracks

# PROFILE_PATH = "./flask_session_files/profile_data.json" <--- для локальної розробки

load_dotenv()


# DB_HOST=os.getenv("DB_HOST")
# DB_NAME=os.getenv("DB_NAME")   <--- для локальної розробки
# DB_USER=os.getenv("DB_USER")
# DB_PASS=os.getenv("DB_PASS")

LASTFM_API_KEY=os.getenv("LASTFM_API_KEY")

app = Flask(__name__, static_folder="frontend_build", template_folder="frontend_build")
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change-me-in-prod')

# app.config['SQLALCHEMY_DATABASE_URI'] = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}" <--- для локальної розробки

DATABASE_URL = os.getenv("DATABASE_URL") # для деплою
if DATABASE_URL and DATABASE_URL.startswith("postgres://"): # для деплою
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1) # для деплою

app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Session config
# app.config['SESSION_TYPE'] = 'filesystem'                 <--- для локальної розробки
# app.config['SESSION_FILE_DIR'] = './flask_session_files'  <--- для локальної розробки
app.config['SESSION_TYPE'] = 'sqlalchemy'
app.config['SESSION_SQLALCHEMY'] = db
# app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  <--- для локальної розробки
# app.config['SESSION_COOKIE_SECURE'] = False    <--- для локальної розробки
app.config['SESSION_PERMANENT'] = False # <--- для деплою
app.config['SESSION_USE_SIGNER'] = True # <--- для деплою
app.config['SESSION_COOKIE_NAME'] = "mymusicmind_session" # <--- для деплою
# app.config['SESSION_COOKIE_DOMAIN'] = 'mymusicmind.onrender.com' # <--- для деплою
app.config['SESSION_COOKIE_SAMESITE'] = "Lax"
app.config['SESSION_COOKIE_SECURE'] = True

Session(app)

from routes.account import bp as account
app.register_blueprint(account)
from routes.library import bp as library
app.register_blueprint(library)
from routes.lyrics import bp as lyrics
app.register_blueprint(lyrics)
from routes.analysis import bp as analysis
app.register_blueprint(analysis)
from routes.artists import bp as artists
app.register_blueprint(artists)

# CORS config
# CORS(app, supports_credentials=True, origins=["https://mymusicmind.netlify.app"])


# ----------- Routs ------------

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/"):
        return jsonify({"error": "API endpoint not found"}), 404
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return app.send_static_file(path)
    return app.send_static_file("index.html")


@app.route("/api/search")
def search():
    query = request.args.get("query")
    search_type = request.args.get("type", "track")  # за замовчуванням "track"

    if not query:
        return jsonify({f"{search_type}s": []})

    token = get_spotify_token()
    if not token:
        return jsonify({"error": "Not authenticated with Spotify"}), 401

    headers = {"Authorization": f"Bearer {token}"}
    params = {"q": query, "type": search_type, "limit": 15}

    resp = requests.get(SPOTIFY_SEARCH_URL, headers=headers, params=params)
    if resp.status_code != 200:
        return jsonify({"error": "Spotify API error"}), resp.status_code

    data = resp.json()

    if search_type == "track":
        items = [
            {
                "id": t["id"],
                "name": t["name"],
                "artist": ", ".join([a["name"] for a in t["artists"]]),
                "coverUrl": t["album"]["images"][0]["url"] if t["album"]["images"] else ""
            }
            for t in data.get("tracks", {}).get("items", [])
        ]
    elif search_type == "album":
        items = [
            {
                "id": a["id"],
                "name": a["name"],
                "artist": ", ".join([ar["name"] for ar in a["artists"]]),
                "coverUrl": a["images"][0]["url"] if a["images"] else ""
            }
            for a in data.get("albums", {}).get("items", [])
        ]
    else:
        items = []

    return jsonify({f"{search_type}s": items})

# --- Повертає тільки оцінки поточного користувача ---
@app.route("/api/ratings", methods=["GET"])
def get_ratings():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    ratings = Rating.query.filter_by(user_id=user_id).order_by(Rating.created_at.desc()).all()
    result = []
    for r in ratings:
        result.append({
            "id": r.id,
            "name": r.name,
            "type": r.type,
            "artist": r.artist,
            "scores": r.scores,
            "total_score": r.total_score,
            "coverUrl": r.cover_url,
            "spotify_id": r.spotify_id
        })
    return jsonify(result)

# --- Додає або оновлює оцінку для користувача ---
@app.route("/api/ratings", methods=["POST"])
def add_rating():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not authenticated"}), 401

    data = request.json
    spotify_id = data.get("spotify_id")
    if not spotify_id:
        return jsonify({"error": "Missing spotify_id"}), 400

    token = get_spotify_token()
    if not token:
        return jsonify({"error": "Not authenticated with Spotify"}), 401

    headers = {"Authorization": f"Bearer {token}"}
    item_type = data["type"]

    resp = requests.get(f"https://api.spotify.com/v1/{item_type}s/{spotify_id}", headers=headers)
    if resp.status_code != 200:
        return jsonify({"error": "Spotify API error"}), resp.status_code

    spotify_data = resp.json()
    if item_type == "track":
        cover_url = spotify_data["album"]["images"][0]["url"] if spotify_data.get("album") and spotify_data["album"].get("images") else ""
        artist = ", ".join([a["name"] for a in spotify_data["artists"]])
    else:
        cover_url = spotify_data["images"][0]["url"] if spotify_data.get("images") else ""
        artist = ", ".join([a["name"] for a in spotify_data.get("artists", [])])

    new_rating = Rating(
        user_id=user_id,
        name=data["name"],
        type=item_type,
        artist=artist,
        scores=data.get("scores", []),
        total_score=data.get("finalScore"),
        spotify_id=spotify_id,
        cover_url=cover_url
    )
    db.session.add(new_rating)
    db.session.commit()

    return jsonify({"status": "ok", "id": new_rating.id})

@app.route("/api/ratings/<int:rating_id>", methods=["PATCH"])
def update_rating(rating_id):
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.json
    rating = Rating.query.get_or_404(rating_id)
    if rating.user_id != user_id:
        return jsonify({"error": "Forbidden"}), 403

    if "scores" in data:
        rating.scores = data["scores"]
    if "totalScore" in data:
        rating.total_score = data["totalScore"]
    db.session.commit()
    return jsonify({"status": "ok"})

@app.route("/api/<string:item_type>/<string:item_id>")
def get_item(item_type, item_id):
    token = get_spotify_token()
    if not token:
        return jsonify({"error": "Not authenticated with Spotify"}), 401

    headers = {"Authorization": f"Bearer {token}"}
    if item_type not in ["track", "album"]:
        return jsonify({"error": "Invalid type"}), 400

    url = f"https://api.spotify.com/v1/{item_type}s/{item_id}"
    resp = requests.get(url, headers=headers)
    if resp.status_code != 200:
        return jsonify({"error": "Spotify API error"}), resp.status_code

    data = resp.json()

    if item_type == "track":
        item = {
            "id": data["id"],
            "name": data["name"],
            "artist": ", ".join([a["name"] for a in data["artists"]]),
            "coverUrl": data["album"]["images"][0]["url"] if data["album"]["images"] else ""
        }
    else:  # album
        item = {
            "id": data["id"],
            "name": data["name"],
            "artist": ", ".join([a["name"] for a in data["artists"]]),
            "coverUrl": data["images"][0]["url"] if data["images"] else ""
        }

    return jsonify(item)

@app.route("/spotify/top-artists")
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


@app.route("/spotify/top-tracks")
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

@app.route("/spotify/recommendations", methods=["POST"])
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

# для локальної розробки
if __name__ == "__main__":
    # with app.app_context():
    #     db.create_all()  # Create Tables if not already present
    # app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8888)), debug=False)
    pass