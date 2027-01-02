"""Top artists and tracks, and recommendations built from them."""
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

import lastfm
import spotify
from routes.library import playlist_entry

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
    """The first search result for each query, without repeats and without what the listener already has.

    queries: what to look for -> the song or the artist of the listener it is similar to. known: a function of an item.
    """
    found = {}
    for query, because in queries.items():
        reply = spotify.call("search", q=query, type=item_type, limit=1)
        items = reply.json().get(f"{item_type}s", {}).get("items", []) if reply.status_code == 200 else []
        if items and items[0]["id"] not in found and not known(items[0]):
            found[items[0]["id"]] = items[0] | {"because": because}
    return list(found.values())


def title(song):
    """The same song has several ids on Spotify: one on the album, another on the single."""
    return song["name"].lower(), song["artists"][0]["name"].lower()


def heard_before(top_tracks):
    """A function that knows the songs of the top, of saved albums, of liked songs and of playlists."""
    albums = {entry["album"]["id"] for entry in spotify.every("me/albums", limit=50)}
    entries = spotify.every("me/tracks", limit=50)
    for playlist in spotify.every("me/playlists", limit=50):
        entries += spotify.every(f"playlists/{playlist['id']}/items", closed=(403, 404), limit=50)  # Spotify hides the songs of its own playlists
    songs = {title(song) for song in top_tracks + [playlist_entry(entry)["track"] for entry in entries] if song and song.get("name") and song.get("artists")}
    return lambda song: title(song) in songs or song["album"]["id"] in albums


@bp.route("/spotify/recommendations", methods=["POST"])
def recommendations():
    """Body: {"topTracks": [...], "topArtists": [...]}, both as Spotify sends them. The first 25 and 10 lead to new music."""
    body = request.get_json()
    tracks, artists = body.get("topTracks") or [], body.get("topArtists") or []
    similar_tracks, similar_artists = {}, {}
    for track in tracks[:25]:
        for one in lastfm.similar_tracks(track["artists"][0]["name"], track["name"], limit=5):
            similar_tracks.setdefault(f"{one['name']} {one['artist']['name']}", track["name"])
    for artist in artists[:10]:
        for one in lastfm.similar_artists(artist["name"], limit=3):
            similar_artists.setdefault(one["name"], artist["name"])
    followed = {a["id"] for a in artists + spotify.every("me/following", part=lambda data: data.get("artists", {}), type="artist", limit=50)}
    return jsonify({
        "tracks": on_spotify(similar_tracks, "track", heard_before(tracks)),
        "artists": on_spotify(similar_artists, "artist", lambda artist: artist["id"] in followed),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    })
