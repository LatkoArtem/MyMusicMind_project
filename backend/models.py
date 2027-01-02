from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects.postgresql import ARRAY
from datetime import datetime, timezone

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    spotify_id = db.Column(db.String(64), unique=True)
    language = db.Column(db.String(4))  # empty until the person chooses: the interface follows the browser
    view_mode = db.Column(db.String, default="grid") 

class UserLyricsTopic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    lyrics_hash = db.Column(db.String(64))
    topic1 = db.Column(db.String(64))
    topic2 = db.Column(db.String(64))
    topic3 = db.Column(db.String(64))
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class TrackSound(db.Model):
    """The numbers of one track, saved as soon as they are known."""
    track_id = db.Column(db.String(128), primary_key=True)
    features = db.Column(db.Text, nullable=False)  # JSON

class AnalyzedAlbum(db.Model):
    album_id = db.Column(db.String(128), primary_key=True)
    features = db.Column(db.Text)  # збережені фічі про трек у вигляді JSON для альбомів
    consistency_score = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class AlbumTrackFeature(db.Model):
    __table_args__ = (
        db.PrimaryKeyConstraint('album_id', 'track_id'),
    )
    album_id = db.Column(db.String(128), nullable=False)
    track_id = db.Column(db.String(128), nullable=False)
    track_name = db.Column(db.String(256), nullable=True)
    features = db.Column(db.Text)  # JSON у текстовому вигляді
    cluster = db.Column(db.Integer, nullable=True)
    tags = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class AnalyzedPlaylist(db.Model):
    playlist_id = db.Column(db.String(128), primary_key=True)
    features = db.Column(db.Text)  # збережені фічі про трек у вигляді JSON для плейлистів
    consistency_score = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class PlaylistTrackFeature(db.Model):
    __table_args__ = (
        db.PrimaryKeyConstraint('playlist_id', 'track_id'),
    )
    playlist_id = db.Column(db.String(128), nullable=False)
    track_id = db.Column(db.String(128), nullable=False)
    track_name = db.Column(db.String(256), nullable=True)
    features = db.Column(db.Text)  # JSON у текстовому вигляді
    cluster = db.Column(db.Integer, nullable=True)
    tags = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Rating(db.Model):
    __tablename__ = "ratings"
    __table_args__ = (db.UniqueConstraint("user_id", "spotify_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    spotify_id = db.Column(db.String(64), nullable=False)
    name = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(16), nullable=False)
    artist = db.Column(db.Text, nullable=False)
    total_score = db.Column(db.SmallInteger, nullable=False)
    # PostgreSQL keeps an array, SQLite (local runs and tests) keeps JSON
    scores = db.Column(ARRAY(db.SmallInteger).with_variant(db.JSON(), "sqlite"), nullable=False, default=[])
    cover_url = db.Column(db.String, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
