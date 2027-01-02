"""Every outside service is replaced: a request that a test did not describe fails that test."""
import os
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

FOLDER = tempfile.TemporaryDirectory()  # a real file, as in the app: in-memory SQLite has one connection for all threads
os.environ.update(
    CLIENT_ID="client", CLIENT_SECRET="secret", REDIRECT_URI="http://127.0.0.1:5000/callback",
    LASTFM_API_KEY="lastfm", GROQ_API_KEY="groq", SECRET_KEY="test", FLASK_ENV="", DEMO_MODE="",
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", f"sqlite:///{FOLDER.name}/test.db"),
)

import numpy as np
import pytest
import requests


class Audio:
    """Track name -> feature vector. A name that is not here fails to download.

    Stands in for the download and for the whole way from a file to numbers in the tests of routes.
    test_sound.py runs the real functions.
    """
    vectors, asked, folders = {}, [], []

    def download(self, name, artist, folder):
        self.asked.append(name)
        self.folders.append(Path(folder))
        if name not in self.vectors:
            return None
        path = Path(folder) / "audio.mp3"
        path.write_text(name)
        return str(path)

    def extract(self, path, delay_sec=1.0):
        return np.array(self.vectors[Path(path).read_text()], dtype=float)


AUDIO = Audio()
time.sleep = lambda seconds: None

from app import app as flask_app
from models import User, db
from routes import analysis

analysis.download_audio = AUDIO.download
analysis.extract_features_from_full_track = AUDIO.extract

SPOTIFY = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
LASTFM = "https://ws.audioscrobbler.com/2.0/"


class Reply:
    def __init__(self, body, status, headers):
        self.body, self.status_code, self.text, self.headers = body, status, str(body), headers

    def json(self):
        return self.body


class Net:
    def __init__(self):
        self.answers, self.calls = {}, []

    def on(self, url, body, status=200, headers={}):
        """body is a value or a function of the query parameters."""
        self.answers[url] = [(body, status, headers)]

    def on_each(self, url, *answers):
        """A different (body, status) or (body, status, headers) for every next call; the last one stays."""
        self.answers[url] = list(answers)

    def request(self, url, params=None, **kwargs):
        parts = urlsplit(url)
        address = f"https://{parts.netloc}{parts.path}"
        query = {k: v[0] for k, v in parse_qs(parts.query).items()} | (params or {})
        if "files" in kwargs:  # the file is closed after the request
            kwargs["files"] = {name: file.read() for name, file in kwargs["files"].items()}
        self.calls.append((address, query, kwargs))
        assert address in self.answers, f"unexpected request to {address}"
        queue = self.answers[address]
        body, status, *headers = queue.pop(0) if len(queue) > 1 else queue[0]
        return Reply(body(query) if callable(body) else body, status, *headers or [{}])


@pytest.fixture
def net(monkeypatch):
    fake = Net()
    monkeypatch.setattr(requests, "get", fake.request)
    monkeypatch.setattr(requests, "post", fake.request)
    return fake


@pytest.fixture
def audio():
    AUDIO.vectors, AUDIO.asked, AUDIO.folders = {}, [], []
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
        db.engine.dispose()  # Windows does not delete a file that is open


@pytest.fixture
def client(app):
    return app.test_client()


def sign_in(client, net, **profile):
    """The whole Spotify sign-in, from the button to the answer of /callback."""
    net.on(TOKEN_URL, {"access_token": "token-1", "refresh_token": "refresh-1"})
    net.on(f"{SPOTIFY}/me", {"account_id": "acc-ann", "id": "ann", "display_name": "Ann", "language": "xx"} | profile)
    query = parse_qs(urlsplit(client.get("/login").location).query)
    return client.get("/callback", query_string={"code": "abc", "state": query.get("state", [""])[0]})


@pytest.fixture
def ann(client, net):
    sign_in(client, net)
    return client


@pytest.fixture
def user(app, ann):
    return User.query.filter_by(spotify_id="acc-ann").one()
