"""Everything saved in the Spotify library: songs, playlists, albums, artists, podcasts and episodes."""
from flask import Blueprint, jsonify

import spotify

bp = Blueprint("library", __name__)
bp.before_request(spotify.need_token)

PAGES = ("library.playlist", "library.album", "library.artist", "library.podcast")  # also addresses in the interface


def one(path, **params):
    reply = spotify.call(path, **params)
    if reply.status_code != 200:
        return jsonify({"error": f"Spotify answered {reply.status_code}"}), reply.status_code
    return jsonify(reply.json())


def every(path, part=lambda data: data, item=lambda entry: entry, **params):
    """All pages of a list as one list. part finds the list in the answer, item takes out what the interface needs."""
    found, total = [], 0
    while path:
        reply = spotify.call(path, **params)
        if reply.status_code != 200:
            return jsonify({"error": f"Spotify answered {reply.status_code}"}), reply.status_code
        page = part(reply.json())
        found += [item(entry) for entry in page.get("items", [])]
        total, path, params = page.get("total", 0), page.get("next"), {}
    return jsonify({"items": found, "total": total})


@bp.route("/liked-songs")
def liked_songs():
    return every("me/tracks", limit=50)


@bp.route("/playlists")
def playlists():
    return every("me/playlists", item=with_tracks, limit=50)


def with_tracks(playlist):
    """Since February 2026 Spotify calls the list of tracks "items". It leaves the list out for its own editorial playlists."""
    return playlist | {"tracks": playlist.get("tracks") or playlist.get("items") or {"total": None}}


@bp.route("/playlists/<playlist_id>")
def playlist(playlist_id):
    reply = spotify.call(f"playlists/{playlist_id}")
    if reply.status_code != 200:
        return jsonify({"error": f"Spotify answered {reply.status_code}"}), reply.status_code
    return jsonify(with_tracks(reply.json()))


@bp.route("/playlists/<playlist_id>/tracks")
def playlist_tracks(playlist_id):
    return every(f"playlists/{playlist_id}/items", item=playlist_entry, limit=50)


def playlist_entry(entry):
    return {"track": entry.get("item") or entry.get("track")}


@bp.route("/albums")
def albums():
    return every("me/albums", item=lambda entry: entry["album"], limit=50)


@bp.route("/albums/<album_id>")
def album(album_id):
    return one(f"albums/{album_id}")


@bp.route("/albums/<album_id>/tracks")
def album_tracks(album_id):
    return every(f"albums/{album_id}/tracks", limit=50)


@bp.route("/artists")
def artists():
    return every("me/following", part=lambda data: data["artists"], type="artist", limit=50)


@bp.route("/artists/<artist_id>")
def artist(artist_id):
    return one(f"artists/{artist_id}")


@bp.route("/artists/<artist_id>/top-tracks")
def artist_top_tracks(artist_id):
    reply = spotify.call(f"artists/{artist_id}/top-tracks", market="US")
    if reply.status_code in (403, 404):
        # Keys made after 11 February 2026 do not have this address: search for the artist's songs instead
        name = spotify.call(f"artists/{artist_id}").json().get("name")
        songs = spotify.call("search", q=f'artist:"{name}"', type="track", limit=10).json().get("tracks", {}).get("items", [])
        return jsonify({"tracks": [s for s in songs if any(a["id"] == artist_id for a in s["artists"])]})
    if reply.status_code != 200:
        return jsonify({"error": f"Spotify answered {reply.status_code}"}), reply.status_code
    return jsonify(reply.json())


@bp.route("/podcasts")
def podcasts():
    return every("me/shows", item=lambda entry: entry["show"], limit=50)


@bp.route("/podcasts/<podcast_id>")
def podcast(podcast_id):
    return one(f"shows/{podcast_id}", market="US")


@bp.route("/podcasts/<podcast_id>/episodes")
def podcast_episodes(podcast_id):
    return every(f"shows/{podcast_id}/episodes", limit=50, market="US")


@bp.route("/my-episodes")
def saved_episodes():
    return every("me/episodes", item=lambda entry: entry["episode"], limit=50, market="UA")
