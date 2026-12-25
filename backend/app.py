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
from routes.ratings import bp as ratings
app.register_blueprint(ratings)
from routes.trends import bp as trends
app.register_blueprint(trends)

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


# для локальної розробки
if __name__ == "__main__":
    # with app.app_context():
    #     db.create_all()  # Create Tables if not already present
    # app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8888)), debug=False)
    pass