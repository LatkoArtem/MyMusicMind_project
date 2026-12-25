"""Everything saved in the Spotify library: songs, playlists, albums, artists, podcasts and episodes."""
import requests
from flask import Blueprint, jsonify, session

bp = Blueprint("library", __name__)


@bp.route("/liked-songs")
def liked_songs():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/tracks"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0}

    all_tracks = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch liked songs", "details": response.json()}), response.status_code

        data = response.json()
        all_tracks["items"].extend(data.get("items", []))
        all_tracks["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_tracks)


@bp.route("/playlists")
def playlists():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/playlists"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0}

    all_playlists = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch playlists"}), response.status_code

        data = response.json()

        playlists_only = data.get("items", [])

        all_playlists["items"].extend(playlists_only)
        all_playlists["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_playlists)


@bp.route("/playlists/<playlist_id>")
def get_playlist_details(playlist_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/playlists/{playlist_id}"
    headers = {"Authorization": f"Bearer {access_token}"}

    response = requests.get(url, headers=headers)

    if response.status_code != 200:
        return jsonify({"error": "Failed to fetch playlist details"}), response.status_code

    return jsonify(response.json())


@bp.route("/playlists/<playlist_id>/tracks")
def playlist_tracks(playlist_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50}

    all_tracks = {"items": [], "total": 0}
    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch playlist tracks"}), response.status_code
        data = response.json()
        all_tracks["items"].extend(data.get("items", []))
        all_tracks["total"] = data.get("total", 0)
        url = data.get("next")
        params = None

    return jsonify(all_tracks)


@bp.route("/albums")
def albums():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/albums"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0}

    all_albums = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch albums", "details": response.json()}), response.status_code

        data = response.json()

        albums_only = [item["album"] for item in data.get("items", [])]

        all_albums["items"].extend(albums_only)
        all_albums["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_albums)


@bp.route("/albums/<album_id>")
def get_album_details(album_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/albums/{album_id}"
    headers = {"Authorization": f"Bearer {access_token}"}

    response = requests.get(url, headers=headers)
    if response.status_code != 200:
        return jsonify({"error": "Failed to fetch album details", "details": response.json()}), response.status_code

    return jsonify(response.json())


@bp.route("/albums/<album_id>/tracks")
def album_tracks(album_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50}

    all_tracks = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch album tracks"}), response.status_code
        data = response.json()
        all_tracks["items"].extend(data.get("items", []))
        all_tracks["total"] = data.get("total", 0)
        url = data.get("next")
        params = None

    return jsonify(all_tracks)


@bp.route("/artists")
def artists():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/following"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"type": "artist", "limit": 50}

    all_artists = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch artists", "details": response.json()}), response.status_code

        data = response.json()
        artists_data = data.get("artists", {})
        all_artists["items"].extend(artists_data.get("items", []))
        all_artists["total"] = artists_data.get("total", 0)

        url = artists_data.get("next")
        params = None

    return jsonify(all_artists)


@bp.route("/artists/<artist_id>")
def get_artist_details(artist_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/artists/{artist_id}"
    headers = {"Authorization": f"Bearer {access_token}"}

    response = requests.get(url, headers=headers)
    if response.status_code != 200:
        return jsonify({"error": "Failed to fetch artist details"}), response.status_code

    return jsonify(response.json())


@bp.route("/artists/<artist_id>/top-tracks")
def get_artist_top_tracks(artist_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/artists/{artist_id}/top-tracks"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"market": "US"}

    response = requests.get(url, headers=headers, params=params)
    if response.status_code != 200:
        return jsonify({"error": "Failed to fetch artist top tracks"}), response.status_code

    return jsonify(response.json())


@bp.route("/podcasts")
def podcasts():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/shows"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0}

    all_podcasts = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch podcasts", "details": response.json()}), response.status_code

        data = response.json()

        shows_only = [item["show"] for item in data.get("items", [])]
        all_podcasts["items"].extend(shows_only)
        all_podcasts["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_podcasts)


@bp.route("/podcasts/<podcast_id>")
def get_podcast_details(podcast_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/shows/{podcast_id}"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"market": "US"}

    response = requests.get(url, headers=headers, params=params)
    if response.status_code != 200:
        return jsonify({"error": "Failed to fetch podcast details", "details": response.json()}), response.status_code

    return jsonify(response.json())


@bp.route("/podcasts/<podcast_id>/episodes")
def get_podcast_episodes(podcast_id):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = f"https://api.spotify.com/v1/shows/{podcast_id}/episodes"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0, "market": "US"}

    all_episodes = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch podcast episodes", "details": response.json()}), response.status_code

        data = response.json()
        all_episodes["items"].extend(data.get("items", []))
        all_episodes["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_episodes)


@bp.route("/my-episodes")
def get_saved_episodes():
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Unauthorized"}), 401

    url = "https://api.spotify.com/v1/me/episodes"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": 50, "offset": 0, "market": "UA"}

    all_episodes = {"items": [], "total": 0}

    while url:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return jsonify({
                "error": "Failed to fetch saved episodes",
                "details": response.json()
            }), response.status_code

        data = response.json()

        episodes_only = [item["episode"] for item in data.get("items", []) if "episode" in item]

        all_episodes["items"].extend(episodes_only)
        all_episodes["total"] = data.get("total", 0)

        url = data.get("next")
        params = None

    return jsonify(all_episodes)
