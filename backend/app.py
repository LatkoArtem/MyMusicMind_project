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


@app.route("/similar_artists/<artist_name>")
def get_similar_artists_combined(artist_name):
    # 1. Отримуємо схожих артистів з Last.fm
    lastfm_url = "https://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "artist.getsimilar",
        "artist": artist_name,
        "api_key": LASTFM_API_KEY,
        "format": "json",
        "limit": 12
    }
    lastfm_response = requests.get(lastfm_url, params=params)
    lastfm_data = lastfm_response.json()

    if "similarartists" not in lastfm_data:
        return jsonify({"error": "No similar artists found on Last.fm"}), 404

    similar_names = [a["name"] for a in lastfm_data["similarartists"]["artist"]]

    # 2. Шукаємо кожного артиста на Spotify
    headers = get_spotify_headers()
    if not headers:
        return jsonify({"error": "Spotify access token missing"}), 401

    result = []
    seen_ids = set()
    for name in similar_names:
        search_params = {
            "q": name,
            "type": "artist",
            "limit": 5
        }
        spotify_response = requests.get(f"https://api.spotify.com/v1/search", headers=headers, params=search_params)
        spotify_data = spotify_response.json()

        artists = spotify_data.get("artists", {}).get("items", [])
        if not artists:
            continue

        name_lower = name.lower()
        matched_artist = None
        for artist in artists:
            if artist["name"].lower() == name_lower:
                matched_artist = artist
                break
        if matched_artist is None:
            matched_artist = artists[0]

        if matched_artist["followers"]["total"] < 5000:
            continue

        if matched_artist["id"] in seen_ids:
            continue

        seen_ids.add(matched_artist["id"])
        result.append({
            "id": matched_artist["id"],
            "name": matched_artist["name"],
            "spotify_url": matched_artist["external_urls"]["spotify"],
            "image": matched_artist["images"][0]["url"] if matched_artist["images"] else None,
        })

    return jsonify(result)

@app.route("/artist_info/<info_type>/<value>")
def artist_info(info_type, value):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Spotify access token missing"}), 401

    headers = {"Authorization": f"Bearer {access_token}"}

    artist_name = None
    image = None
    followers = None
    spotify_url = None

    if info_type == "id":
        spotify_resp = requests.get(f"https://api.spotify.com/v1/artists/{value}", headers=headers)
        if spotify_resp.status_code != 200:
            return jsonify({"error": "Spotify artist fetch failed"}), 404
        spotify_data = spotify_resp.json()
        artist_name = spotify_data.get("name")
        image = spotify_data["images"][0]["url"] if spotify_data.get("images") else None
        followers = spotify_data.get("followers", {}).get("total", None)
        spotify_url = spotify_data.get("external_urls", {}).get("spotify")

    elif info_type == "name":
        search_resp = requests.get(
            "https://api.spotify.com/v1/search",
            headers=headers,
            params={"q": value, "type": "artist", "limit": 5},
        )
        if search_resp.status_code != 200:
            return jsonify({"error": "Spotify search failed"}), 404
        data = search_resp.json()
        artists = data["artists"]["items"]
        if not artists:
            return jsonify({"error": "Artist not found"}), 404

        value_lower = value.lower()
        artist = None
        for a in artists:
            if a["name"].lower() == value_lower:
                artist = a
                break
        if artist is None:
            artist = artists[0]

        artist_name = artist["name"]
        image = artist["images"][0]["url"] if artist.get("images") else None
        followers = artist.get("followers", {}).get("total", None)
        spotify_url = artist.get("external_urls", {}).get("spotify")

    else:
        return jsonify({"error": "Invalid info_type. Must be 'id' or 'name'."}), 400

    # Біографія з Last.fm
    lastfm_url = "https://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "artist.getinfo",
        "artist": artist_name,
        "api_key": LASTFM_API_KEY,
        "format": "json"
    }
    lastfm_response = requests.get(lastfm_url, params=params)
    lastfm_data = lastfm_response.json()

    bio = None
    if "artist" in lastfm_data and "bio" in lastfm_data["artist"]:
        raw_html = lastfm_data["artist"]["bio"].get("content") or lastfm_data["artist"]["bio"].get("summary", "")
        if raw_html:
            soup = BeautifulSoup(raw_html, "html.parser")
            cleaned_text = soup.get_text()
            cleaned_text = re.split(r'Read more on Last\.fm', cleaned_text)[0].strip()
            bio = cleaned_text

    return jsonify({
        "name": artist_name,
        "image": image,
        "followers": followers,
        "bio": bio,
        "spotify_url": spotify_url
    })

@app.route("/artist_latest_release/<artist_name>")
def artist_latest_release(artist_name):
    headers = get_spotify_headers()

    # Крок 1: Знайти артиста по імені
    search_url = "https://api.spotify.com/v1/search"
    search_params = {
        "q": artist_name,
        "type": "artist",
        "limit": 5,
    }
    search_resp = requests.get(search_url, headers=headers, params=search_params)
    search_data = search_resp.json()

    if "artists" not in search_data or len(search_data["artists"]["items"]) == 0:
        return jsonify({"error": "Artist not found"}), 404

    artist_name_lower = artist_name.lower()
    best_artist = None
    for artist in search_data["artists"]["items"]:
        if artist["name"].lower() == artist_name_lower:
            best_artist = artist
            break

    if best_artist is None:
        best_artist = search_data["artists"]["items"][0]

    artist_id = best_artist["id"]

    # Крок 2: Отримати всі релізи (обмежимося 20, або збільш за бажанням)
    albums_url = f"https://api.spotify.com/v1/artists/{artist_id}/albums"
    albums_params = {
        "include_groups": "album,single",
        "limit": 20,
        "market": "US",
    }
    albums_resp = requests.get(albums_url, headers=headers, params=albums_params)
    albums_data = albums_resp.json()

    if "items" not in albums_data or len(albums_data["items"]) == 0:
        return jsonify({"error": "No releases found"}), 404

    def parse_release_date(album):
        try:
            return datetime.strptime(album["release_date"], "%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(album["release_date"], "%Y-%m")
            except ValueError:
                return datetime.strptime(album["release_date"], "%Y")

    sorted_albums = sorted(albums_data["items"], key=parse_release_date, reverse=True)
    latest = sorted_albums[0]

    return jsonify({
        "name": latest["name"],
        "release_date": latest["release_date"],
        "release_type": latest["album_type"],  # "album" або "single"
        "spotify_url": latest["external_urls"]["spotify"],
        "image": latest["images"][0]["url"] if latest["images"] else None,
    })

def get_all_album_tracks(album_id, headers):
    tracks = []
    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks?limit=50"

    while url:
        resp = requests.get(url, headers=headers)
        if resp.status_code != 200:
            print(f"❌ Error fetching tracks for album {album_id}")
            break

        data = resp.json()
        tracks.extend(data.get("items", []))
        url = data.get("next")

    return tracks

ALLOWED_GENRES = {
    "Rap", "Hip-Hop", "R&B", "Pop", "Rock", "Country", "Jazz", "Blues",
    "Electronic", "Dance", "Soul", "Funk", "Reggae", "Metal", "Punk",
    "Classical", "Indie", "Alternative", "Latin", "Disco", "Gospel",
    "Trap", "House", "Techno", "Dubstep", "Ambient", "K-Pop", "Grime",
    "Ska", "Bluegrass", "Electro", "Drum & Bass", "Chillout", "Synthpop",
    "Garage", "Trap Soul", "Lo-fi Hip-Hop", "Electro Swing", "Future Bass",
    "Vaporwave", "Tropical House", "Post-Rock", "Shoegaze", "Dream Pop",
    "Neo-Soul", "Emo", "Hard Rock", "Progressive Rock", "Folk", "Acoustic",
    "Experimental", "Chillwave", "Trap Rap", "Christian", "Musical Theatre"
}

def get_all_album_tracks(album_id, headers):
    tracks = []
    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks"
    params = {"limit": 50, "market": "US"}
    while url:
        resp = requests.get(url, headers=headers, params=params)
        data = resp.json()
        tracks.extend(data.get("items", []))
        url = data.get("next")
        params = None
    return tracks

def get_lastfm_track_tags(artist_name, track_name):
    url = "http://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "track.gettoptags",
        "artist": artist_name,
        "track": track_name,
        "api_key": LASTFM_API_KEY,
        "format": "json"
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        tags = data.get("toptags", {}).get("tag", [])
        if isinstance(tags, dict):
            tags = [tags]  # один тег
        return [tag["name"] for tag in tags if tag["name"] in ALLOWED_GENRES]
    except Exception as e:
        print(f"❌ Last.fm error for '{track_name}': {e}")
        return []

@app.route("/genre_evolution/<artist_name>")
def genre_evolution(artist_name):
    headers = get_spotify_headers()

    search_resp = requests.get(
        "https://api.spotify.com/v1/search",
        headers=headers,
        params={"q": artist_name, "type": "artist", "limit": 5}
    )
    search_data = search_resp.json()
    if "artists" not in search_data or not search_data["artists"]["items"]:
        return jsonify({"error": "Artist not found"}), 404

    artist_name_lower = artist_name.lower()
    best_artist = next(
        (a for a in search_data["artists"]["items"] if a["name"].lower() == artist_name_lower),
        search_data["artists"]["items"][0]
    )

    artist_id = best_artist["id"]
    print(f"Using artist: {best_artist['name']} with ID: {artist_id}")

    albums_url = f"https://api.spotify.com/v1/artists/{artist_id}/albums"
    albums_params = {"include_groups": "album,single", "limit": 50, "market": "US"}
    all_albums = []
    while albums_url:
        resp = requests.get(albums_url, headers=headers, params=albums_params)
        data = resp.json()
        all_albums.extend(data.get("items", []))
        albums_url = data.get("next")
        albums_params = None

    if not all_albums:
        return jsonify({"error": "No albums found"}), 404

    genre_by_year = defaultdict(lambda: defaultdict(int))
    tracks_count_by_year = defaultdict(int)
    seen_tracks_per_year = defaultdict(set)
    detailed_output = []

    def album_release_key(album):
        release_date = album.get("release_date", "")
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(release_date, fmt)
            except:
                continue
        return datetime.min

    all_albums = sorted(all_albums, key=album_release_key)

    for album in all_albums:
        release_date = album.get("release_date", "")
        year = None
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                year = datetime.strptime(release_date, fmt).year
                break
            except:
                continue
        if not year:
            continue

        album_name = album.get("name", "Unknown Album")
        tracks = get_all_album_tracks(album["id"], headers)
        album_tracks_for_output = []

        for track in tracks:
            track_name = track["name"].strip().lower()
            if track_name in seen_tracks_per_year[year]:
                continue
            seen_tracks_per_year[year].add(track_name)

            tracks_count_by_year[year] += 1
            album_tracks_for_output.append(track["name"])

            tags = get_lastfm_track_tags(best_artist["name"], track["name"])
            for tag in tags:
                genre_by_year[str(year)][tag] += 1

        detailed_output.append({
            "album_name": album_name,
            "release_date": release_date,
            "year": year,
            "tracks": album_tracks_for_output
        })

    print("\n=== Albums and tracks used in analysis ===")
    for item in detailed_output:
        print(f"{item['release_date']} — {item['album_name']} ({len(item['tracks'])} tracks):")
        for t in item['tracks']:
            print(f"   - {t}")
    print("=== End of list ===\n")

    result = {}
    all_years = set(tracks_count_by_year.keys()) | set(int(y) for y in genre_by_year.keys())
    for year in sorted(all_years):
        year_str = str(year)
        result[year_str] = {
            "totalTracks": tracks_count_by_year.get(year, 0),
            "genres": genre_by_year.get(year_str, {})
        }

    return jsonify(result)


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