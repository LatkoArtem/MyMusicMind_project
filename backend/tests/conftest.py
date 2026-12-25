"""Every outside service is replaced: a request that a test did not describe fails that test."""
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

os.environ.update(
    CLIENT_ID="client", CLIENT_SECRET="secret", REDIRECT_URI="http://127.0.0.1:5000/callback",
    LASTFM_API_KEY="lastfm", GROQ_API_KEY="groq", SECRET_KEY="test", FLASK_ENV="", DEMO_MODE="",
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", "sqlite://"),
)

import numpy as np
import pytest
import requests

import features_extractor
import yt_download_audio


class Audio:
    """Track name -> feature vector. A name that is not here fails to download."""
    vectors = {}

    def download(self, name, artist, out_dir="audio_temp"):
        if name not in self.vectors:
            return None
        path = Path(out_dir) / f"{name}.mp3"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"sound")
        return str(path)

    def extract(self, path, delay_sec=1.0):
        return np.array(self.vectors[Path(path).stem], dtype=float)


AUDIO = Audio()
yt_download_audio.download_audio = AUDIO.download
features_extractor.extract_features_from_full_track = AUDIO.extract
time.sleep = lambda seconds: None

from app import app as flask_app
from models import User, db

SPOTIFY = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
LASTFM = "https://ws.audioscrobbler.com/2.0/"


class Reply:
    def __init__(self, body, status):
        self.body, self.status_code, self.text, self.headers = body, status, str(body), {}

    def json(self):
        return self.body


class Net:
    def __init__(self):
        self.answers, self.calls = {}, []

    def on(self, url, body, status=200):
        """body is a value or a function of the query parameters."""
        self.answers[url] = [(body, status)]

    def on_each(self, url, *answers):
        """A different (body, status) for every next call; the last one stays."""
        self.answers[url] = list(answers)

    def request(self, url, params=None, **kwargs):
        parts = urlsplit(url)
        address = f"https://{parts.netloc}{parts.path}"
        query = {k: v[0] for k, v in parse_qs(parts.query).items()} | (params or {})
        self.calls.append((address, query, kwargs))
        assert address in self.answers, f"unexpected request to {address}"
        queue = self.answers[address]
        body, status = queue.pop(0) if len(queue) > 1 else queue[0]
        return Reply(body(query) if callable(body) else body, status)


@pytest.fixture
def net(monkeypatch):
    fake = Net()
    monkeypatch.setattr(requests, "get", fake.request)
    monkeypatch.setattr(requests, "post", fake.request)
    return fake


@pytest.fixture
def audio():
    AUDIO.vectors = {}
    return AUDIO


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "index.html").write_text("the interface")
    flask_app.static_folder = str(tmp_path)
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def sign_in(client, net, email="ann@example.com"):
    """The whole Spotify sign-in, from the button to the answer of /callback."""
    net.on(TOKEN_URL, {"access_token": "token-1", "refresh_token": "refresh-1"})
    net.on(f"{SPOTIFY}/me", {"email": email, "display_name": "Ann", "product": "free", "language": "xx"})
    query = parse_qs(urlsplit(client.get("/login").location).query)
    return client.get("/callback", query_string={"code": "abc", "state": query.get("state", [""])[0]})


@pytest.fixture
def ann(client, net):
    sign_in(client, net)
    return client


@pytest.fixture
def user(app, ann):
    return User.query.filter_by(email="ann@example.com").one()
