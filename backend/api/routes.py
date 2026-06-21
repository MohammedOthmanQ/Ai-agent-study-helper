"""
api/routes.py — All StudyMind API endpoints

POST /api/chat            — send a message, get AI response
POST /api/upload          — upload a study file
GET  /api/sessions        — list user's chat sessions
POST /api/sessions        — create a new session
DELETE /api/sessions/<id> — delete a session
GET  /api/sessions/<id>/messages — get session messages
POST /api/quiz/score      — save a quiz score
GET  /api/stats           — get user stats
GET  /api/materials       — list uploaded files
"""

import json
import os
import uuid
from flask import Blueprint, request, session, jsonify, current_app
from auth import require_login, current_user_id
from models import (
    add_message, get_messages,
    create_chat_session, get_chat_sessions, update_session_title, delete_chat_session,
    save_material, get_materials,
    save_quiz_score, get_quiz_stats,
    save_study_plan,
)
from ai.agent import run_agent
from ai.file_parser import extract_text, get_file_type
from config import Config

api_bp = Blueprint("api", __name__, url_prefix="/api")

# ── ICONS ─────────────────────────────────────────────────────────────────────
MODE_ICONS = {"Chat": "💬", "Quiz": "🎯", "Summarize": "📋", "Plan": "📅"}


# ── Chat ──────────────────────────────────────────────────────────────────────

@api_bp.route("/chat", methods=["POST"])
@require_login
def chat():
    data        = request.get_json(silent=True) or {}
    user_msg    = (data.get("message") or "").strip()
    mode        = data.get("mode", "Chat")           # Chat|Quiz|Summarize|Plan
    sess_id     = data.get("session_id")
    material_id = data.get("material_id")            # optional file context
    user_id     = current_user_id()

    if not user_msg:
        return jsonify({"error": "Message cannot be empty."}), 400
    if mode not in ("Chat", "Quiz", "Summarize", "Plan"):
        mode = "Chat"

    # Auto-detect intent if user typed a keyword (since mode pills were removed)
    if mode == "Chat":
        msg_lower = user_msg.lower()
        if "quiz" in msg_lower:
            mode = "Quiz"
        elif "summarize" in msg_lower or "summary" in msg_lower:
            mode = "Summarize"
        elif "plan" in msg_lower or "schedule" in msg_lower:
            mode = "Plan"

    # ── Ensure session exists ─────────────────────────────────────────────────
    if not sess_id:
        sess_id = create_chat_session(user_id, mode)

    # ── Update session title if first message ─────────────────────────────────
    existing = get_messages(sess_id, limit=1)
    if not existing:
        icon  = MODE_ICONS.get(mode, "💬")
        title = user_msg[:50]
        update_session_title(sess_id, title, icon)

    # ── Save user message ─────────────────────────────────────────────────────
    add_message(sess_id, "user", user_msg)

    # ── Build message history for AI ──────────────────────────────────────────
    history_rows = get_messages(sess_id, limit=20)
    ai_messages  = [{"role": row["role"], "content": row["content"]}
                    for row in history_rows]

    # ── File context ──────────────────────────────────────────────────────────
    file_context = ""
    if material_id:
        materials = get_materials(user_id)
        for m in materials:
            if m["id"] == int(material_id) and m["text_content"]:
                file_context = m["text_content"]
                break

    # ── Run AI agent ──────────────────────────────────────────────────────────
    result = run_agent(mode, ai_messages, file_context)

    # ── Save AI response ──────────────────────────────────────────────────────
    msg_id = add_message(sess_id, "assistant", result["content"], result["content_type"])

    # ── Persist study plan to DB ──────────────────────────────────────────────
    if result["content_type"] == "plan":
        save_study_plan(user_id, sess_id, user_msg[:60], result["content"])

    return jsonify({
        "session_id":   sess_id,
        "message_id":   msg_id,
        "content":      result["content"],
        "content_type": result["content_type"],
        "model":        result["model"],
    })


# ── File upload ───────────────────────────────────────────────────────────────

@api_bp.route("/upload", methods=["POST"])
@require_login
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file provided."}), 400

    file    = request.files["file"]
    sess_id = request.form.get("session_id")
    user_id = current_user_id()

    if not file.filename:
        return jsonify({"error": "Empty filename."}), 400

    file_type = get_file_type(file.filename)
    if not file_type:
        return jsonify({"error": "Unsupported file type. Use PDF, DOCX, PPTX, or TXT."}), 400

    # 250 MB limit check
    MAX_USER_STORAGE = 250 * 1024 * 1024
    from models import get_user_storage_used
    used = get_user_storage_used(user_id)
    
    # Read to get size without saving first if possible
    file_data = file.read()
    file_size = len(file_data)
    
    if used + file_size > MAX_USER_STORAGE:
        return jsonify({"error": f"Storage limit exceeded! You have {(used / 1024 / 1024):.1f} MB used out of 250 MB."}), 400
        
    file.seek(0)
    
    # Save to disk with a unique name
    safe_name = f"{uuid.uuid4().hex}.{file_type}"
    save_path = os.path.join(Config.UPLOAD_FOLDER, safe_name)
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    file.save(save_path)

    # Extract text
    text_content = extract_text(save_path, file_type)

    # Save to DB
    mat_id = save_material(
        user_id, sess_id,
        safe_name, file.filename,
        file_type, file_size, text_content
    )

    return jsonify({
        "success":       True,
        "material_id":   mat_id,
        "original_name": file.filename,
        "file_type":     file_type,
        "file_size":     file_size,
        "text_preview":  (text_content or "")[:300],
    })


# ── Storage ───────────────────────────────────────────────────────────────────

@api_bp.route("/storage", methods=["GET"])
@require_login
def get_storage():
    from models import get_user_storage_used
    used_bytes = get_user_storage_used(current_user_id())
    return jsonify({
        "used_bytes": used_bytes,
        "max_bytes": 250 * 1024 * 1024
    })


# ── Chat sessions ─────────────────────────────────────────────────────────────

@api_bp.route("/sessions", methods=["GET"])
@require_login
def list_sessions():
    user_id = current_user_id()
    rows    = get_chat_sessions(user_id)
    return jsonify([dict(r) for r in rows])


@api_bp.route("/sessions", methods=["POST"])
@require_login
def new_session():
    data    = request.get_json(silent=True) or {}
    mode    = data.get("mode", "Chat")
    user_id = current_user_id()
    sess_id = create_chat_session(user_id, mode)
    return jsonify({"session_id": sess_id}), 201


@api_bp.route("/sessions/<int:sess_id>", methods=["DELETE"])
@require_login
def delete_session(sess_id):
    user_id = current_user_id()
    delete_chat_session(sess_id, user_id)
    return jsonify({"success": True})


@api_bp.route("/sessions/<int:sess_id>/messages", methods=["GET"])
@require_login
def session_messages(sess_id):
    rows = get_messages(sess_id, limit=100)
    return jsonify([dict(r) for r in rows])


# ── Quiz score ────────────────────────────────────────────────────────────────

@api_bp.route("/quiz/score", methods=["POST"])
@require_login
def save_score():
    data    = request.get_json(silent=True) or {}
    user_id = current_user_id()
    sess_id = data.get("session_id")
    topic   = data.get("topic", "General")
    score   = int(data.get("score", 0))
    total   = int(data.get("total", 0))

    if total <= 0:
        return jsonify({"error": "Invalid score data."}), 400

    save_quiz_score(user_id, sess_id, topic, score, total)
    return jsonify({"success": True})


# ── User stats ────────────────────────────────────────────────────────────────

@api_bp.route("/stats", methods=["GET"])
@require_login
def stats():
    from models import get_user_by_id, get_db
    user_id = current_user_id()
    user    = get_user_by_id(user_id)
    quiz    = get_quiz_stats(user_id)

    # Count topics covered (unique quiz topics)
    with __import__("models").get_db() as db:
        topic_count = db.execute(
            "SELECT COUNT(DISTINCT topic) FROM quiz_scores WHERE user_id=?",
            (user_id,)
        ).fetchone()[0]
        session_count = db.execute(
            "SELECT COUNT(*) FROM chat_sessions WHERE user_id=?",
            (user_id,)
        ).fetchone()[0]
        msg_count = db.execute(
            """SELECT COUNT(*) FROM messages m
               JOIN chat_sessions cs ON cs.id=m.session_id
               WHERE cs.user_id=? AND m.role='user'""",
            (user_id,)
        ).fetchone()[0]

    return jsonify({
        "streak":          user["study_streak"] if user else 0,
        "quiz_accuracy":   quiz.get("accuracy", 0),
        "topics_covered":  topic_count,
        "total_sessions":  session_count,
        "questions_asked": msg_count,
    })


# ── Materials list ────────────────────────────────────────────────────────────

@api_bp.route("/materials", methods=["GET"])
@require_login
def materials():
    user_id = current_user_id()
    sess_id = request.args.get("session_id")
    rows    = get_materials(user_id, sess_id)
    return jsonify([{
        "id":            r["id"],
        "original_name": r["original_name"],
        "file_type":     r["file_type"],
        "file_size":     r["file_size"],
        "created_at":    r["created_at"],
    } for r in rows])


@api_bp.route("/materials/<int:mat_id>", methods=["DELETE"])
@require_login
def delete_material_route(mat_id):
    from models import get_material_by_id, delete_material
    user_id = current_user_id()
    mat = get_material_by_id(mat_id, user_id)
    if not mat:
        return jsonify({"error": "Material not found."}), 404
        
    # Delete file from disk
    file_path = os.path.join(Config.UPLOAD_FOLDER, mat["filename"])
    if os.path.exists(file_path):
        os.remove(file_path)
        
    delete_material(mat_id, user_id)
    return jsonify({"success": True})


# ── AI Health Check ──────────────────────────────────────────────────────────

@api_bp.route("/health_ai", methods=["GET"])
def health_ai():
    import requests
    from config import Config
    
    # 1. Check Ollama
    try:
        r = requests.get(Config.OLLAMA_BASE_URL, timeout=1)
        if r.status_code == 200:
            return jsonify({"ready": True, "model": "Ollama"})
    except Exception:
        pass
    
    # 2. Check OpenAI
    if Config.OPENAI_API_KEY and not Config.OPENAI_API_KEY.startswith("your-"):
        return jsonify({"ready": True, "model": "OpenAI"})
        
    return jsonify({"ready": False, "model": "None"})
