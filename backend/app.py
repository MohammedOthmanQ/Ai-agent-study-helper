"""
app.py — StudyMind AI Flask Application
Run with: python app.py
"""

import os
from flask import Flask, send_from_directory, session, jsonify
from config import Config
from models import init_db
from auth import auth_bp
from api.routes import api_bp


def create_app():
    import os
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    FRONTEND_DIR = os.path.join(os.path.dirname(BASE_DIR), "frontend")

    app = Flask(__name__, static_folder=os.path.join(FRONTEND_DIR, "static"), static_url_path="/static", template_folder=FRONTEND_DIR)
    app.config.from_object(Config)

    # ── Ensure upload folder exists ───────────────────────────────────────────
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)

    # ── Init DB ───────────────────────────────────────────────────────────────
    init_db()

    # ── Register blueprints ───────────────────────────────────────────────────
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    # ── CORS headers (for local development) ─────────────────────────────────
    @app.after_request
    def add_cors(response):
        response.headers["Access-Control-Allow-Origin"]      = "http://localhost:5000"
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"]     = "Content-Type"
        response.headers["Access-Control-Allow-Methods"]     = "GET,POST,DELETE,OPTIONS"
        return response

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        """Serve the StudyMind frontend HTML."""
        if path == "" or path == "index.html":
            return send_from_directory(FRONTEND_DIR, "index.html")
        # Serve root-level static files (uploads, etc.)
        if os.path.exists(os.path.join(BASE_DIR, path)):
            return send_from_directory(BASE_DIR, path)
        # Fallback — SPA
        return send_from_directory(FRONTEND_DIR, "index.html")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "app": "StudyMind AI"})

    return app


if __name__ == "__main__":
    app = create_app()
    print("\n" + "=" * 55)
    print("  StudyMind AI -- Local Server")
    print("=" * 55)
    print("  URL:      http://localhost:5000")
    print("  Database: instance/studymind.db")
    print("  Uploads:  uploads/")
    print("-" * 55)
    print("  AI Models:")
    print("  * Qwen3 (primary)  -- needs Ollama running locally")
    print("    -> Install: https://ollama.com")
    print("    -> Run:     ollama pull qwen3")
    print("  * OpenAI (fallback) -- set OPENAI_API_KEY in .env")
    print("  * Demo mode (if neither is configured)")
    print("=" * 55 + "\n")
    app.run(debug=Config.DEBUG, port=5000)
