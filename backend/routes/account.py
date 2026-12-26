"""Sign-in through Spotify, the profile and its settings."""
import secrets
from urllib.parse import urlencode

from flask import Blueprint, current_app, jsonify, redirect, request, session

import demo
import spotify
from models import User, db

bp = Blueprint("account", __name__)


def current_user():
    return db.session.get(User, session["user_id"]) if "user_id" in session else None


@bp.route("/login")
def login():
    session.pop("access_token", None)
    session["oauth_state"] = secrets.token_urlsafe(16)
    return redirect(f"{spotify.AUTH_URL}?" + urlencode({
        "response_type": "code", "client_id": spotify.CLIENT_ID, "scope": spotify.SCOPE,
        "redirect_uri": spotify.REDIRECT_URI, "state": session["oauth_state"], "show_dialog": "true",
    }))


@bp.route("/callback")
def callback():
    state = session.pop("oauth_state", None)
    if not state or request.args.get("state") != state:
        return redirect("/?error=unexpected_callback")
    if request.args.get("error"):
        return redirect("/?error=access_denied")
    if not request.args.get("code"):
        return redirect("/?error=no_code")

    reply = spotify.request_token(
        grant_type="authorization_code", code=request.args["code"], redirect_uri=spotify.REDIRECT_URI)
    if reply.status_code != 200:
        return redirect("/?error=token_failed")
    tokens = reply.json()
    session["access_token"] = tokens["access_token"]
    session["refresh_token"] = tokens.get("refresh_token")

    me = spotify.call("me")
    me = me.json() if me.status_code == 200 else {}
    spotify_id = me.get("account_id") or me.get("id")  # Spotify asks to link accounts by account_id and sends no email
    if not spotify_id:
        session.clear()
        return redirect("/?error=no_profile")
    user = User.query.filter_by(spotify_id=spotify_id).first()
    if not user:
        user = User(spotify_id=spotify_id)
        db.session.add(user)
        db.session.commit()
    session["user_id"] = user.id
    return redirect("/")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    answer = jsonify({"message": "Logged out"})
    answer.delete_cookie(current_app.config["SESSION_COOKIE_NAME"])
    return answer


@bp.route("/profile")
def profile():
    user = current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    from_spotify = {}
    if session.get("access_token"):
        reply = spotify.call("me")
        if reply.status_code == 401:
            if not spotify.refresh_token():
                return jsonify({"error": "Need login"}), 401
            reply = spotify.call("me")
        if reply.status_code == 200:
            from_spotify = reply.json()

    return jsonify(from_spotify | {
        "id": user.spotify_id, "language": user.language, "viewMode": user.view_mode, "demo": demo.ENABLED})


@bp.route("/profile/settings", methods=["POST"])
def settings():
    user = current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json()
    language, view_mode = data.get("language", user.language), data.get("viewMode", user.view_mode)
    if language not in ("en", "uk") or view_mode not in ("grid", "list"):
        return jsonify({"error": "Unknown language or view mode"}), 400
    user.language, user.view_mode = language, view_mode
    db.session.commit()
    return jsonify({"language": language, "viewMode": view_mode})
