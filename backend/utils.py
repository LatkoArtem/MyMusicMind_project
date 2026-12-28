import hashlib
from datetime import datetime, timedelta, timezone

from models import UserLyricsTopic

DAILY_LIMIT = 10  # new lyrics per user in 24 hours


def hash_lyrics(lyrics: str) -> str:
    return hashlib.md5(lyrics.strip().lower().encode()).hexdigest()


def topics_of_the_last_day(user_id: int):
    day_ago = datetime.now(timezone.utc) - timedelta(days=1)
    return UserLyricsTopic.query.filter(UserLyricsTopic.user_id == user_id, UserLyricsTopic.created_at >= day_ago)
