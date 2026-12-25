"""Top artists and tracks, and recommendations built from them."""
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

import lastfm
import spotify

bp = Blueprint("trends", __name__)
bp.before_request(spotify.need_token)


@bp.route("/spotify/top-<any(artists, tracks):kind>")
def top(kind):
    reply = spotify.call(f"me/top/{kind}", time_range=request.args.get("time_range", "short_term"),
                         limit=request.args.get("limit", 20 if kind == "artists" else 50, type=int))
    if reply.status_code != 200:
        return jsonify({"error": f"Failed to fetch top {kind}"}), reply.status_code
    return jsonify(reply.json())


def on_spotify(queries, item_type, known):
    """The first search result for each query, without repeats and without what the listener already plays."""
    found = {}
    for query in dict.fromkeys(queries):
        reply = spotify.call("search", q=query, type=item_type, limit=1)
        items = reply.json().get(f"{item_type}s", {}).get("items", []) if reply.status_code == 200 else []
        if items and items[0]["id"] not in known:
            found[items[0]["id"]] = items[0]
    return list(found.values())


@bp.route("/spotify/recommendations", methods=["POST"])
def recommendations():
    """Body: {"topTracks": [...], "topArtists": [...]}, both as Spotify sends them."""
    body = request.get_json()
    tracks, artists = (body.get("topTracks") or [])[:25], (body.get("topArtists") or [])[:10]
    similar_tracks = [f"{s['name']} {s['artist']['name']}"
                      for t in tracks for s in lastfm.similar_tracks(t["artists"][0]["name"], t["name"], limit=5)]
    similar_artists = [s["name"] for a in artists for s in lastfm.similar_artists(a["name"], limit=3)]
    return jsonify({
        "tracks": on_spotify(similar_tracks, "track", {t.get("id") for t in tracks}),
        "artists": on_spotify(similar_artists, "artist", {a.get("id") for a in artists}),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    })
