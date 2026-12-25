"""Lyrics from lyrics.ovh and their three topics from a language model on Groq."""
import logging
from datetime import datetime, timedelta, timezone

import requests
from flask import Blueprint, jsonify, request, session

from cache_lyrics import get_cached_lyrics, get_cached_lyrics_by_track_id, set_cached_lyrics, set_cached_lyrics_by_track_id
from groq_client import get_song_themes_from_groq
from models import UserLyricsTopic, db
from utils import hash_lyrics, is_request_allowed

bp = Blueprint("lyrics", __name__)


# --- Search lyrics via lyrics.ovh ---
def search_lyrics_ovh(song_title, artist_name):
    query_artist = artist_name.strip()
    query_title = song_title.strip()
    url = f"https://api.lyrics.ovh/v1/{query_artist}/{query_title}"

    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            logging.warning(f"Lyrics.ovh returned status {response.status_code} for '{query_title}' by '{query_artist}'")
            return None
        data = response.json()
        lyrics = data.get("lyrics")
        if lyrics:
            lyrics = lyrics.strip()
            return lyrics if lyrics else None
        else:
            logging.warning(f"No lyrics found for '{query_title}' by '{query_artist}' on Lyrics.ovh")
            return None
    except Exception as e:
        logging.error(f"Error fetching Lyrics.ovh API: {e}")
        return None


# --- Flask endpoint ---
@bp.route("/get_lyrics", methods=["GET"])
def get_lyrics():
    song = request.args.get("song")
    artist = request.args.get("artist")
    track_id = request.args.get("track_id")

    if not song or not artist:
        logging.error("Missing song or artist in request")
        return jsonify({"error": "Missing song or artist"}), 400

    search_string = f"{song} {artist}"
    lyrics_hash = hash_lyrics(search_string)
    logging.info(f"Searching lyrics for: {search_string}, hash: {lyrics_hash}")

    # --- check cache ---
    try:
        cached = get_cached_lyrics(lyrics_hash)
    except Exception as e:
        logging.error(f"Error accessing cached lyrics: {e}")
        cached = None

    if cached:
        logging.info("Lyrics found in cache")
        if track_id:
            try:
                set_cached_lyrics_by_track_id(track_id, cached)
                logging.info(f"Cached lyrics set for track_id: {track_id}")
            except Exception as e:
                logging.error(f"Failed to set cached lyrics by track_id: {e}")
        return jsonify({
            "song": song,
            "artist": artist,
            "lyrics": cached,
            "source": "cache"
        })

    # --- fetch from Lyrics.ovh ---
    lyrics = search_lyrics_ovh(song, artist)
    if not lyrics:
        logging.error(f"Lyrics not found for '{song}' by '{artist}' on Lyrics.ovh")
        return jsonify({"error": "Lyrics not found"}), 404

    # --- cache lyrics ---
    try:
        set_cached_lyrics(lyrics_hash, lyrics)
        logging.info("Lyrics cached successfully")
        if track_id:
            set_cached_lyrics_by_track_id(track_id, lyrics)
            logging.info(f"Lyrics cached by track_id: {track_id}")
    except Exception as e:
        logging.error(f"Failed to cache lyrics: {e}")

    return jsonify({
        "song": song,
        "artist": artist,
        "lyrics": lyrics,
        "source": "Lyrics.ovh"
    })


@bp.route("/get_lyrics_quota")
def get_lyrics_quota():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    now = datetime.now(timezone.utc)
    yesterday = now - timedelta(days=1)

    count = UserLyricsTopic.query.filter(
        UserLyricsTopic.user_id == user_id,
        UserLyricsTopic.created_at >= yesterday
    ).count()

    daily_limit = 10
    requests_left = max(0, daily_limit - count)

    first_request = UserLyricsTopic.query.filter(
        UserLyricsTopic.user_id == user_id,
        UserLyricsTopic.created_at >= yesterday
    ).order_by(UserLyricsTopic.created_at.asc()).first()

    if requests_left > 0 or not first_request:
        reset_seconds = 0
    else:
        created_at_utc = first_request.created_at.astimezone(timezone.utc)
        reset_seconds = int((created_at_utc + timedelta(days=1) - now).total_seconds())

    return jsonify({
        "requests_left": requests_left,
        "reset_seconds": reset_seconds
    })


@bp.route("/analyze_lyrics", methods=["POST"])
def analyze_lyrics():
    data = request.get_json()
    lyrics = data.get("lyrics")
    user_id = session.get("user_id")

    if not user_id or not lyrics:
        return jsonify({"error": "Missing user ID or lyrics"}), 400

    lyrics_hash = hash_lyrics(lyrics)

    existing = UserLyricsTopic.query.filter_by(user_id=user_id, lyrics_hash=lyrics_hash).first()
    if existing:
        return jsonify({
            "topics": [existing.topic1, existing.topic2, existing.topic3],
            "cached": True
        })

    if not is_request_allowed(user_id):
        return jsonify({"error": "Daily limit exceeded"}), 429

    # Спроба взяти текст з кешу
    cached_lyrics = get_cached_lyrics(lyrics_hash)
    if not cached_lyrics:
        set_cached_lyrics(lyrics_hash, lyrics)

    # Виклик LLM
    theme_str = get_song_themes_from_groq(lyrics)
    topics = [x.strip() for x in theme_str.split(",")][:3]

    # Зберігаємо тільки хеш і топіки
    new_record = UserLyricsTopic(
        user_id=user_id,
        lyrics_hash=lyrics_hash,
        topic1=topics[0] if len(topics) > 0 else "",
        topic2=topics[1] if len(topics) > 1 else "",
        topic3=topics[2] if len(topics) > 2 else ""
    )
    db.session.add(new_record)
    db.session.commit()

    return jsonify({
        "topics": topics,
        "cached": False
    })


@bp.route("/lyrics_topics/<track_id>")
def get_lyrics_topics_by_track_id(track_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    lyrics = get_cached_lyrics_by_track_id(track_id)
    if not lyrics:
        return jsonify({"error": "Lyrics not found in cache"}), 404

    lyrics_hash = hash_lyrics(lyrics)

    existing = UserLyricsTopic.query.filter_by(user_id=user_id, lyrics_hash=lyrics_hash).first()

    if existing:
        return jsonify({
            "topics": [existing.topic1, existing.topic2, existing.topic3],
            "cached": True
        })
    else:
        return jsonify({
            "topics": [],
            "cached": False
        })
