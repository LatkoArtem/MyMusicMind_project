<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="MyMusicMind: a pulsar with its magnetic field, drawn with the project's own code" width="100%">
</picture>
</p>

Reads your Spotify library and shows what is behind your taste: how an album or a playlist sounds, which of its tracks belong together, what the songs are about. It is for people who want to see their own music in numbers. The interface is in English and Ukrainian, with a dark and a light theme.

**[Open the live demo](https://latkoartem.github.io/MyMusicMind_project/)**. It shows an invented library, needs no account and runs in the browser. One album in it, [Made of Numbers](https://latkoartem.github.io/MyMusicMind_project/#/albums/demodb7fa950), has real recordings: play them and compare what you hear with the numbers. All screenshots here show the demo.

<img src="assets/screens/album.webp" alt="The page of an album: its cover and name, a radar chart of nine sound measures, and next to it the words energetic and danceable. The library is at the left" width="100%">

> [!NOTE]
> This version has not been tried with a real Spotify account yet, only with the demo and with stubs in the tests.
>
> This project is not affiliated with Spotify. With real keys it downloads audio from YouTube for analysis, and the terms of YouTube do not allow that. The demo downloads nothing.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- See how your latest album sounds as soon as you open the app, then choose another album or a playlist from the library at the left. Its search also finds songs and forgives a typo. On a phone the library is a page of its own.
- Read in words how alike its tracks are, on a scale of four steps, and in which measures they differ most.
- Put a second album on the same chart, read in words how the two differ, and compare them measure by measure.
- See the tracks in groups found by KMeans. Open a track to see its own chart with the average of the album drawn over it.
- Point at a measure, or tap it, to read what it means.
- Open any song to see its chart if it has been analysed, read the lyrics and get three words about its topics in the language of the page.
- Browse liked songs, playlists, albums, artists, podcasts and episodes, search them and switch between a grid and a list.
- Open an artist to see the latest release, similar artists, and how many tracks of which genres came out each year.
- See your top artists and tracks for 4 weeks, 6 months and about a year.
- Get new music that people with the same favourites play, as Last.fm knows them. Everything says which of your songs or artists led to it. Songs from your top, saved albums, liked songs and playlists are left out.
- Rate a track or an album with five marks from 1 to 10. Four marks are added up and the fifth multiplies the sum, up to 90.

<img src="assets/screens/compare.webp" alt="Two albums on one radar chart, each in its own color. The words next to it say that Night Bus Frequencies is less acoustic, more energetic and louder than Slow Satellites" width="100%">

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

The scale of consistency is narrow: in the demo even the two least similar songs get 69%. That is why the app shows four steps with words, and the percentages with their limits open under a question. The limits were set on the demo library, not on real music.

The live demo has no server. While it is built, `backend/export_demo.py` asks the real server for every page of the invented library and saves the answers to one file. The groups, tags and scores there are what the server calculated. Ratings and settings stay in your browser.

The numbers of the invented songs are invented too, so one album of the demo has real sound. `backend/demo_sound.py` makes three tracks of one minute and measures them the way the app measures any music: ffmpeg, ReccoBeats, librosa. Their tempo is known in advance, which shows how far the service can be trusted:

| Track | Tempo in the code | Tempo from ReccoBeats |
|---|---|---|
| Four on the Floor, with drums | 124 | 122 |
| Plucked Strings, no drums | 96 | 115 |
| Slow Pads, no beat at all | none | 83 |

| Part | Built with | Where |
|---|---|---|
| Interface | React, Vite, i18next, charts in plain SVG | `frontend/src` |
| Server | Flask | `backend/app.py`, `backend/routes` |
| Sound analysis | librosa, scikit-learn, ReccoBeats API | `backend/features_extractor.py`, `backend/cluster_tracks.py` |
| Lyrics and topics | lyrics.ovh, a language model on Groq | `backend/routes/lyrics.py`, `backend/groq_client.py` |
| Similar music, biographies, genres | Last.fm | `backend/lastfm.py` |
| Demo library | invented data, covers drawn and three tracks played by code | `backend/demo.py`, `backend/covers.py`, `backend/demo_sound.py` |
| Data | SQLite or PostgreSQL, SQLAlchemy | `backend/models.py` |

## Run it

You need Python 3.12, 3.13 or 3.14 and Node 22.12 or newer.

```bash
git clone https://github.com/LatkoArtem/MyMusicMind_project
cd MyMusicMind_project
cd frontend && npm ci && npm run build && cd ..
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python backend/app.py
```

Open http://127.0.0.1:5000. The label at the top says that the library is invented. Artists, songs, covers, lyrics, topics and audio numbers are invented, except for the three recordings, and nothing leaves your computer. Grouping, tags, consistency and ratings are calculated by the same code as with real keys.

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
cd frontend && npm test
```

The Python tests go through the routes, with invented answers instead of Spotify, Last.fm, lyrics.ovh and Groq. Separate tests cut a synthesized song into parts and turn them into 41 numbers. There YouTube and ReccoBeats are stubs, the real yt-dlp only chooses the name of the file, and the parts are written as WAV instead of MP3, so the tests do not need ffmpeg. One more test counts the librosa numbers of the three demo recordings again and compares them with the saved ones. A test fails if the code makes a request the test did not describe. The other command checks the words, units, dates, search, map and scores of the interface and the answers of the live demo. GitHub Actions runs the Python tests on 3.12, 3.13 and 3.14, on SQLite and on PostgreSQL, checks the interface with oxlint, builds it and starts the Docker image twice: as a demo and with invented keys from `backend/.env`.

What was checked and how:

- Demo mode: every page in a browser, on a desktop and a phone screen, in both languages and both themes, and in the tests.
- Sound numbers: the three recordings of the demo went through ffmpeg, the live ReccoBeats API and librosa on 2 January 2027. Mono sound was tried earlier.
- Lyrics: live requests to lyrics.ovh.
- Spotify, Last.fm and Groq: only with stubs. No live account was used for this version.
- Download from YouTube: only with a stub. yt-dlp and ffmpeg themselves were tried on Windows with a sound file from the same computer.

## What it does not do yet

- Nobody has signed in with a real Spotify account in this version. According to its documentation, Spotify gives personal apps less data since February 2026: no email, no follower counts and no popularity. The tracks of playlists that Spotify itself makes are not available either. The code follows the documentation, but only stubs have confirmed it.
- The first analysis is slow: every track is downloaded, with a pause after each. If it is interrupted, the next visit goes on from the same track. Only the first 50 tracks of a playlist are analysed.
- A track whose audio could not be downloaded or read is left out, and the page says how many tracks it shows. The app tries it again at every visit, which makes that page slow to open.
- If Spotify does not give a part of the library, or asks to wait longer than half a minute, the page of new music shows an error with a button to try again. Otherwise it would offer songs you already have.
- A user can ask for the topics of 10 new songs a day.
- The older hosted version is offline.

This [video](https://youtu.be/nrMMoIYKEvk) shows an earlier version.

## License

MIT, see [LICENSE](LICENSE). The Manrope font comes from npm under the SIL Open Font License 1.1.
