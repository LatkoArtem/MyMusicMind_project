"""How an album or a playlist sounds: audio numbers, a consistency score, groups and tags."""
import json
import os
import time

import numpy as np
import requests
from flask import Blueprint, jsonify, session
from sqlalchemy.exc import IntegrityError

from calculate_consistency_score import calculate_consistency_score, calculate_mean_feature_vector
from cluster_tracks import analyze_tracks
from features_extractor import extract_features_from_full_track
from models import AlbumTrackFeature, AnalyzedAlbum, AnalyzedPlaylist, PlaylistTrackFeature, db
from yt_download_audio import download_audio

bp = Blueprint("analysis", __name__)


@bp.route("/analyze_album/<album_id>")
def analyze_album(album_id):
    access_token = session.get("access_token")
    if not access_token:
        print(f"⚠️ [WARN] Unauthorized access attempt for album {album_id}")
        return jsonify({"error": "Unauthorized"}), 401

    # Перевірка кешу аналізу альбому
    cached = AnalyzedAlbum.query.filter_by(album_id=album_id).first()
    if cached:
        print(f"🗂️ [INFO] Returning cached analysis for album {album_id}")

        track_features_db = AlbumTrackFeature.query.filter_by(album_id=album_id).all()
        print(f"🗂️ [INFO] Found {len(track_features_db)} cached track features")

        track_names = [tf.track_name for tf in track_features_db]
        track_clusters = [tf.cluster for tf in track_features_db]

        features_all = []
        for tf in track_features_db:
            try:
                features_json = json.loads(tf.features)
            except Exception as e:
                print(f"❌ [ERROR] Failed to load features JSON for track {tf.track_id}: {e}")
                features_json = None

            tags = []
            try:
                tags = json.loads(tf.tags) if tf.tags else []
            except Exception as e:
                print(f"❌ [ERROR] Failed to load tags JSON for track {tf.track_id}: {e}")

            features_all.append({
                "track_id": tf.track_id,
                "track_name": tf.track_name,
                "features": features_json,
                "cluster": tf.cluster,
                "tags": tags
            })

        print(f"🗂️ [INFO] Returning {len(features_all)} tracks with features")

        return jsonify({
            "album_id": album_id,
            "track_features": features_all,
            "track_names": track_names,
            "track_clusters": track_clusters,
            "feature_vector": json.loads(cached.features),
            "consistency_score": cached.consistency_score,
            "cached": True
        })

    # Якщо немає кешу — запитуємо треки з Spotify API
    headers = {"Authorization": f"Bearer {access_token}"}
    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks"
    tracks = []

    print(f"🎵 [INFO] Fetching tracks for album {album_id} from Spotify API")
    while url:
        res = requests.get(url, headers=headers)
        if res.status_code != 200:
            print(f"❌ [ERROR] Failed to get album tracks for {album_id}, status: {res.status_code}")
            return jsonify({"error": "Failed to get album tracks"}), 400
        data = res.json()
        tracks += data["items"]
        url = data.get("next")

    print(f"📦 [INFO] Fetched {len(tracks)} raw tracks for album {album_id}")

    # Унікалізація треків за id
    unique_tracks = {}
    for track in tracks:
        track_id = track.get("id")
        artists = track.get("artists")
        if not track_id or not artists:
            print(f"⚠️ [WARN] Skipping track with missing ID or artists")
            continue
        if track_id not in unique_tracks:
            unique_tracks[track_id] = track
    tracks = list(unique_tracks.values())
    print(f"✅ [INFO] Unique tracks count after deduplication: {len(tracks)}")

    os.makedirs("audio_temp", exist_ok=True)
    features_all = []
    track_names = []

    # Обробка аудіо, екстракція фіч
    for idx, track in enumerate(tracks):
        name = track["name"]
        artist = track["artists"][0]["name"]
        print(f"🎧 [INFO] Processing track {idx + 1}: '{name}' by {artist}")

        path = download_audio(name, artist)
        if not path:
            print(f"⚠️ [WARN] Failed to download audio for track '{name}'")
            continue

        print(f"🔍 [DEBUG] Extracting features for '{name}' from {path}")
        feats = extract_features_from_full_track(path)

        if feats is not None:
            features_all.append(feats.tolist())
            track_names.append(name)
            print(f"🎯 [INFO] Extracted features for track '{name}'")
        else:
            print(f"⚠️ [WARN] Skipping track '{name}' due to failed extraction")

        try:
            os.remove(path)
            print(f"🗑️ [INFO] Deleted temporary audio file for track '{name}'")
        except Exception as e:
            print(f"❌ [ERROR] Cannot remove {path}: {e}")

        time.sleep(2.5)

    if not features_all:
        print(f"🚫 [ERROR] No audio features extracted for album {album_id}")
        return jsonify({"error": "No audio features extracted"}), 400

    analysis_results = analyze_tracks(np.array(features_all))

    mean_features = calculate_mean_feature_vector(features_all)
    consistency_score = calculate_consistency_score(features_all)

    # Збереження треків з кластером і тегами
    for idx, track in enumerate(tracks):
        if idx >= len(features_all):
            break

        analyzed_track = AlbumTrackFeature(
            album_id=album_id,
            track_id=track["id"],
            track_name=track["name"],
            features=json.dumps(features_all[idx]),
            cluster=int(analysis_results[idx]["cluster"]),
            tags=json.dumps(analysis_results[idx]["tags"])
        )
        db.session.merge(analyzed_track)

    # Збереження аналізу альбому
    new_entry = AnalyzedAlbum(
        album_id=album_id,
        features=json.dumps(mean_features),
        consistency_score=consistency_score
    )
    db.session.merge(new_entry)

    try:
        db.session.commit()
        print(f"💾 [INFO] Saved album analysis and all track features to DB for album {album_id}")
    except IntegrityError:
        db.session.rollback()
        print(f"⚠️ [WARN] Album {album_id} already saved in parallel operation")
        cached = AnalyzedAlbum.query.filter_by(album_id=album_id).first()
        return jsonify({
            "album_id": album_id,
            "feature_vector": json.loads(cached.features),
            "consistency_score": cached.consistency_score,
            "cached": True
        })

    return jsonify({
        "album_id": album_id,
        "track_features": [
            {
                "track_id": track["id"],
                "track_name": track["name"],
                "features": features_all[idx],
                "cluster": int(analysis_results[idx]["cluster"]),
                "tags": analysis_results[idx]["tags"]
            }
            for idx, track in enumerate(tracks) if idx < len(features_all)
        ],
        "feature_vector": mean_features,
        "consistency_score": consistency_score,
        "track_names": [track["name"] for track in tracks],
        "track_clusters": [int(result["cluster"]) for result in analysis_results],
        "cached": False
    })


@bp.route("/analyze_playlist/<playlist_id>")
def analyze_playlist(playlist_id):
    access_token = session.get("access_token")
    if not access_token:
        print(f"⚠️ [WARN] Unauthorized access attempt for playlist {playlist_id}")
        return jsonify({"error": "Unauthorized"}), 401

    cached = AnalyzedPlaylist.query.filter_by(playlist_id=playlist_id).first()
    if cached:
        print(f"🗂️ [INFO] Returning cached analysis for playlist {playlist_id}")

        track_features_db = PlaylistTrackFeature.query.filter_by(playlist_id=playlist_id).all()
        print(f"🗂️ [INFO] Found {len(track_features_db)} cached track features")

        track_names = [tf.track_name for tf in track_features_db]
        track_clusters = [tf.cluster for tf in track_features_db]

        features_all = []
        for tf in track_features_db:
            try:
                features_json = json.loads(tf.features)
            except Exception as e:
                print(f"❌ [ERROR] Failed to load features JSON for track {tf.track_id}: {e}")
                features_json = None

            tags = []
            try:
                tags = json.loads(tf.tags) if tf.tags else []
            except Exception as e:
                print(f"❌ [ERROR] Failed to load tags JSON for track {tf.track_id}: {e}")

            features_all.append({
                "track_id": tf.track_id,
                "track_name": tf.track_name,
                "features": features_json,
                "cluster": tf.cluster,
                "tags": tags
            })

        print(f"🗂️ [INFO] Returning {len(features_all)} tracks with features")

        return jsonify({
            "playlist_id": playlist_id,
            "track_features": features_all,
            "track_names": track_names,
            "track_clusters": track_clusters,
            "feature_vector": json.loads(cached.features),
            "consistency_score": cached.consistency_score,
            "cached": True
        })

    headers = {"Authorization": f"Bearer {access_token}"}
    url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks"
    tracks = []

    print(f"🎵 [INFO] Fetching tracks for playlist {playlist_id} from Spotify API")
    while url:
        res = requests.get(url, headers=headers)
        if res.status_code != 200:
            print(f"❌ [ERROR] Failed to get playlist tracks for {playlist_id}, status: {res.status_code}")
            return jsonify({"error": "Failed to get playlist tracks"}), 400
        data = res.json()
        tracks += data["items"]
        url = data.get("next")

    print(f"📦 [INFO] Fetched {len(tracks)} raw tracks for playlist {playlist_id}")

    valid_tracks = []
    for item in tracks:
        track = item.get("track")
        if track and track.get("id") and track.get("name") and track.get("artists"):
            valid_tracks.append(track)
        else:
            print("⚠️ [WARN] Skipping invalid or missing track entry")

    valid_tracks = sorted(valid_tracks, key=lambda t: t.get("popularity", 0), reverse=True)[:50]
    print(f"✅ [INFO] Selected top {len(valid_tracks)} tracks by popularity")

    os.makedirs("audio_temp", exist_ok=True)
    features_all = []
    track_names = []

    for idx, track in enumerate(valid_tracks):
        name = track["name"]
        artist = track["artists"][0]["name"]
        print(f"🎧 [INFO] Processing track {idx + 1}: '{name}' by {artist}")

        path = download_audio(name, artist)
        if not path:
            print(f"⚠️ [WARN] Failed to download audio for track '{name}'")
            continue

        print(f"🔍 [DEBUG] Extracting features for '{name}' from {path}")
        feats = extract_features_from_full_track(path)

        if feats is not None:
            features_all.append(feats.tolist())
            track_names.append(name)
            print(f"🎯 [INFO] Extracted features for track '{name}'")
        else:
            print(f"⚠️ [WARN] Skipping track '{name}' due to failed extraction")

        try:
            os.remove(path)
            print(f"🗑️ [INFO] Deleted temporary audio file for track '{name}'")
        except Exception as e:
            print(f"❌ [ERROR] Cannot remove {path}: {e}")

        time.sleep(2.5)

    if not features_all:
        print(f"🚫 [ERROR] No audio features extracted for playlist {playlist_id}")
        return jsonify({"error": "No audio features extracted"}), 400

    print(f"📊 [INFO] Feature vectors for each track in playlist {playlist_id}:")
    for i, vec in enumerate(features_all, start=1):
        print(f"Track {i} features: {vec}")

    analysis_results = analyze_tracks(np.array(features_all))

    mean_features = calculate_mean_feature_vector(features_all)
    consistency_score = calculate_consistency_score(features_all)

    # Збереження треків з кластером і тегами
    for idx, track in enumerate(valid_tracks):
        if idx >= len(features_all):
            break

        analyzed_track = PlaylistTrackFeature(
            playlist_id=playlist_id,
            track_id=track["id"],
            track_name=track["name"],
            features=json.dumps(features_all[idx]),
            cluster=int(analysis_results[idx]["cluster"]),
            tags=json.dumps(analysis_results[idx]["tags"])
        )
        db.session.merge(analyzed_track)

    # Збереження аналізу плейлисту
    new_entry = AnalyzedPlaylist(
        playlist_id=playlist_id,
        features=json.dumps(mean_features),
        consistency_score=consistency_score
    )
    db.session.merge(new_entry)

    try:
        db.session.commit()
        print(f"💾 [INFO] Saved playlist analysis and all track features to DB for playlist {playlist_id}")
    except IntegrityError:
        db.session.rollback()
        print(f"⚠️ [WARN] Playlist {playlist_id} already saved in parallel operation")
        cached = AnalyzedPlaylist.query.filter_by(playlist_id=playlist_id).first()
        return jsonify({
            "playlist_id": playlist_id,
            "feature_vector": json.loads(cached.features),
            "consistency_score": cached.consistency_score,
            "cached": True
        })

    return jsonify({
        "playlist_id": playlist_id,
        "track_features": [
            {
                "track_id": track["id"],
                "track_name": track["name"],
                "features": features_all[idx],
                "cluster": int(analysis_results[idx]["cluster"]),
                "tags": analysis_results[idx]["tags"]
            }
            for idx, track in enumerate(valid_tracks) if idx < len(features_all)
        ],
        "feature_vector": mean_features,
        "consistency_score": consistency_score,
        "track_names": [track["name"] for track in valid_tracks],
        "cached": False,
        "track_clusters": [int(result["cluster"]) for result in analysis_results]
    })
