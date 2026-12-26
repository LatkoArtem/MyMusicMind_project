"""The audio of a song from YouTube, found and downloaded by yt-dlp."""
import logging
import os

import yt_dlp


def download_audio(track_name, artist_name, folder):
    """The path of the song as MP3 in this folder, or None.

    The file is always called audio.mp3. In the names of songs and artists yt-dlp changes some characters, on Windows
    also the last dot of "R.E.M.", and a file named after them could not be found again.
    """
    search_query = f"{track_name} {artist_name} audio"
    ydl_opts = {
        'format': 'bestaudio/best',
        'quiet': True,
        'noplaylist': True,
        'paths': {'home': folder},
        'outtmpl': 'audio.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '128',
        }],
        'retries': 10,
        'sleep_interval': 1,
        'noprogress': True,
        'concurrent_fragment_downloads': 1,
    }
    if os.getenv("YOUTUBE_COOKIES_FILE"):
        ydl_opts['cookiefile'] = os.environ["YOUTUBE_COOKIES_FILE"]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f"ytsearch1:{search_query}"])
    except Exception as e:
        logging.error(f"Download failed for {search_query}: {e}")
        return None

    path = os.path.join(folder, "audio.mp3")
    if os.path.exists(path):
        return path
    logging.error(f"Nothing was downloaded for {search_query}")
    return None
