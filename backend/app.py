"""Starts the server: settings, database, sessions, routes and the built interface."""
import logging
import os
import secrets
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session
from flask_session import Session
from sqlalchemy import inspect, text

load_dotenv()

import demo
import spotify
from models import db
from routes import account, analysis, artists, library, lyrics, ratings, trends

logging.basicConfig(level=logging.INFO)

PRODUCTION = os.getenv("FLASK_ENV") == "production"
SECRET_KEY = os.getenv("SECRET_KEY")
if PRODUCTION and not SECRET_KEY:
    raise RuntimeError("Set SECRET_KEY: production must not start with a key that changes on every restart.")

HERE = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=HERE.parent / "frontend" / "build", instance_path=str(HERE / "instance"))
app.config.update(
    SECRET_KEY=SECRET_KEY or secrets.token_hex(32),
    # Hosting services still hand out postgres://, SQLAlchemy only knows postgresql://
    SQLALCHEMY_DATABASE_URI=(os.getenv("DATABASE_URL") or f"sqlite:///{'demo' if demo.ENABLED else 'mymusicmind'}.db").replace("postgres://", "postgresql://", 1),
    SESSION_TYPE="sqlalchemy",
    SESSION_SQLALCHEMY=db,
    SESSION_PERMANENT=False,
    SESSION_USE_SIGNER=True,
    SESSION_COOKIE_NAME="mymusicmind_session",
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=PRODUCTION,
)

db.init_app(app)
Session(app)
for module in (account, library, lyrics, analysis, artists, ratings, trends):
    app.register_blueprint(module.bp)


def prepare_database():
    db.create_all()
    # Earlier versions found users by email. One new column does not need a migration tool yet
    if "spotify_id" not in {column["name"] for column in inspect(db.engine).get_columns("user")}:
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN spotify_id VARCHAR(64)'))
        db.session.execute(text('CREATE UNIQUE INDEX user_spotify_id ON "user" (spotify_id)'))
        db.session.commit()


with app.app_context():
    prepare_database()
    if demo.ENABLED:
        app.logger.warning("No Spotify keys: demo mode with an invented library. See backend/.env.example")
        demo.add_listener()


@app.errorhandler(requests.RequestException)
def service_is_silent(error):
    app.logger.error("Outside service failed: %s", type(error).__name__)
    return jsonify({"error": "An outside service did not answer. Try again later."}), 502


@app.errorhandler(spotify.Refused)
def spotify_refused(error):
    return jsonify({"error": f"Spotify answered {error}"}), error.args[0]


@app.before_request
def open_the_demo():
    if demo.ENABLED and "user_id" not in session:
        session["user_id"], session["access_token"] = demo.add_listener(), "demo"


@app.before_request
def page_or_data():
    """/albums/<id> is both a page and its data. A browser that opens the address gets the page."""
    if request.endpoint in library.PAGES and "text/html" in request.headers.get("Accept", ""):
        return serve_frontend("")


@app.after_request
def two_answers_at_one_address(response):
    if request.endpoint in library.PAGES:
        response.vary.add("Accept")  # or the Back button takes the data from the cache of the browser
    return response


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/"):
        return jsonify({"error": "API endpoint not found"}), 404
    if path and (Path(app.static_folder) / path).is_file():
        return app.send_static_file(path)
    if not (Path(app.static_folder) / "index.html").is_file():
        return "The interface is not built yet. Run npm ci and npm run build in the frontend folder.", 503
    return app.send_static_file("index.html")


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
