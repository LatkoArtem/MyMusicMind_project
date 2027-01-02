"""Lyrics from lyrics.ovh and their three topics from a language model on Groq."""
import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import requests
from flask import Blueprint, jsonify, request, session

import external
from cache_lyrics import get_cached_lyrics, get_cached_lyrics_by_track_id, set_cached_lyrics, set_cached_lyrics_by_track_id
from groq_client import LANGUAGES, get_song_themes_from_groq
from models import UserLyricsTopic, db
from utils import DAILY_LIMIT, hash_lyrics, topics_key, topics_of_the_last_day

bp = Blueprint("lyrics", __name__)


def search_lyrics_ovh(song, artist):
    try:
        reply = external.get(f"https://api.lyrics.ovh/v1/{quote(artist.strip(), safe='')}/{quote(song.strip(), safe='')}")
        return (reply.json().get("lyrics") or "").strip() if reply.status_code == 200 else ""
    except (requests.RequestException, ValueError) as error:
        logging.error("lyrics.ovh failed: %s", type(error).__name__)
        return ""


@bp.route("/get_lyrics")
def get_lyrics():
    song, artist, track_id = (request.args.get(name) for name in ("song", "artist", "track_id"))
    if not song or not artist:
        return jsonify({"error": "Missing song or artist"}), 400

    key = hash_lyrics(f"{song} {artist}")
    lyrics, source = get_cached_lyrics(key), "cache"
    if not lyrics:
        lyrics, source = search_lyrics_ovh(song, artist), "Lyrics.ovh"
        if not lyrics:
            return jsonify({"error": "Lyrics not found"}), 404
        set_cached_lyrics(key, lyrics)
    if track_id:
        set_cached_lyrics_by_track_id(track_id, lyrics)
    return jsonify({"song": song, "artist": artist, "lyrics": lyrics, "source": source})


@bp.route("/get_lyrics_quota")
def get_lyrics_quota():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    asked = topics_of_the_last_day(session["user_id"]).order_by(UserLyricsTopic.created_at).all()
    left = max(0, DAILY_LIMIT - len(asked))
    wait = timedelta(0)
    if not left:
        first = asked[0].created_at
        if first.tzinfo is None:  # SQLite forgets the time zone
            first = first.replace(tzinfo=timezone.utc)
        wait = first + timedelta(days=1) - datetime.now(timezone.utc)
    return jsonify({"requests_left": left, "reset_seconds": int(wait.total_seconds())})


def asked_language(value):
    return value if value in LANGUAGES else "en"


def saved_topics(lyrics, language):
    row = UserLyricsTopic.query.filter_by(user_id=session["user_id"], lyrics_hash=topics_key(lyrics, language)).first()
    return row and [topic for topic in (row.topic1, row.topic2, row.topic3) if topic]


@bp.route("/analyze_lyrics", methods=["POST"])
def analyze_lyrics():
    body = request.get_json()
    lyrics, language = body.get("lyrics"), asked_language(body.get("language"))
    if not session.get("user_id") or not lyrics:
        return jsonify({"error": "Missing user ID or lyrics"}), 400

    topics = saved_topics(lyrics, language)
    if topics:
        return jsonify({"topics": topics, "cached": True})
    if topics_of_the_last_day(session["user_id"]).count() >= DAILY_LIMIT:
        return jsonify({"error": "Daily limit exceeded"}), 429

    topics = get_song_themes_from_groq(lyrics, language)
    if not topics:
        return jsonify({"error": "The language model did not return topics. Try again later."}), 502
    columns = dict(zip(("topic1", "topic2", "topic3"), topics + ["", ""]))
    db.session.add(UserLyricsTopic(user_id=session["user_id"], lyrics_hash=topics_key(lyrics, language), **columns))
    db.session.commit()
    return jsonify({"topics": topics, "cached": False})


@bp.route("/lyrics_topics/<track_id>")
def get_lyrics_topics_by_track_id(track_id):
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    lyrics = get_cached_lyrics_by_track_id(track_id)
    if not lyrics:
        return jsonify({"error": "Lyrics not found in cache"}), 404
    topics = saved_topics(lyrics, asked_language(request.args.get("language")))
    return jsonify({"topics": topics or [], "cached": bool(topics)})
