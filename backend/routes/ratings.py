"""Search in Spotify and the user's own ratings of tracks and albums."""
import requests
from flask import Blueprint, jsonify, request, session

from models import Rating, db
from spotify import SPOTIFY_SEARCH_URL, get_current_user_id, get_spotify_token

bp = Blueprint("ratings", __name__)


@bp.route("/api/search")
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
@bp.route("/api/ratings", methods=["GET"])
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
@bp.route("/api/ratings", methods=["POST"])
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


@bp.route("/api/ratings/<int:rating_id>", methods=["PATCH"])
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


@bp.route("/api/<string:item_type>/<string:item_id>")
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
