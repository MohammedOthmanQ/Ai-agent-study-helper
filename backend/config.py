import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ── Flask core ──
    SECRET_KEY          = os.getenv("SECRET_KEY", "dev-secret-key-please-change")
    DEBUG               = os.getenv("DEBUG", "true").lower() == "true"

    # ── Database ──
    BASE_DIR            = os.path.abspath(os.path.dirname(__file__))
    DATABASE_PATH       = os.path.join(BASE_DIR, "instance", "studymind.db")

    # ── Session ──
    SESSION_COOKIE_NAME     = "studymind_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7   # 7 days

    # ── File uploads ──
    UPLOAD_FOLDER       = os.path.join(BASE_DIR, os.getenv("UPLOAD_FOLDER", "uploads"))
    MAX_CONTENT_LENGTH  = int(os.getenv("MAX_CONTENT_LENGTH_MB", 16)) * 1024 * 1024
    ALLOWED_EXTENSIONS  = {"pdf", "docx", "pptx", "txt"}

    # ── OpenAI ──
    OPENAI_API_KEY      = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL        = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # ── Ollama / Qwen3 (local) ──
    OLLAMA_BASE_URL     = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL        = os.getenv("OLLAMA_MODEL", "qwen3:8b")

    # ── Google OAuth ──
    GOOGLE_CLIENT_ID        = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET    = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GOOGLE_REDIRECT_URI     = "http://localhost:5000/auth/google/callback"
    GOOGLE_AUTH_URL         = "https://accounts.google.com/o/oauth2/v2/auth"
    GOOGLE_TOKEN_URL        = "https://oauth2.googleapis.com/token"
    GOOGLE_USERINFO_URL     = "https://www.googleapis.com/oauth2/v2/userinfo"
