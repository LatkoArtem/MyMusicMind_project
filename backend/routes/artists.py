"""The artist page: biography, latest release, similar artists and genres by year."""
import os
import re
from collections import defaultdict
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, session

from spotify import get_spotify_headers

LASTFM_API_KEY = os.getenv("LASTFM_API_KEY")

bp = Blueprint("artists", __name__)


@bp.route("/similar_artists/<artist_name>")
def get_similar_artists_combined(artist_name):
    # 1. Отримуємо схожих артистів з Last.fm
    lastfm_url = "https://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "artist.getsimilar",
        "artist": artist_name,
        "api_key": LASTFM_API_KEY,
        "format": "json",
        "limit": 12
    }
    lastfm_response = requests.get(lastfm_url, params=params)
    lastfm_data = lastfm_response.json()

    if "similarartists" not in lastfm_data:
        return jsonify({"error": "No similar artists found on Last.fm"}), 404

    similar_names = [a["name"] for a in lastfm_data["similarartists"]["artist"]]

    # 2. Шукаємо кожного артиста на Spotify
    headers = get_spotify_headers()
    if not headers:
        return jsonify({"error": "Spotify access token missing"}), 401

    result = []
    seen_ids = set()
    for name in similar_names:
        search_params = {
            "q": name,
            "type": "artist",
            "limit": 5
        }
        spotify_response = requests.get(f"https://api.spotify.com/v1/search", headers=headers, params=search_params)
        spotify_data = spotify_response.json()

        artists = spotify_data.get("artists", {}).get("items", [])
        if not artists:
            continue

        name_lower = name.lower()
        matched_artist = None
        for artist in artists:
            if artist["name"].lower() == name_lower:
                matched_artist = artist
                break
        if matched_artist is None:
            matched_artist = artists[0]

        if matched_artist["followers"]["total"] < 5000:
            continue

        if matched_artist["id"] in seen_ids:
            continue

        seen_ids.add(matched_artist["id"])
        result.append({
            "id": matched_artist["id"],
            "name": matched_artist["name"],
            "spotify_url": matched_artist["external_urls"]["spotify"],
            "image": matched_artist["images"][0]["url"] if matched_artist["images"] else None,
        })

    return jsonify(result)


@bp.route("/artist_info/<info_type>/<value>")
def artist_info(info_type, value):
    access_token = session.get("access_token")
    if not access_token:
        return jsonify({"error": "Spotify access token missing"}), 401

    headers = {"Authorization": f"Bearer {access_token}"}

    artist_name = None
    image = None
    followers = None
    spotify_url = None

    if info_type == "id":
        spotify_resp = requests.get(f"https://api.spotify.com/v1/artists/{value}", headers=headers)
        if spotify_resp.status_code != 200:
            return jsonify({"error": "Spotify artist fetch failed"}), 404
        spotify_data = spotify_resp.json()
        artist_name = spotify_data.get("name")
        image = spotify_data["images"][0]["url"] if spotify_data.get("images") else None
        followers = spotify_data.get("followers", {}).get("total", None)
        spotify_url = spotify_data.get("external_urls", {}).get("spotify")

    elif info_type == "name":
        search_resp = requests.get(
            "https://api.spotify.com/v1/search",
            headers=headers,
            params={"q": value, "type": "artist", "limit": 5},
        )
        if search_resp.status_code != 200:
            return jsonify({"error": "Spotify search failed"}), 404
        data = search_resp.json()
        artists = data["artists"]["items"]
        if not artists:
            return jsonify({"error": "Artist not found"}), 404

        value_lower = value.lower()
        artist = None
        for a in artists:
            if a["name"].lower() == value_lower:
                artist = a
                break
        if artist is None:
            artist = artists[0]

        artist_name = artist["name"]
        image = artist["images"][0]["url"] if artist.get("images") else None
        followers = artist.get("followers", {}).get("total", None)
        spotify_url = artist.get("external_urls", {}).get("spotify")

    else:
        return jsonify({"error": "Invalid info_type. Must be 'id' or 'name'."}), 400

    # Біографія з Last.fm
    lastfm_url = "https://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "artist.getinfo",
        "artist": artist_name,
        "api_key": LASTFM_API_KEY,
        "format": "json"
    }
    lastfm_response = requests.get(lastfm_url, params=params)
    lastfm_data = lastfm_response.json()

    bio = None
    if "artist" in lastfm_data and "bio" in lastfm_data["artist"]:
        raw_html = lastfm_data["artist"]["bio"].get("content") or lastfm_data["artist"]["bio"].get("summary", "")
        if raw_html:
            soup = BeautifulSoup(raw_html, "html.parser")
            cleaned_text = soup.get_text()
            cleaned_text = re.split(r'Read more on Last\.fm', cleaned_text)[0].strip()
            bio = cleaned_text

    return jsonify({
        "name": artist_name,
        "image": image,
        "followers": followers,
        "bio": bio,
        "spotify_url": spotify_url
    })


@bp.route("/artist_latest_release/<artist_name>")
def artist_latest_release(artist_name):
    headers = get_spotify_headers()

    # Крок 1: Знайти артиста по імені
    search_url = "https://api.spotify.com/v1/search"
    search_params = {
        "q": artist_name,
        "type": "artist",
        "limit": 5,
    }
    search_resp = requests.get(search_url, headers=headers, params=search_params)
    search_data = search_resp.json()

    if "artists" not in search_data or len(search_data["artists"]["items"]) == 0:
        return jsonify({"error": "Artist not found"}), 404

    artist_name_lower = artist_name.lower()
    best_artist = None
    for artist in search_data["artists"]["items"]:
        if artist["name"].lower() == artist_name_lower:
            best_artist = artist
            break

    if best_artist is None:
        best_artist = search_data["artists"]["items"][0]

    artist_id = best_artist["id"]

    # Крок 2: Отримати всі релізи (обмежимося 20, або збільш за бажанням)
    albums_url = f"https://api.spotify.com/v1/artists/{artist_id}/albums"
    albums_params = {
        "include_groups": "album,single",
        "limit": 20,
        "market": "US",
    }
    albums_resp = requests.get(albums_url, headers=headers, params=albums_params)
    albums_data = albums_resp.json()

    if "items" not in albums_data or len(albums_data["items"]) == 0:
        return jsonify({"error": "No releases found"}), 404

    def parse_release_date(album):
        try:
            return datetime.strptime(album["release_date"], "%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(album["release_date"], "%Y-%m")
            except ValueError:
                return datetime.strptime(album["release_date"], "%Y")

    sorted_albums = sorted(albums_data["items"], key=parse_release_date, reverse=True)
    latest = sorted_albums[0]

    return jsonify({
        "name": latest["name"],
        "release_date": latest["release_date"],
        "release_type": latest["album_type"],  # "album" або "single"
        "spotify_url": latest["external_urls"]["spotify"],
        "image": latest["images"][0]["url"] if latest["images"] else None,
    })


def get_all_album_tracks(album_id, headers):
    tracks = []
    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks?limit=50"

    while url:
        resp = requests.get(url, headers=headers)
        if resp.status_code != 200:
            print(f"❌ Error fetching tracks for album {album_id}")
            break

        data = resp.json()
        tracks.extend(data.get("items", []))
        url = data.get("next")

    return tracks


ALLOWED_GENRES = {
    "Rap", "Hip-Hop", "R&B", "Pop", "Rock", "Country", "Jazz", "Blues",
    "Electronic", "Dance", "Soul", "Funk", "Reggae", "Metal", "Punk",
    "Classical", "Indie", "Alternative", "Latin", "Disco", "Gospel",
    "Trap", "House", "Techno", "Dubstep", "Ambient", "K-Pop", "Grime",
    "Ska", "Bluegrass", "Electro", "Drum & Bass", "Chillout", "Synthpop",
    "Garage", "Trap Soul", "Lo-fi Hip-Hop", "Electro Swing", "Future Bass",
    "Vaporwave", "Tropical House", "Post-Rock", "Shoegaze", "Dream Pop",
    "Neo-Soul", "Emo", "Hard Rock", "Progressive Rock", "Folk", "Acoustic",
    "Experimental", "Chillwave", "Trap Rap", "Christian", "Musical Theatre"
}


def get_all_album_tracks(album_id, headers):
    tracks = []
    url = f"https://api.spotify.com/v1/albums/{album_id}/tracks"
    params = {"limit": 50, "market": "US"}
    while url:
        resp = requests.get(url, headers=headers, params=params)
        data = resp.json()
        tracks.extend(data.get("items", []))
        url = data.get("next")
        params = None
    return tracks


def get_lastfm_track_tags(artist_name, track_name):
    url = "http://ws.audioscrobbler.com/2.0/"
    params = {
        "method": "track.gettoptags",
        "artist": artist_name,
        "track": track_name,
        "api_key": LASTFM_API_KEY,
        "format": "json"
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        tags = data.get("toptags", {}).get("tag", [])
        if isinstance(tags, dict):
            tags = [tags]  # один тег
        return [tag["name"] for tag in tags if tag["name"] in ALLOWED_GENRES]
    except Exception as e:
        print(f"❌ Last.fm error for '{track_name}': {e}")
        return []


@bp.route("/genre_evolution/<artist_name>")
def genre_evolution(artist_name):
    headers = get_spotify_headers()

    search_resp = requests.get(
        "https://api.spotify.com/v1/search",
        headers=headers,
        params={"q": artist_name, "type": "artist", "limit": 5}
    )
    search_data = search_resp.json()
    if "artists" not in search_data or not search_data["artists"]["items"]:
        return jsonify({"error": "Artist not found"}), 404

    artist_name_lower = artist_name.lower()
    best_artist = next(
        (a for a in search_data["artists"]["items"] if a["name"].lower() == artist_name_lower),
        search_data["artists"]["items"][0]
    )

    artist_id = best_artist["id"]
    print(f"Using artist: {best_artist['name']} with ID: {artist_id}")

    albums_url = f"https://api.spotify.com/v1/artists/{artist_id}/albums"
    albums_params = {"include_groups": "album,single", "limit": 50, "market": "US"}
    all_albums = []
    while albums_url:
        resp = requests.get(albums_url, headers=headers, params=albums_params)
        data = resp.json()
        all_albums.extend(data.get("items", []))
        albums_url = data.get("next")
        albums_params = None

    if not all_albums:
        return jsonify({"error": "No albums found"}), 404

    genre_by_year = defaultdict(lambda: defaultdict(int))
    tracks_count_by_year = defaultdict(int)
    seen_tracks_per_year = defaultdict(set)
    detailed_output = []

    def album_release_key(album):
        release_date = album.get("release_date", "")
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(release_date, fmt)
            except:
                continue
        return datetime.min

    all_albums = sorted(all_albums, key=album_release_key)

    for album in all_albums:
        release_date = album.get("release_date", "")
        year = None
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                year = datetime.strptime(release_date, fmt).year
                break
            except:
                continue
        if not year:
            continue

        album_name = album.get("name", "Unknown Album")
        tracks = get_all_album_tracks(album["id"], headers)
        album_tracks_for_output = []

        for track in tracks:
            track_name = track["name"].strip().lower()
            if track_name in seen_tracks_per_year[year]:
                continue
            seen_tracks_per_year[year].add(track_name)

            tracks_count_by_year[year] += 1
            album_tracks_for_output.append(track["name"])

            tags = get_lastfm_track_tags(best_artist["name"], track["name"])
            for tag in tags:
                genre_by_year[str(year)][tag] += 1

        detailed_output.append({
            "album_name": album_name,
            "release_date": release_date,
            "year": year,
            "tracks": album_tracks_for_output
        })

    print("\n=== Albums and tracks used in analysis ===")
    for item in detailed_output:
        print(f"{item['release_date']} — {item['album_name']} ({len(item['tracks'])} tracks):")
        for t in item['tracks']:
            print(f"   - {t}")
    print("=== End of list ===\n")

    result = {}
    all_years = set(tracks_count_by_year.keys()) | set(int(y) for y in genre_by_year.keys())
    for year in sorted(all_years):
        year_str = str(year)
        result[year_str] = {
            "totalTracks": tracks_count_by_year.get(year, 0),
            "genres": genre_by_year.get(year_str, {})
        }

    return jsonify(result)
