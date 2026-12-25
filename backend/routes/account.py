"""Sign-in through Spotify, the profile and its settings."""
import requests
from flask import Blueprint, current_app, jsonify, redirect, request, session

from models import User, db
from spotify import (
    CLIENT_ID, CLIENT_SECRET, REDIRECT_URI, SCOPE, SPOTIFY_API_URL, SPOTIFY_AUTH_URL, SPOTIFY_TOKEN_URL,
    refresh_spotify_access_token,
)

bp = Blueprint("account", __name__)


@bp.route("/profile/update", methods=["POST"])
def update_profile():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.json

    if "viewMode" in data and data["viewMode"] in ["grid", "list"]:
        user.view_mode = data["viewMode"]
    if "language" in data and data["language"] in ["en", "uk"]:
        user.language = data["language"]

    db.session.commit()

    return jsonify({
        "message": "Profile updated successfully",
        "viewMode": user.view_mode,
        "language": user.language
    })


@bp.route("/profile/set-language", methods=["POST"])
def set_language():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.json
    language = data.get("language")
    if language not in ["en", "uk"]:
        return jsonify({"error": "Invalid language"}), 400

    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"error": "User not found"}), 404

    user.language = language
    db.session.commit()

    return jsonify({"success": True, "language": language})


@bp.route("/login")
def login():
    session.pop("access_token", None)
    session["expecting_callback"] = True
    auth_url = (
        f"{SPOTIFY_AUTH_URL}?response_type=code&client_id={CLIENT_ID}"
        f"&scope={SCOPE}&redirect_uri={REDIRECT_URI}&show_dialog=true"
    )
    return redirect(auth_url)


@bp.route("/callback")
def callback():
    if not session.get("expecting_callback"):
        return redirect("https://mymusicmind-9gke.onrender.com?error=unexpected_callback")

    session.pop("expecting_callback", None)

    error = request.args.get("error")
    if error:
        return redirect("https://mymusicmind-9gke.onrender.com?error=access_denied")

    code = request.args.get("code")
    if not code:
        return redirect("https://mymusicmind-9gke.onrender.com?error=no_code")

    response = requests.post(
        SPOTIFY_TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    if response.status_code != 200:
        return redirect("https://mymusicmind-9gke.onrender.com?error=token_failed")

    tokens = response.json()
    session["access_token"] = tokens["access_token"]
    session["refresh_token"] = tokens.get("refresh_token")

    profile_response = requests.get(
        SPOTIFY_API_URL,
        headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )

    if profile_response.status_code == 200:
        profile_data = profile_response.json()
        email = profile_data.get("email")

        if email:
            user = User.query.filter_by(email=email).first()
            if not user:
                user = User(email=email, language="en")
                db.session.add(user)
                db.session.commit()
            session["user_id"] = user.id

    return redirect("https://mymusicmind-9gke.onrender.com")


@bp.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    access_token = session.get("access_token")
    spotify_data = {}

    if access_token:
        response = requests.get(
            SPOTIFY_API_URL,
            headers={"Authorization": f"Bearer {access_token}"}
        )

        if response.status_code == 401:  # токен протух
            access_token = refresh_spotify_access_token()
            if not access_token:
                return jsonify({"error": "Need login"}), 401
            response = requests.get(
                SPOTIFY_API_URL,
                headers={"Authorization": f"Bearer {access_token}"}
            )

        if response.status_code == 200:
            spotify_data = response.json()

    profile_data = {
        "email": user.email,
        "language": user.language,
        "id": user.id,
        "spotifyAccessToken": access_token,
        **{k: v for k, v in spotify_data.items() if k not in ["email", "language"]}
    }

    return jsonify(profile_data)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    response = jsonify({"message": "Logged out"})
    response.delete_cookie(
        current_app.config['SESSION_COOKIE_NAME'],
        path="/",
        secure=True,
        httponly=True,
        samesite="Lax"
    )
    return response, 200


@bp.route("/viewmode", methods=["POST"])
def update_viewmode():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.json
    viewmode = data.get("viewMode")
    if viewmode not in ["grid", "list"]:
        return jsonify({"error": "Invalid view mode"}), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    user.view_mode = viewmode
    db.session.commit()

    return jsonify({"message": "View mode updated", "viewMode": viewmode})
