"""Demo mode: an invented library that answers in place of Spotify, Last.fm, lyrics.ovh and Groq.

It starts by itself when there are no Spotify keys, or with DEMO_MODE=1. Artists, songs, verses, topics and audio
numbers are made up. The routes, grouping, tags, scores and ratings are the same code as with real keys.
One album has real recordings with measured numbers: see demo_sound.py.
"""
import json
import os
import re
import zlib
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import numpy as np
from dotenv import load_dotenv

from covers import cover
from models import Rating, User, db

load_dotenv()
ENABLED = os.getenv("DEMO_MODE") == "1" or not (os.getenv("CLIENT_ID") and os.getenv("CLIENT_SECRET"))

# acousticness, danceability, energy, instrumentalness, liveness, loudness, speechiness, tempo, valence
MOODS = {
    "calm": [.86, .36, .20, .02, .11, -15.0, .04, 78, .24],
    "warm": [.55, .57, .45, .01, .13, -9.5, .05, 104, .63],
    "club": [.05, .83, .86, .30, .18, -5.2, .07, 126, .72],
    "drift": [.72, .22, .14, .90, .10, -22.0, .04, 66, .14],
    "rap": [.16, .78, .64, .01, .19, -6.8, .33, 92, .48],
    "rock": [.03, .45, .92, .04, .32, -4.1, .08, 162, .55],
}
RECORDED = json.loads((Path(__file__).parent / "demo_sound.json").read_text())  # song: its file and its 41 measured numbers
SPREAD = [.05, .05, .05, .04, .04, 1.0, .02, 5, .06]

ARTISTS = {  # name: followers, popularity, genres, followed, similar, bio
    "Nila Varrow": (48210, 57, ["Folk", "Acoustic", "Indie"], True, ["Mirela Voss", "Juniper Radio", "Low Orbit Choir"],
                    "Nila Varrow is an invented songwriter who records in kitchens, stairwells and one very patient barn."),
    "Harbour Static": (131400, 66, ["Electronic", "House", "Synthpop"], True, ["Kettle Moon Union", "Low Orbit Choir"],
                       "Harbour Static is an invented duo. They built their first drum machine from a broken parking meter."),
    "Osmo Quarter": (90750, 63, ["Hip-Hop", "Jazz", "Soul"], True, ["Saltglass", "Harbour Static"],
                     "Osmo Quarter is an invented rapper who plays the upright bass on his own records."),
    "Low Orbit Choir": (22980, 44, ["Ambient", "Experimental"], True, ["Nila Varrow", "Mirela Voss"],
                        "Low Orbit Choir is an invented group of four people who have never sung in the same room."),
    "Tin Comet Parade": (76300, 61, ["Rock", "Alternative", "Punk"], True, ["Kettle Moon Union", "Saltglass"],
                         "Tin Comet Parade is an invented band from a town with one stage and three drum kits."),
    "Mirela Voss": (18420, 41, ["Folk", "Dream Pop"], False, ["Nila Varrow"],
                    "Mirela Voss is an invented singer who writes one song for every train she misses."),
    "Saltglass": (35610, 49, ["Soul", "R&B"], False, ["Osmo Quarter"], "Saltglass is an invented soul trio."),
    "Kettle Moon Union": (27150, 46, ["Indie", "Rock"], False, ["Tin Comet Parade"], "Kettle Moon Union is an invented indie band."),
    "Juniper Radio": (12890, 38, ["Indie", "Pop"], False, ["Nila Varrow"], "Juniper Radio is an invented one-person pop project."),
    "Three Functions": (0, 0, ["Electronic", "Ambient"], False, ["Low Orbit Choir", "Harbour Static"],
                        "Three Functions is an invented trio with a real sound. Each member is a function in backend/demo_sound.py, and each has recorded one track."),
}

ALBUMS = {  # name: artist, date, kind, saved, tracks with their moods
    "Paper Weather": ("Nila Varrow", "2024-03-15", "album", True, [
        ("Kitchen Light", "calm"), ("Paper Weather", "calm"), ("Letters to the Barn", "calm"), ("Second Kettle", "warm"),
        ("Every Quiet Mile", "calm"), ("Marigold Street", "warm"), ("Borrowed Coat", "warm"), ("Snow on the Antenna", "calm"),
        ("The Long Way to June", "warm"), ("Goodnight, Radiator", "drift")]),
    "Night Bus Frequencies": ("Harbour Static", "2025-06-06", "album", True, [
        ("Last Stop, First Light", "drift"), ("Neon Umbrella", "club"), ("Parking Meter Disco", "club"), ("Exact Change", "club"),
        ("Window Seat", "warm"), ("Night Bus Frequencies", "club"), ("Tunnel", "drift"), ("Doors Closing", "club"),
        ("Transfer Ticket", "club"), ("Depot", "drift")]),
    "Concrete Orchard": ("Osmo Quarter", "2023-09-22", "album", True, [
        ("Upright", "rap"), ("Concrete Orchard", "rap"), ("Elevator Etiquette", "rap"), ("Aunt Vera's Piano", "calm"),
        ("Bassline for Breakfast", "rap"), ("Plum Tax", "rap"), ("Rooftop Weather Report", "warm"), ("Small Change Sermon", "rap"),
        ("Closing Time at the Orchard", "warm")]),
    "Slow Satellites": ("Low Orbit Choir", "2022-11-04", "album", True, [
        ("Perigee", "drift"), ("Slow Satellites", "drift"), ("Solar Panel Hymn", "drift"), ("Handover", "calm"),
        ("Dust, Cataloguing", "drift"), ("Apogee", "drift"), ("Signal Lost", "calm"), ("Signal Found", "warm")]),
    "Carnival of Small Engines": ("Tin Comet Parade", "2025-02-28", "album", True, [
        ("Ignition Waltz", "rock"), ("Carnival of Small Engines", "rock"), ("Lawnmower Heart", "rock"), ("Two-Stroke Romance", "rock"),
        ("Oil on the Setlist", "rock"), ("Slow Puncture", "calm"), ("Third Drum Kit", "rock"), ("Ferris Wheel Repairman", "warm"),
        ("Spark Plug Lullaby", "calm"), ("Finish Line Is a Rumour", "rock")]),
    "Trains I Missed": ("Mirela Voss", "2024-10-11", "single", False, [
        ("Platform Nine and Counting", "calm"), ("The 7:42", "warm"), ("Lost Property", "calm"), ("Timetable", "warm")]),
    "Shoreline Credit": ("Saltglass", "2023-05-19", "single", False, [
        ("Shoreline Credit", "warm"), ("Tide Table", "rap"), ("Glass Before Sand", "warm")]),
    "Boil Over": ("Kettle Moon Union", "2024-08-02", "single", False, [
        ("Boil Over", "rock"), ("Moon Dues", "club"), ("Whistle First", "rock")]),
    "Soft Reception": ("Juniper Radio", "2025-01-17", "single", False, [
        ("Soft Reception", "warm"), ("Dial Tone Garden", "warm"), ("Between Stations", "calm")]),
    "Made of Numbers": ("Three Functions", "2027-01-02", "single", True, [(song, "recorded") for song in RECORDED]),
}

EARLIER = {  # artist: older releases that only the genre chart uses: name, date, number of songs, genres
    "Nila Varrow": [("Stairwell Sessions", "2019-04-02", 5, ["Acoustic"]), ("Barn Tapes", "2021-10-08", 8, ["Folk", "Acoustic"])],
    "Harbour Static": [("Meter Running", "2020-02-14", 4, ["Techno"]), ("Low Tide Drum Machine", "2022-07-01", 9, ["House", "Electronic"])],
    "Osmo Quarter": [("Corner Shop Tapes", "2018-06", 6, ["Hip-Hop"]), ("Bass Notes", "2020-11-20", 11, ["Jazz", "Hip-Hop"])],
    "Low Orbit Choir": [("Launch Window", "2017", 3, ["Experimental"]), ("Ground Control", "2020-05-15", 7, ["Ambient"])],
    "Tin Comet Parade": [("One Stage Town", "2019-08-30", 10, ["Punk", "Rock"]), ("Spare Parts", "2022-03-11", 6, ["Rock"])],
}

PLAYLISTS = {
    "Late Shift": ("Songs for the walk home.", [
        "Neon Umbrella", "Exact Change", "Night Bus Frequencies", "Doors Closing", "Kitchen Light", "Every Quiet Mile", "Slow Puncture",
        "Upright", "Plum Tax", "Bassline for Breakfast", "Elevator Etiquette", "Perigee", "Apogee", "Tunnel"]),
    "Loud Mornings": ("Faster than coffee.", [
        "Ignition Waltz", "Lawnmower Heart", "Two-Stroke Romance", "Third Drum Kit", "Boil Over", "Parking Meter Disco",
        "Transfer Ticket", "Small Change Sermon", "Concrete Orchard", "Moon Dues"]),
    "Rain Room": ("For windows and tea.", [
        "Paper Weather", "Snow on the Antenna", "Solar Panel Hymn", "Slow Satellites", "Lost Property", "Between Stations",
        "Marigold Street", "Rooftop Weather Report", "Goodnight, Radiator"]),
}
LIKED = ["Neon Umbrella", "Kitchen Light", "Concrete Orchard", "Slow Satellites", "Lawnmower Heart", "Every Quiet Mile", "Plum Tax",
         "Window Seat", "Signal Found", "Two-Stroke Romance", "Marigold Street", "Elevator Etiquette"]
TOP_TRACKS = LIKED + ["Paper Weather", "Exact Change", "Upright", "Ignition Waltz"]

SHOWS = {
    "Reverb for Beginners": ("Echo Desk", "Two invented sound engineers explain one effect per episode.", [
        ("What a Room Remembers", "2025-05-05"), ("Springs, Plates and Stairwells", "2025-05-19"), ("Too Much Is a Setting", "2025-06-02")]),
    "Songs That Never Were": ("Attic Tapes", "A history podcast about records nobody made.", [
        ("The Lost Album of 1974", "2025-04-10"), ("A Hit in One Village", "2025-04-24"), ("The Drummer Who Was a Clock", "2025-05-08")]),
}
SAVED_EPISODES = ["What a Room Remembers", "The Lost Album of 1974", "The Drummer Who Was a Clock"]

VERSES = {  # song: verse, topics in English and in Ukrainian
    "Kitchen Light": ("You left the kitchen light on\nso the dark would have a door\nI count the cups at midnight\nstill one cup more", "home, absence, waiting", "дім, відсутність, чекання"),
    "Paper Weather": ("Paper boats and paper weather\nfolded in a paper sea\nif it rains we go together\nif it's dry, just wait for me", "childhood, loyalty, change", "дитинство, вірність, зміни"),
    "Every Quiet Mile": ("Every quiet mile has a radio\nplaying something no one sent\nI hum along with the road signs\nand forget where the evening went", "travel, solitude, calm", "дорога, самотність, спокій"),
    "Marigold Street": ("Marigold Street has one good tree\nand it leans to hear the news\nwe sat below it, you and me\ntrading secrets, trading shoes", "friendship, youth, place", "дружба, юність, місце"),
    "Neon Umbrella": ("Neon umbrella, open wide\nall the colours fall outside\nstay with me till the signal's green\nbrightest rain I've ever seen", "city, night, desire", "місто, ніч, бажання"),
    "Exact Change": ("Exact change, no receipt\ndancing on the back row seat\ndriver knows the song by now\ntakes the corner, takes a bow", "movement, joy, city", "рух, радість, місто"),
    "Window Seat": ("Window seat, your sleeping face\nflickers past from place to place\nI could tell you, I could wait\nnext stop always comes too late", "love, hesitation, travel", "кохання, вагання, дорога"),
    "Upright": ("Stand up straight like the upright, four strings, no lies\nrent on the first of the month and it still climbs\nI put the city in the low end, let it hum\nthey hear the thunder and they ask me where it's from", "pride, money, music", "гордість, гроші, музика"),
    "Concrete Orchard": ("Planted a word in a car park, watched it grow\nlemons on the lamp posts, high-rise, low\nmy mother keeps the seeds in a biscuit tin\nsays let the concrete know we're moving in", "roots, city, growth", "коріння, місто, зростання"),
    "Elevator Etiquette": ("Press for the ninth floor, look at your feet\neverybody famous till the doors meet\nsmall talk, tall building, same old air\ntook me ten years just to take the stairs", "ambition, society, patience", "амбіції, суспільство, терпіння"),
    "Plum Tax": ("One for the pocket and two for the state\nplums on the pavement, we're running it late\nsweet things cost more when you buy them alone\nshare what you carry, carry it home", "money, sharing, community", "гроші, щедрість, спільнота"),
    "Lawnmower Heart": ("I've got a lawnmower heart, pull twice to start\nit coughs and it swears and it tears me apart\nyou've got a garden, I've got the noise\nlet's ruin a Sunday, let's make it a choice", "love, chaos, energy", "кохання, хаос, енергія"),
    "Two-Stroke Romance": ("Two-stroke romance, smoke and a grin\nhelmet for two and it won't let us in\nfull tank of nothing, a map made of rust\nin loud things and short roads and you I trust", "freedom, trust, youth", "свобода, довіра, юність"),
    "Ignition Waltz": ("One two three, turn the key\nengine says no, then engine says maybe\nthe whole town claps when the headlights show\none two three, here we go", "beginning, hope, community", "початок, надія, спільнота"),
    "Signal Found": ("Hello again, small blinking star\nwe kept your number, here you are\ntell us the dark was only wide\ntell us you're warm on the other side", "distance, reunion, hope", "відстань, зустріч, надія"),
}


RATED = [("Slow Satellites", "album", [8, 9, 9, 10, 9]), ("Neon Umbrella", "track", [7, 8, 9, 7, 10]),
         ("Concrete Orchard", "track", [10, 9, 8, 9, 8]), ("Lawnmower Heart", "track", [6, 7, 8, 9, 7]), ("Paper Weather", "album", [9, 8, 7, 7, 6])]


def add_listener():
    """The id of the demo user. The first call creates the user with a few ratings."""
    user = User.query.filter_by(spotify_id="demo").first()
    if not user:
        user = User(spotify_id="demo")
        db.session.add(user)
        db.session.flush()
        for name, kind, scores in RATED:
            title = name if kind == "album" else ALBUM_OF[name]
            total = round(sum(scores[:4]) * 1.4 * (1 + 0.06747 * (scores[4] - 1)))  # the same formula as frontend/src/logic.js
            db.session.add(Rating(user_id=user.id, spotify_id=ref(name), name=name, type=kind, artist=ALBUMS[title][0],
                                  scores=scores, total_score=total, cover_url=cover(title)[0]["url"]))
        db.session.commit()
    return user.id


def ref(name):
    """A stable id made from the name."""
    return f"demo{zlib.crc32(name.encode()):08x}"


def artist(name):
    followers, popularity, genres, *_ = ARTISTS[name]
    return {"id": ref(name), "name": name, "type": "artist", "followers": {"total": followers}, "popularity": popularity,
            "genres": [g.lower() for g in genres], "images": cover(name, person=True), "external_urls": {"spotify": None}}


def album(name):
    author, date, kind, _, songs = ALBUMS[name]
    return {"id": ref(name), "name": name, "album_type": kind, "release_date": date, "total_tracks": len(songs),
            "label": "Invented Records", "artists": [artist(author)], "images": cover(name), "external_urls": {"spotify": None}}


MOOD_OF = {song: mood for *_, songs in ALBUMS.values() for song, mood in songs}
ALBUM_OF = {song: name for name, (*_, songs) in ALBUMS.items() for song, _ in songs}
SONG_BY_ID = {ref(song): song for song in MOOD_OF}


def track(song, full=True):
    seed = zlib.crc32(song.encode())
    body = {"id": ref(song), "name": song, "type": "track", "duration_ms": 130000 + seed % 150000,
            "artists": [artist(ALBUMS[ALBUM_OF[song]][0])], "external_urls": {"spotify": None}}
    if song in RECORDED:
        body |= {"recording": RECORDED[song]["file"], "duration_ms": 60000}
    return body | {"album": album(ALBUM_OF[song]), "popularity": 30 + seed % 50} if full else body


def episode(title):
    show = next(s for s, (*_, episodes) in SHOWS.items() if title in dict(episodes))
    return {"id": ref(title), "name": title, "release_date": dict(SHOWS[show][2])[title], "images": cover(show),
            "description": f"An invented episode of {show}.", "show": podcast(show), "external_urls": {"spotify": None}}


def podcast(name):
    publisher, description, episodes = SHOWS[name]
    return {"id": ref(name), "name": name, "publisher": publisher, "description": description, "images": cover(name),
            "total_episodes": len(episodes), "external_urls": {"spotify": None}}


def playlist(name):
    description, songs = PLAYLISTS[name]
    records = list(dict.fromkeys(ALBUM_OF[song] for song in songs))
    return {"id": ref(name), "name": name, "description": description, "images": cover(name, records=records), "public": False, "collaborative": False,
            "owner": {"display_name": "Demo Listener"}, "tracks": {"total": len(songs)}, "external_urls": {"spotify": None}}


def releases(name):
    old = [{"id": ref(title), "name": title, "release_date": date, "album_type": "album", "images": cover(title),
            "external_urls": {"spotify": None}} for title, date, *_ in EARLIER.get(name, [])]
    return old + [album(title) for title, (author, *_) in ALBUMS.items() if author == name]


def features(track_id):
    """41 audio numbers for a song: nine as ReccoBeats gives them, the rest as librosa does. Invented, if the song has no recording."""
    song = SONG_BY_ID.get(track_id)
    if not song:
        return None
    if song in RECORDED:
        return np.array(RECORDED[song]["numbers"])
    noise = np.random.RandomState(zlib.crc32(song.encode()))
    base = MOODS[MOOD_OF[song]]
    high = np.array(base) + noise.normal(0, 1, 9) * SPREAD
    high[[0, 1, 2, 3, 4, 6, 8]] = high[[0, 1, 2, 3, 4, 6, 8]].clip(0, 1)
    low = np.concatenate([[-260 + 200 * base[2], 95 - 40 * base[2]] + [0.0] * 11, [0.4] * 12, [21.0] * 7])
    return np.round(np.concatenate([high, low + noise.normal(0, 1, 32) * ([12, 8] + [5] * 11 + [.05] * 12 + [1.5] * 7)]), 4)


def lastfm(query):
    name, song = query.get("artist"), query.get("track")
    if query["method"] == "artist.getsimilar":
        return {"similarartists": {"artist": [{"name": n} for n in ARTISTS.get(name, [None] * 5)[4] or []]}}
    if query["method"] == "artist.getinfo":
        return {"artist": {"bio": {"content": ARTISTS[name][5]}}} if name in ARTISTS else {}
    if query["method"] == "track.getsimilar":
        # the real Last.fm goes by what people listen to. Here it is the mood too: the demo shows the numbers of both songs side by side
        likely = [s for n in ARTISTS[name][4] for author, *_, songs in ALBUMS.values() if author == n for s, mood in songs if mood == MOOD_OF[song]]
        return {"similartracks": {"track": [{"name": s, "artist": {"name": ALBUMS[ALBUM_OF[s]][0]}} for s in likely[:int(query["limit"])]]}}
    if query["method"] == "track.gettoptags":
        old = next((tags for title, _, _, tags in EARLIER.get(name, []) if song.startswith(title)), None)
        return {"toptags": {"tag": [{"name": g} for g in old or ARTISTS[name][2][:1 + len(song) % 3]]}}


def search(query):
    plain = lambda text: " ".join(re.sub(r"[^\w ]", "", text.lower()).split())
    words = plain(query["q"])
    fits = lambda text: all(word in plain(text) for word in words.split())
    songs = [s for s in MOOD_OF if plain(s) in words or fits(f"{s} {ALBUMS[ALBUM_OF[s]][0]}")]
    items = {"artist": lambda: [artist(n) for n in ARTISTS if fits(n) or plain(n) in words],
             "album": lambda: [album(n) for n in ALBUMS if fits(f"{n} {ALBUMS[n][0]}")],
             "track": lambda: [track(s) for s in sorted(songs, key=lambda s: not words.startswith(plain(s)))]}[query["type"]]()
    return {f"{query['type']}s": {"items": items[:int(query.get("limit", 20))]}}


def spotify(path, query):
    pages = lambda items: {"items": items, "total": len(items), "next": None}
    turned = lambda names: names[(shift := {"medium_term": 3, "long_term": 7}.get(query.get("time_range"), 0)):] + names[:shift]
    whole = {
        "me": lambda: {"display_name": "Demo Listener", "product": "demo", "images": cover("Demo Listener", person=True)},
        "me/tracks": lambda: pages([{"track": track(s)} for s in LIKED]),
        "me/playlists": lambda: pages([playlist(n) for n in PLAYLISTS]),
        "me/albums": lambda: pages([{"album": album(n) | {"tracks": pages([track(s, full=False) for s, _ in a[4]])}} for n, a in ALBUMS.items() if a[3]]),
        "me/following": lambda: {"artists": pages([artist(n) for n, a in ARTISTS.items() if a[3]])},
        "me/shows": lambda: pages([{"show": podcast(n)} for n in SHOWS]),
        "me/episodes": lambda: pages([{"episode": episode(n)} for n in SAVED_EPISODES]),
        "me/top/artists": lambda: pages([artist(n) for n in turned([n for n, a in ARTISTS.items() if a[3]])]),
        "me/top/tracks": lambda: pages([track(s) for s in turned(TOP_TRACKS)]),
        "search": lambda: search(query),
    }
    if path in whole:
        return whole[path]()

    kind, key, *rest = path.split("/")
    rest = "/".join(rest)
    old = {ref(title): (title, count) for group in EARLIER.values() for title, _, count, _ in group}
    if kind == "albums" and rest == "tracks" and key in old:
        title, count = old[key]
        return pages([{"name": f"{title}, part {i + 1}"} for i in range(count)])
    names = {"tracks": MOOD_OF, "albums": ALBUMS, "artists": ARTISTS, "playlists": PLAYLISTS, "shows": SHOWS}.get(kind, [])
    name = next((n for n in names if ref(n) == key), None)
    if name is None:
        return None
    answers = {
        "tracks": lambda: track(name),
        "albums": lambda: album(name),
        "albums/tracks": lambda: pages([track(s, full=False) for s, _ in ALBUMS[name][4]]),
        "artists": lambda: artist(name),
        "artists/albums": lambda: pages(releases(name)),
        "artists/top-tracks": lambda: {"tracks": [track(s) for s in MOOD_OF if ALBUMS[ALBUM_OF[s]][0] == name]},
        "playlists": lambda: playlist(name),
        "playlists/items": lambda: pages([{"item": track(s)} for s in PLAYLISTS[name][1]]),
        "shows": lambda: podcast(name),
        "shows/episodes": lambda: pages([episode(title) for title, _ in SHOWS[name][2]]),
    }
    return answers.get(f"{kind}/{rest}".strip("/"), lambda: None)()


class Reply:
    headers = {}

    def __init__(self, body):
        self.status_code = 404 if body is None else 200
        self.body = {"error": "Not in the demo library"} if body is None else body

    def json(self):
        return self.body


def answer(url, params=None, json=None, **_):
    """The same call as requests.get or requests.post. An address without a demo answer gets 404."""
    parts = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()} | (params or {})
    body = None
    if parts.netloc == "api.spotify.com":
        body = spotify(parts.path.removeprefix("/v1/"), query)
    elif parts.netloc == "ws.audioscrobbler.com":
        body = lastfm(query)
    elif parts.netloc == "api.lyrics.ovh":
        song = unquote(parts.path).split("/", 3)[3]
        body = {"lyrics": VERSES[song][0]} if song in VERSES else None
    elif parts.netloc == "api.groq.com":
        prompt = json["messages"][0]["content"]
        topics = next((both for verse, *both in VERSES.values() if verse in prompt), None)
        body = topics and {"choices": [{"message": {"content": topics["in Ukrainian" in prompt]}}]}
    return Reply(body)
