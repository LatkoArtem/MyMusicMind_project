import logging
import os

from dotenv import load_dotenv

import external

load_dotenv()

MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
LANGUAGES = {"en": "English", "uk": "Ukrainian"}
PROMPT = ("Based on the following song lyrics, return exactly 3 short thematic words in {language}, each one word, separated by commas only, "
          "no numbering, no extra text, no markdown formatting:\n\n")


def get_song_themes_from_groq(lyrics, language="en"):
    """Up to three topics, or [] when the model does not give a usable answer."""
    reply = external.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.getenv('GROQ_API_KEY')}"},
        # The limit leaves room for the reasoning that gpt-oss models write before the answer
        json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT.format(language=LANGUAGES[language]) + lyrics}], "temperature": 0, "max_completion_tokens": 1024},
    )
    if reply.status_code != 200:
        logging.error("Groq answered %s: %s", reply.status_code, reply.text[:300])
        return []
    text = reply.json()["choices"][0]["message"].get("content") or ""
    topics = [topic.strip()[:64] for topic in text.split(",")]
    return [topic for topic in topics if topic][:3]
