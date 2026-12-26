"""How an album or a playlist sounds: audio numbers, a consistency score, groups and tags."""
import json
import logging
import os
import time

import numpy as np
from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

import demo
import spotify
from calculate_consistency_score import calculate_consistency_score, calculate_mean_feature_vector
from cluster_tracks import analyze_tracks
from features_extractor import extract_features_from_full_track
from models import AlbumTrackFeature, AnalyzedAlbum, AnalyzedPlaylist, PlaylistTrackFeature, db
from routes.library import playlist_entry
from yt_download_audio import download_audio

bp = Blueprint("analysis", __name__)
bp.before_request(spotify.need_token)

TABLES = {"album_id": (AnalyzedAlbum, AlbumTrackFeature), "playlist_id": (AnalyzedPlaylist, PlaylistTrackFeature)}
PLAYLIST_LIMIT = 50  # the interface names this number in "playlistLimit"


def answer(key, summary, rows, cached):
    return jsonify({
        key: getattr(summary, key),
        "track_features": [{"track_id": r.track_id, "track_name": r.track_name, "features": json.loads(r.features),
                            "cluster": r.cluster, "tags": json.loads(r.tags)} for r in rows],
        "track_names": [r.track_name for r in rows],
        "track_clusters": [r.cluster for r in rows],
        "feature_vector": json.loads(summary.features),
        "consistency_score": summary.consistency_score,
        "cached": cached,
    })


def saved(key, item_id):
    summary_table, track_table = TABLES[key]
    summary = db.session.get(summary_table, item_id)
    return summary and answer(key, summary, track_table.query.filter_by(**{key: item_id}).all(), cached=True)


def track_features(track):
    if demo.ENABLED:
        return demo.features(track["id"])
    path = download_audio(track["name"], track["artists"][0]["name"])
    if not path:
        return None
    try:
        return extract_features_from_full_track(path)
    finally:
        os.remove(path)
        time.sleep(2.5)  # a pause between downloads


def analyze(key, item_id, tracks):
    # A track without sound is left out together with its name, so names and numbers stay in step
    heard = []
    for number, track in enumerate(tracks, 1):
        logging.info("Track %d of %d", number, len(tracks))
        vector = track_features(track)
        if vector is not None:
            heard.append((track, vector.tolist()))
    if not heard:
        return jsonify({"error": "No audio features extracted"}), 400

    vectors = [vector for _, vector in heard]
    summary_table, track_table = TABLES[key]
    rows = [track_table(**{key: item_id}, track_id=track["id"], track_name=track["name"], features=json.dumps(vector),
                        cluster=group["cluster"], tags=json.dumps(group["tags"]))
            for (track, vector), group in zip(heard, analyze_tracks(np.array(vectors)))]
    summary = summary_table(**{key: item_id}, features=json.dumps(calculate_mean_feature_vector(vectors)),
                            consistency_score=calculate_consistency_score(vectors))
    result = answer(key, summary, rows, cached=False)
    try:
        for row in (*rows, summary):
            db.session.merge(row)
        db.session.commit()
    except IntegrityError:  # the same item was analysed in a parallel request
        db.session.rollback()
        return saved(key, item_id)
    return result


def all_tracks(path):
    tracks = []
    while path:
        reply = spotify.call(path)
        if reply.status_code != 200:
            return None
        tracks, path = tracks + reply.json()["items"], reply.json().get("next")
    return tracks


@bp.route("/analyze_album/<album_id>")
def analyze_album(album_id):
    if known := saved("album_id", album_id):
        return known
    tracks = all_tracks(f"albums/{album_id}/tracks")
    if tracks is None:
        return jsonify({"error": "Failed to get album tracks"}), 400
    unique = {track["id"]: track for track in tracks if track.get("id") and track.get("artists")}
    return analyze("album_id", album_id, list(unique.values()))


@bp.route("/analyze_playlist/<playlist_id>")
def analyze_playlist(playlist_id):
    if known := saved("playlist_id", playlist_id):
        return known
    entries = all_tracks(f"playlists/{playlist_id}/items")
    if entries is None:
        return jsonify({"error": "Failed to get playlist tracks"}), 400
    tracks = [playlist_entry(entry)["track"] for entry in entries]
    unique = {t["id"]: t for t in tracks if t and t.get("id") and t.get("name") and t.get("artists")}
    return analyze("playlist_id", playlist_id, list(unique.values())[:PLAYLIST_LIMIT])
