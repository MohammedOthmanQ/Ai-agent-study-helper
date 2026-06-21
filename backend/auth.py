"""
auth.py — Authentication routes
POST /auth/register       — email + password signup
POST /auth/login          — email + password login
POST /auth/logout         — clear session
GET  /auth/google         — redirect to Google OAuth
GET  /auth/google/callback — handle Google OAuth callback
GET  /auth/me             — get current user (AJAX)
"""

import json
import os
import secrets
import urllib.parse
import urllib.request
from flask import (Blueprint, request, session, jsonify, redirect,
                   url_for, current_app)
from models import (create_user, get_user_by_email, get_user_by_id,
                    get_user_by_oauth, verify_password, update_user_streak)
from config import Config

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# ── Helpers ───────────────────────────────────────────────────────────────────

def login_user(user_row):
    """Store user info in Flask session."""
    session.permanent = True
    session["user_id"]    = user_row["id"]
    session["user_email"] = user_row["email"]
    session["user_name"]  = f"{user_row['first_name']} {user_row['last_name']}".strip()
    session["user_initial"] = (user_row["first_name"] or "?")[0].upper()
    update_user_streak(user_row["id"])


def current_user_id():
    return session.get("user_id")


def require_login(f):
    """Decorator: return 401 if not logged in."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Not authenticated", "redirect": "/"}), 401
        return f(*args, **kwargs)
    return decorated


# ── Register ──────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    first = (data.get("first_name") or "").strip()
    last  = (data.get("last_name")  or "").strip()
    email = (data.get("email")      or "").strip().lower()
    pw    = (data.get("password")   or "")

    # Validation
    if not first or not last:
        return jsonify({"error": "Please enter your full name."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(pw) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    # Check duplicate
    if get_user_by_email(email):
        return jsonify({"error": "An account with this email already exists."}), 409

    user_id = create_user(email, first, last, password=pw)
    user = get_user_by_id(user_id)
    login_user(user)

    return jsonify({
        "success": True,
        "user": {
            "id":      user["id"],
            "name":    session["user_name"],
            "initial": session["user_initial"],
            "email":   email,
            "streak":  user["study_streak"],
        }
    }), 201


# ── Login ─────────────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["POST"])
def login():
    data  = request.get_json(silent=True) or {}
    email = (data.get("email")    or "").strip().lower()
    pw    = (data.get("password") or "")

    if not email or not pw:
        return jsonify({"error": "Please enter your email and password."}), 400

    user = get_user_by_email(email)
    if not user or not user["password_hash"]:
        return jsonify({"error": "Invalid email or password."}), 401
    if not verify_password(pw, user["password_hash"]):
        return jsonify({"error": "Invalid email or password."}), 401

    login_user(user)
    return jsonify({
        "success": True,
        "user": {
            "id":      user["id"],
            "name":    session["user_name"],
            "initial": session["user_initial"],
            "email":   email,
            "streak":  user["study_streak"],
        }
    })


# ── Logout ────────────────────────────────────────────────────────────────────

@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})


# ── Current user ──────────────────────────────────────────────────────────────

@auth_bp.route("/me")
def me():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"authenticated": False}), 200
    user = get_user_by_id(uid)
    if not user:
        session.clear()
        return jsonify({"authenticated": False}), 200
    return jsonify({
        "authenticated": True,
        "user": {
            "id":      user["id"],
            "name":    f"{user['first_name']} {user['last_name']}".strip(),
            "initial": (user["first_name"] or "?")[0].upper(),
            "email":   user["email"],
            "streak":  user["study_streak"],
            "avatar":  user["avatar_url"],
        }
    })


# ── Google OAuth — Step 1: redirect ──────────────────────────────────────────

@auth_bp.route("/google")
def google_login():
    if not Config.GOOGLE_CLIENT_ID or Config.GOOGLE_CLIENT_ID.startswith("your-"):
        return jsonify({"error": "Google OAuth is not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to your .env file."}), 501

    # Generate state token to prevent CSRF
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state

    params = urllib.parse.urlencode({
        "client_id":     Config.GOOGLE_CLIENT_ID,
        "redirect_uri":  Config.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope":         "openid email profile",
        "state":         state,
        "access_type":   "offline",
        "prompt":        "select_account",
    })
    return redirect(f"{Config.GOOGLE_AUTH_URL}?{params}")


# ── Google OAuth — Step 2: callback ──────────────────────────────────────────

@auth_bp.route("/google/callback")
def google_callback():
    # Verify state
    if request.args.get("state") != session.pop("oauth_state", None):
        return redirect("/?error=oauth_state_mismatch")

    code = request.args.get("code")
    if not code:
        return redirect("/?error=oauth_no_code")

    # Exchange code for token
    try:
        token_data = urllib.parse.urlencode({
            "code":          code,
            "client_id":     Config.GOOGLE_CLIENT_ID,
            "client_secret": Config.GOOGLE_CLIENT_SECRET,
            "redirect_uri":  Config.GOOGLE_REDIRECT_URI,
            "grant_type":    "authorization_code",
        }).encode()
        req = urllib.request.Request(
            Config.GOOGLE_TOKEN_URL,
            data=token_data,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            token_resp = json.loads(r.read())
        access_token = token_resp.get("access_token")
    except Exception as e:
        print(f"[OAuth] Token exchange error: {e}")
        return redirect("/?error=oauth_token_exchange")

    # Get user info from Google
    try:
        req2 = urllib.request.Request(
            f"{Config.GOOGLE_USERINFO_URL}?access_token={access_token}"
        )
        with urllib.request.urlopen(req2, timeout=10) as r:
            info = json.loads(r.read())
    except Exception as e:
        print(f"[OAuth] Userinfo error: {e}")
        return redirect("/?error=oauth_userinfo")

    google_id  = info.get("id")
    email      = info.get("email", "").lower()
    first_name = info.get("given_name", "")
    last_name  = info.get("family_name", "")
    avatar_url = info.get("picture", "")

    # Find existing user or create new one
    user = get_user_by_oauth("google", google_id)
    if not user:
        user = get_user_by_email(email)
        if user:
            # Link OAuth to existing email account
            from models import get_db
            with get_db() as db:
                db.execute(
                    "UPDATE users SET oauth_provider='google', oauth_id=?, avatar_url=? WHERE id=?",
                    (google_id, avatar_url, user["id"])
                )
            from models import get_user_by_id
            user = get_user_by_id(user["id"])
        else:
            uid  = create_user(email, first_name, last_name,
                               oauth_provider="google", oauth_id=google_id,
                               avatar_url=avatar_url)
            from models import get_user_by_id
            user = get_user_by_id(uid)

    login_user(user)
    return redirect("/?login=success")
