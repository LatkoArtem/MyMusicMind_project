"""How an album or a playlist sounds: audio numbers, a consistency score, groups and tags."""
import json
import logging
import tempfile
import threading
import time
from itertools import islice

import numpy as np
from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

import demo
import spotify
from calculate_consistency_score import calculate_consistency_score, calculate_mean_feature_vector
from cluster_tracks import analyze_tracks, classify_track_multi
from features_extractor import extract_features_from_full_track
from models import AlbumTrackFeature, AnalyzedAlbum, AnalyzedPlaylist, PlaylistTrackFeature, TrackSound, db
from routes.library import playlist_entry
from yt_download_audio import download_audio

bp = Blueprint("analysis", __name__)
bp.before_request(spotify.need_token)

TABLES = {"album_id": (AnalyzedAlbum, AlbumTrackFeature), "playlist_id": (AnalyzedPlaylist, PlaylistTrackFeature)}
PLAYLIST_LIMIT = 50  # the interface names this number in "playlistLimit"
LOCKS = {}  # ponytail: one lock per track inside one process, the Dockerfile starts one. More need a lock in the database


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


def listen(track):
    """The numbers of a track, or None when it has no sound.

    They are the same in every album and playlist, and they are saved at once, so the audio is downloaded once. A second
    page that needs the same track waits for them, and an interrupted analysis goes on from the track where it stopped.
    """
    track_id = track["id"]
    if demo.ENABLED:
        return demo.features(track_id).tolist()
    with LOCKS.setdefault(track_id, threading.Lock()):
        if known := db.session.get(TrackSound, track_id):
            return json.loads(known.features)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = download_audio(track["name"], track["artists"][0]["name"], folder)
            vector = extract_features_from_full_track(path) if path else None
        if path:
            time.sleep(2.5)  # a pause between downloads
        if vector is None:
            return None
        db.session.add(TrackSound(track_id=track_id, features=json.dumps(vector.tolist())))
        db.session.commit()
        return vector.tolist()


def analyze(key, item_id, tracks):
    """tracks is what Spotify lists now, by id. A saved result is shown only if it was made from exactly these tracks."""
    summary_table, track_table = TABLES[key]
    summary = db.session.get(summary_table, item_id)
    saved = {row.track_id: row for row in track_table.query.filter_by(**{key: item_id})}
    if summary and saved.keys() == tracks.keys():
        return answer(key, summary, [saved[track_id] for track_id in tracks], cached=True)

    # A track without sound is tried again at every visit. If that gets too slow, save the failure for a day
    heard = []
    for place, track in enumerate(tracks.values(), 1):
        logging.info("Track %d of %d", place, len(tracks))
        vector = listen(track)
        if vector is not None:  # a track without sound is left out with its name, so names and numbers stay in step
            heard.append((track, vector))
    if not heard:
        return jsonify({"error": "No audio features extracted"}), 400

    vectors = [vector for _, vector in heard]
    rows = [track_table(**{key: item_id}, track_id=track["id"], track_name=track["name"], features=json.dumps(vector),
                        cluster=group["cluster"], tags=json.dumps(group["tags"]))
            for (track, vector), group in zip(heard, analyze_tracks(np.array(vectors)))]
    summary = summary_table(**{key: item_id}, features=json.dumps(calculate_mean_feature_vector(vectors)),
                            consistency_score=calculate_consistency_score(vectors))
    result = answer(key, summary, rows, cached=False)
    try:
        track_table.query.filter_by(**{key: item_id}).delete()  # tracks that left the playlist must not stay
        db.session.add_all(rows)
        db.session.merge(summary)
        db.session.commit()
    except IntegrityError:  # a parallel request has just saved the same item
        db.session.rollback()
    return result


@bp.route("/track_sound/<track_id>")
def track_sound(track_id):
    """The nine measures and the tags of one track, for the pages where it stands without its album."""
    if demo.ENABLED:
        vector = demo.features(track_id)
    else:
        known = db.session.get(TrackSound, track_id)
        vector = known and json.loads(known.features)
    if vector is None:
        return jsonify({"error": "This track has not been measured yet"}), 404
    measures = [float(value) for value in vector[:9]]
    return jsonify({"features": measures, "tags": classify_track_multi(measures)})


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
    tracks = all_tracks(f"albums/{album_id}/tracks")
    if tracks is None:
        return jsonify({"error": "Failed to get album tracks"}), 400
    return analyze("album_id", album_id, {t["id"]: t for t in tracks if t.get("id") and t.get("artists")})


@bp.route("/analyze_playlist/<playlist_id>")
def analyze_playlist(playlist_id):
    entries = all_tracks(f"playlists/{playlist_id}/items")
    if entries is None:
        return jsonify({"error": "Failed to get playlist tracks"}), 400
    tracks = [playlist_entry(entry)["track"] for entry in entries]
    unique = {t["id"]: t for t in tracks if t and t.get("id") and t.get("name") and t.get("artists")}
    return analyze("playlist_id", playlist_id, dict(islice(unique.items(), PLAYLIST_LIMIT)))
