<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="MyMusicMind: a pulsar with its magnetic field, drawn with the project's own code" width="100%">
</picture>
</p>

Reads your Spotify library and shows what is behind your taste: how an album or a playlist sounds, which of its tracks belong together, what the songs are about. It is for people who want to look at their own music from the side. The interface is in English and Ukrainian.

Without Spotify keys it starts in demo mode with an invented library. All screenshots here show the demo.

<img src="assets/screens/library.webp" alt="Liked songs page: twelve invented songs in a grid, a search field and a bar at the top that says this is demo mode" width="100%">

> [!NOTE]
> This project is not affiliated with Spotify. With real keys it downloads audio from YouTube for analysis, and the terms of YouTube do not allow that. The demo downloads nothing.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- Browse liked songs, playlists, albums, artists, podcasts and episodes, search them and switch between a grid and a list.
- Open an album or a playlist to see its sound on a radar chart and how similar its tracks are, in percent.
- See the tracks in groups found by KMeans. Point at a dot to read the tags of the track, click it to see its own chart.
- Read the lyrics of a song and get three words about its topics.
- Open an artist to see the latest release, similar artists, and how many tracks of which genres came out each year.
- See your top artists and tracks for 4 weeks, 6 months and all time, and ask for recommendations.
- Rate a track or an album with five marks from 1 to 10. They make a score of up to 90.

<img src="assets/screens/album.webp" alt="Album page Paper Weather: a radar chart of nine sound features, consistency 89.80%, and ten tracks as dots in two groups" width="100%">

<img src="assets/screens/groups.webp" alt="Playlist page Late Shift: tracks as dots coloured by group, the tags of the track Bassline for Breakfast and its own radar chart" width="100%">

## How it is built

```mermaid
flowchart LR
  A["Library<br/>Spotify"]:::warm --> B["Audio<br/>yt-dlp"]:::soft --> C["Sound in numbers<br/>ReccoBeats, librosa"]:::soft --> D["Groups and tags<br/>KMeans"]:::soft --> E["Charts<br/>React"]:::cool ~~~ F[" "]:::gap
  classDef warm fill:#0C0F18,stroke:#FF4A1C,color:#F4F6FF
  classDef soft fill:#0C0F18,stroke:#FFB35C,color:#F4F6FF
  classDef cool fill:#0C0F18,stroke:#2F6BFF,color:#F4F6FF
  classDef gap fill:none,stroke:none
```

Each track becomes 41 numbers: 9 from the ReccoBeats API, such as energy and tempo, and 32 from librosa. The radar chart, groups and tags use the first 9, the similarity uses all 41. The number of groups is the one with the best silhouette score. The result is saved in the database, so an album is analysed once.

| Part | Built with | Where |
|---|---|---|
| Interface | React, Recharts, i18next | `frontend/src` |
| Server | Flask | `backend/app.py`, `backend/routes` |
| Sound analysis | librosa, scikit-learn, ReccoBeats API | `backend/features_extractor.py`, `backend/cluster_tracks.py` |
| Lyrics and topics | lyrics.ovh, a language model on Groq | `backend/routes/lyrics.py`, `backend/groq_client.py` |
| Similar music, biographies, genres | Last.fm | `backend/lastfm.py` |
| Demo library | invented data | `backend/demo.py` |
| Data | SQLite or PostgreSQL, SQLAlchemy | `backend/models.py` |

## Run it

You need Python 3.12 and Node 22 or newer.

```bash
git clone https://github.com/LatkoArtem/MyMusicMind_project
cd MyMusicMind_project
cd frontend && npm ci && npm run build && cd ..
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python backend/app.py
```

Open http://127.0.0.1:5000. The bar at the top says that this is a demo. Artists, songs, covers, lyrics, topics and audio numbers are invented, and nothing leaves your computer. Grouping, tags, similarity and ratings are calculated by the same code as with real keys.

Or with Docker:

```bash
docker build -f backend/Dockerfile -t mymusicmind .
docker run -p 5000:5000 mymusicmind
```

### With your own library

1. Create an app in the [Spotify dashboard](https://developer.spotify.com/dashboard) and add `http://127.0.0.1:5000/callback` as a redirect URI.
2. Copy `backend/.env.example` to `backend/.env` and set `CLIENT_ID` and `CLIENT_SECRET`. For topics add `GROQ_API_KEY`, for artist pages and recommendations `LASTFM_API_KEY`.
3. Install ffmpeg. It is needed only for the analysis of real audio.
4. Start the server again and open the same address.

The same file explains the other variables: `REDIRECT_URI`, `GROQ_MODEL`, `DATABASE_URL`, `FLASK_ENV`, `SECRET_KEY`, `HOST`, `PORT`, `DEMO_MODE` and `YOUTUBE_COOKIES_FILE`.

## Tests

With the same virtual environment:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

The tests go through the routes with invented answers of every outside service. A request that a test did not describe fails it. GitHub Actions runs them on SQLite and on PostgreSQL, builds the interface and starts the demo from the Docker image.

What was checked and how:

- Demo mode: every page in a browser, on a desktop and a phone screen, and in the tests.
- Sound numbers: music synthesized for this check went through ffmpeg, the live ReccoBeats API and librosa.
- Lyrics: live requests to lyrics.ovh.
- Spotify, Last.fm and Groq: only with stubs. No live account was used for this version.
- Download from YouTube: not checked.

## What it does not do yet

- Nobody has signed in with a real Spotify account in this version. According to its documentation, Spotify gives new apps less data since February 2026, for example no follower counts. The code expects this, but only stubs have confirmed it.
- The first analysis is slow: every track is downloaded, with a pause after each. A playlist is limited to 50 tracks.
- A user can ask for the topics of 10 new songs a day.
- The older hosted version is offline.

This [video](https://youtu.be/nrMMoIYKEvk) shows an earlier version with a real library.

## License

MIT, see [LICENSE](LICENSE).
