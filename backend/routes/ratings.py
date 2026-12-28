"""Search in Spotify and the user's own ratings of tracks and albums."""
from flask import Blueprint, jsonify, request, session

import spotify
from models import Rating, db

bp = Blueprint("ratings", __name__)
bp.before_request(spotify.need_token)

TYPES = ("track", "album")


def short(item, item_type):
    return {"id": item["id"], "name": item["name"], "artist": ", ".join(a["name"] for a in item.get("artists", [])),
            "coverUrl": spotify.picture(item["album"] if item_type == "track" else item) or ""}


@bp.route("/api/search")
def search():
    query, item_type = request.args.get("query"), request.args.get("type", "track")
    if item_type not in TYPES:
        return jsonify({"error": "Invalid type"}), 400
    if not query:
        return jsonify({f"{item_type}s": []})
    reply = spotify.call("search", q=query, type=item_type, limit=10)
    if reply.status_code != 200:
        return jsonify({"error": "Spotify API error"}), reply.status_code
    return jsonify({f"{item_type}s": [short(i, item_type) for i in reply.json()[f"{item_type}s"]["items"]]})


@bp.route("/api/<item_type>/<item_id>")
def get_item(item_type, item_id):
    if item_type not in TYPES:
        return jsonify({"error": "Invalid type"}), 400
    reply = spotify.call(f"{item_type}s/{item_id}")
    if reply.status_code != 200:
        return jsonify({"error": "Spotify API error"}), reply.status_code
    return jsonify(short(reply.json(), item_type))


@bp.route("/api/ratings")
def get_ratings():
    rows = Rating.query.filter_by(user_id=session["user_id"]).order_by(Rating.created_at.desc()).all()
    return jsonify([{"id": r.id, "name": r.name, "type": r.type, "artist": r.artist, "scores": r.scores, "total_score": r.total_score,
                     "coverUrl": r.cover_url, "spotify_id": r.spotify_id} for r in rows])


def read_scores(data, total):
    """Five marks from 1 to 10 and the total from 0 to 90, or None."""
    scores, total = data.get("scores"), data.get(total)
    whole = lambda value, low, high: type(value) is int and low <= value <= high
    good = isinstance(scores, list) and len(scores) == 5 and all(whole(s, 1, 10) for s in scores) and whole(total, 0, 90)
    return {"scores": scores, "total_score": total} if good else None


@bp.route("/api/ratings", methods=["POST"])
def add_rating():
    data = request.get_json()
    item_type, spotify_id, marks = data.get("type"), data.get("spotify_id"), read_scores(data, "finalScore")
    if item_type not in TYPES or not spotify_id or not marks:
        return jsonify({"error": "A rating needs spotify_id, type, five scores from 1 to 10 and finalScore"}), 400
    reply = spotify.call(f"{item_type}s/{spotify_id}")
    if reply.status_code != 200:
        return jsonify({"error": "Spotify API error"}), reply.status_code

    item = short(reply.json(), item_type)
    rating = Rating.query.filter_by(user_id=session["user_id"], spotify_id=spotify_id).first()
    if not rating:
        rating = Rating(user_id=session["user_id"], spotify_id=spotify_id, type=item_type)
        db.session.add(rating)
    rating.name, rating.artist, rating.cover_url = item["name"], item["artist"], item["coverUrl"]
    rating.scores, rating.total_score = marks["scores"], marks["total_score"]
    db.session.commit()
    return jsonify({"status": "ok", "id": rating.id})


@bp.route("/api/ratings/<int:rating_id>", methods=["PATCH"])
def update_rating(rating_id):
    rating = db.get_or_404(Rating, rating_id)
    if rating.user_id != session["user_id"]:
        return jsonify({"error": "Forbidden"}), 403
    marks = read_scores(request.get_json(), "totalScore")
    if not marks:
        return jsonify({"error": "A rating needs five scores from 1 to 10 and totalScore"}), 400
    rating.scores, rating.total_score = marks["scores"], marks["total_score"]
    db.session.commit()
    return jsonify({"status": "ok"})
