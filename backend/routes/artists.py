"""The artist page: biography, latest release, similar artists and genres by year."""
import re
from collections import defaultdict
from datetime import datetime

from bs4 import BeautifulSoup
from flask import Blueprint, jsonify

import lastfm
import spotify

bp = Blueprint("artists", __name__)
bp.before_request(spotify.need_token)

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


def followers(artist):
    """None when Spotify does not send the number: keys made after February 2026 do not get it."""
    return (artist.get("followers") or {}).get("total")


def link(item):
    return item.get("external_urls", {}).get("spotify")


@bp.route("/similar_artists/<path:artist_name>")  # path: a name may have a slash, like AC/DC
def similar_artists(artist_name):
    names = [a["name"] for a in lastfm.similar_artists(artist_name, limit=12)]
    if not names:
        return jsonify({"error": "No similar artists found on Last.fm"}), 404
    found = {}
    for artist in filter(None, map(spotify.find_artist, names)):
        if followers(artist) is None or followers(artist) >= 5000:
            found.setdefault(artist["id"], {
                "id": artist["id"], "name": artist["name"], "spotify_url": link(artist), "image": spotify.picture(artist)})
    return jsonify(list(found.values()))


@bp.route("/artist_info/<info_type>/<path:value>")
def artist_info(info_type, value):
    if info_type == "id":
        reply = spotify.call(f"artists/{value}")
        artist = reply.json() if reply.status_code == 200 else None
    elif info_type == "name":
        artist = spotify.find_artist(value)
    else:
        return jsonify({"error": "Invalid info_type. Must be 'id' or 'name'."}), 400
    if not artist:
        return jsonify({"error": "Artist not found"}), 404

    bio = lastfm.call("artist.getinfo", artist=artist["name"]).get("artist", {}).get("bio", {})
    text = BeautifulSoup(bio.get("content") or bio.get("summary") or "", "html.parser").get_text()
    return jsonify({
        "name": artist["name"], "image": spotify.picture(artist), "followers": followers(artist),
        "bio": re.split(r"Read more on Last\.fm", text)[0].strip() or None, "spotify_url": link(artist)})


def release_date(album):
    """Spotify gives a day, a month or only a year."""
    for form in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(album.get("release_date") or "", form)
        except ValueError:
            continue
    return datetime.min


def every(path, **params):
    items = []
    while path:
        data = spotify.call(path, **params).json()
        items, path, params = items + data.get("items", []), data.get("next"), {}
    return items


@bp.route("/artist_latest_release/<path:artist_name>")
def artist_latest_release(artist_name):
    artist = spotify.find_artist(artist_name)
    if not artist:
        return jsonify({"error": "Artist not found"}), 404
    albums = spotify.call(f"artists/{artist['id']}/albums", include_groups="album,single", limit=10, market="US").json().get("items")
    if not albums:
        return jsonify({"error": "No releases found"}), 404
    latest = max(albums, key=release_date)
    return jsonify({"name": latest["name"], "release_date": latest["release_date"], "release_type": latest["album_type"],
                    "spotify_url": link(latest), "image": spotify.picture(latest)})


def genres(artist_name, track_name):
    tags = lastfm.call("track.gettoptags", artist=artist_name, track=track_name).get("toptags", {}).get("tag", [])
    tags = [tags] if isinstance(tags, dict) else tags  # Last.fm sends a single tag without a list
    return [tag["name"] for tag in tags if tag["name"] in ALLOWED_GENRES]


@bp.route("/genre_evolution/<path:artist_name>")
def genre_evolution(artist_name):
    artist = spotify.find_artist(artist_name)
    if not artist:
        return jsonify({"error": "Artist not found"}), 404
    albums = every(f"artists/{artist['id']}/albums", include_groups="album,single", limit=10, market="US")
    if not albums:
        return jsonify({"error": "No albums found"}), 404

    songs, counts = defaultdict(set), defaultdict(lambda: defaultdict(int))
    for album in sorted(albums, key=release_date):
        year = release_date(album).year
        if year == datetime.min.year:
            continue
        for track in every(f"albums/{album['id']}/tracks", limit=50, market="US"):
            title = track["name"].strip().lower()
            if title in songs[year]:  # the same song on a single and on an album counts once a year
                continue
            songs[year].add(title)
            for genre in genres(artist["name"], track["name"]):
                counts[year][genre] += 1
    return jsonify({str(year): {"totalTracks": len(songs[year]), "genres": counts[year]} for year in sorted(songs)})
