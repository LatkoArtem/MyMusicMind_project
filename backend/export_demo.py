"""Saves the answers of the demo server to one file, so that the published demo works without a server.

python backend/export_demo.py frontend/build/demo.json

Every answer goes through the same routes as in the app. frontend/src/demoServer.js finds them by address.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, urlencode


def collect(client):
    """client is a test client of the app in demo mode."""
    import demo
    from routes.ratings import short

    saved = {}

    def get(path):
        reply = client.get(path)
        if reply.status_code != 200:
            raise RuntimeError(f"{path} answered {reply.status_code}")
        saved[path] = reply.get_json()
        return saved[path]

    get("/profile")
    get("/api/ratings")
    get("/liked-songs")
    get("/my-episodes")
    for kind in ("albums", "playlists"):
        get(f"/{kind}")
    get("/artists")
    for show in get("/podcasts")["items"]:
        get(f"/podcasts/{show['id']}")
        get(f"/podcasts/{show['id']}/episodes")
    # also the albums and artists that are not in the library: search and recommendations lead to them
    for kind, names in (("album", demo.ALBUMS), ("playlist", demo.PLAYLISTS)):
        for name in names:
            get(f"/{kind}s/{demo.ref(name)}")
            get(f"/{kind}s/{demo.ref(name)}/tracks")
            get(f"/analyze_{kind}/{demo.ref(name)}")
    for name in demo.ARTISTS:
        get(f"/artists/{demo.ref(name)}")
        get(f"/artists/{demo.ref(name)}/top-tracks")
        get(f"/artist_info/id/{demo.ref(name)}")
        for part in ("similar_artists", "artist_latest_release", "genre_evolution"):
            get(f"/{part}/{quote(name)}")

    topics = {}
    for song in demo.MOOD_OF:
        artist = demo.ALBUMS[demo.ALBUM_OF[song]][0]
        if song in demo.VERSES:
            lyrics = get("/get_lyrics?" + urlencode({"song": song, "artist": artist, "track_id": demo.ref(song)}))["lyrics"]
            topics[demo.ref(song)] = {language: demo.VERSES[song][n].split(", ") for n, language in enumerate(("en", "uk"), 1)}
            assert lyrics == demo.VERSES[song][0]

    recommendations = {}
    for period in ("short_term", "medium_term", "long_term"):
        artists = get(f"/spotify/top-artists?time_range={period}&limit=20")["items"]
        tracks = get(f"/spotify/top-tracks?time_range={period}&limit=50")["items"]
        reply = client.post("/spotify/recommendations", json={"topTracks": tracks[:25], "topArtists": artists[:10]})
        recommendations[tracks[0]["id"]] = reply.get_json()

    search = {"tracks": [short(demo.track(song), "track") for song in demo.MOOD_OF],
              "albums": [short(demo.album(name), "album") for name in demo.ALBUMS]}
    for kind, items in search.items():
        for item in items:
            get(f"/api/{kind[:-1]}/{item['id']}")
    for item in search["tracks"]:
        get(f"/track_sound/{item['id']}")
    return {"get": saved, "search": search, "topics": topics, "recommendations": recommendations}


def pack(answers):
    """A cover is written into every track of its album. The file keeps each cover once."""
    covers = {}

    def short(value):
        if isinstance(value, dict):
            return {key: short(part) for key, part in value.items()}
        if isinstance(value, list):
            return [short(part) for part in value]
        if isinstance(value, str) and value.startswith("data:image"):
            return f"cover:{covers.setdefault(value, len(covers))}"
        return value

    return json.dumps(short(answers) | {"covers": list(covers)}, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ.update(DEMO_MODE="1", DATABASE_URL=f"sqlite:///{Path(folder).as_posix()}/demo.db")
        from app import app

        target = Path(sys.argv[1])
        target.write_text(pack(collect(app.test_client())), encoding="utf-8")
        print(f"{target}: {target.stat().st_size / 1024:.0f} KB")
