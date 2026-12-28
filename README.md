<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="MyMusicMind: a pulsar with its magnetic field, drawn with the project's own code" width="100%">
</picture>
</p>

Reads your Spotify library and shows what is behind your taste: how an album or a playlist sounds, which of its tracks belong together, what the songs are about. It is for people who want to see their own music in numbers. The interface is in English and Ukrainian.

Without Spotify keys it starts in demo mode with an invented library. All screenshots here show the demo.

<img src="assets/screens/groups.webp" alt="Playlist page Late Shift: fourteen tracks as dots in four coloured groups, the tags of the track Bassline for Breakfast and its own radar chart" width="100%">

> [!NOTE]
> This version has not been tried with a real Spotify account yet, only with the demo and with stubs in the tests.
>
> This project is not affiliated with Spotify. With real keys it downloads audio from YouTube for analysis, and the terms of YouTube do not allow that. The demo downloads nothing.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- Browse liked songs, playlists, albums, artists, podcasts and episodes, search them and switch between a grid and a list.
- Open an album or a playlist to see its sound on a radar chart and its consistency: how similar its tracks are, in percent.
- See the tracks in groups found by KMeans. Point at a dot to read the tags of the track, click it to see its own chart.
- Read the lyrics of a song and get three words about its topics.
- Open an artist to see the latest release, similar artists, and how many tracks of which genres came out each year.
- See your top artists and tracks for 4 weeks, 6 months and about a year, and ask for recommendations.
- Rate a track or an album with five marks from 1 to 10. Four marks are added up and the fifth multiplies the sum, up to 90.

<img src="assets/screens/album.webp" alt="Album page Paper Weather: a radar chart of nine sound features, consistency 89.80%, and ten tracks as dots in two groups" width="100%">

## How it is built

```mermaid
flowchart LR
  A["Library<br/>Spotify"]:::warm --> B["Audio<br/>yt-dlp"]:::soft --> C["Sound in numbers<br/>ReccoBeats, librosa"]:::soft --> D["Groups and tags<br/>KMeans"]:::soft --> E["Charts<br/>React"]:::cool ~~~ F[" "]:::gap ~~~ G[" "]:::gap
  classDef warm fill:#0C0F18,stroke:#FF4A1C,color:#F4F6FF
  classDef soft fill:#0C0F18,stroke:#FFB35C,color:#F4F6FF
  classDef cool fill:#0C0F18,stroke:#2F6BFF,color:#F4F6FF
  classDef gap fill:none,stroke:none
```

The server takes the tracks from Spotify, downloads their audio, turns it into numbers and groups the tracks. The browser draws the charts.

Each track becomes 41 numbers: 9 from the ReccoBeats API, such as energy and tempo, and 32 from librosa. The radar chart, groups and tags use the first 9, the consistency uses all 41. The number of groups is chosen by the silhouette score, which shows how well the groups are separated. Only a few numbers near the square root of the number of tracks are compared, so 50 tracks get from 5 to 9 groups, even if they have only two kinds of sound. The numbers of each track are saved in the database at once, so its audio is downloaded once, even when two pages need it at the same time. When a playlist changes, only its new tracks are downloaded, then the whole playlist is grouped again.

The scale of consistency is narrow: in the demo even the two least similar songs get 75%. Compare scores with each other, not with 100%.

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

Open http://127.0.0.1:5000. The bar at the top says that this is a demo. Artists, songs, covers, lyrics, topics and audio numbers are invented, and nothing leaves your computer. Grouping, tags, consistency and ratings are calculated by the same code as with real keys.

Or with Docker:

```bash
docker build -f backend/Dockerfile -t mymusicmind .
docker run -p 5000:5000 mymusicmind
```

### With your own library

These steps follow the documentation of Spotify. Nobody has gone through them with a real account yet.

1. Create an app in the [Spotify dashboard](https://developer.spotify.com/dashboard) and add `http://127.0.0.1:5000/callback` as a redirect URI. The owner of the app needs Spotify Premium. Up to 5 other people can sign in after the owner adds them in User Management.
2. Copy `backend/.env.example` to `backend/.env` and set `CLIENT_ID` and `CLIENT_SECRET`. For topics add `GROQ_API_KEY`, for artist pages and recommendations `LASTFM_API_KEY`.
3. Install ffmpeg. It is needed only for the analysis of real audio. `pip install` has already brought the other tools: yt-dlp and Deno, which runs the JavaScript of YouTube for it.
4. Start the server again and open the same address.

With Docker, skip step 3, stop the demo container and give the file to a new one. The keys are not copied into the image, and the volume keeps your ratings and analysis when you replace the container:

```bash
docker run --env-file backend/.env -e PORT=5000 -p 5000:5000 \
  -v mymusicmind:/app/backend/instance mymusicmind
```

Inside the container the port is always 5000. For another port change the first `5000` in `-p`, and the port of the redirect URI in the dashboard and in `backend/.env`.

`backend/.env.example` explains the other variables: `REDIRECT_URI`, `GROQ_MODEL`, `DATABASE_URL`, `FLASK_ENV`, `SECRET_KEY`, `HOST`, `PORT`, `DEMO_MODE` and `YOUTUBE_COOKIES_FILE`.

## Tests

With the same virtual environment:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

The tests go through the routes, with invented answers instead of Spotify, Last.fm, lyrics.ovh and Groq. Separate tests cut a synthesized song into parts and turn them into 41 numbers. There YouTube and ReccoBeats are stubs, the real yt-dlp only chooses the name of the file, and the parts are written as WAV instead of MP3, so the tests do not need ffmpeg. A test fails if the code makes a request the test did not describe. GitHub Actions runs them on SQLite and on PostgreSQL, builds the interface and starts the Docker image twice: as a demo and with invented keys from `backend/.env`.

What was checked and how:

- Demo mode: every page in a browser, on a desktop and a phone screen, and in the tests.
- Sound numbers: music synthesized for this check, mono and stereo, went through ffmpeg, the live ReccoBeats API and librosa.
- Lyrics: live requests to lyrics.ovh.
- Spotify, Last.fm and Groq: only with stubs. No live account was used for this version.
- Download from YouTube: only with a stub. yt-dlp and ffmpeg themselves were tried on Windows with a sound file from the same computer.

## What it does not do yet

- Nobody has signed in with a real Spotify account in this version. According to its documentation, Spotify gives personal apps less data since February 2026: no email, no follower counts and no popularity. The tracks of playlists that Spotify itself makes are not available either. The code follows the documentation, but only stubs have confirmed it.
- The first analysis is slow: every track is downloaded, with a pause after each. If it is interrupted, the next visit goes on from the same track. Only the first 50 tracks of a playlist are analysed.
- A track whose audio could not be downloaded or read is left out, and the page says how many tracks it shows. The app tries it again at every visit, which makes that page slow to open.
- The names of the sound features and the tags are in English in both languages.
- A user can ask for the topics of 10 new songs a day.
- The older hosted version is offline.

This [video](https://youtu.be/nrMMoIYKEvk) shows an earlier version.

## License

MIT, see [LICENSE](LICENSE).
