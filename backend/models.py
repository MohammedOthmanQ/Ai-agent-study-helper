"""
models.py — StudyMind database layer
Uses Python's built-in sqlite3 (no extra packages needed).
Tables: users, chat_sessions, messages, materials, quiz_scores, study_plans
"""

import sqlite3
import hashlib
import os
import time
from contextlib import contextmanager
from config import Config


# ── Connection helper ────────────────────────────────────────────────────────

def get_db_path():
    os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
    return Config.DATABASE_PATH


@contextmanager
def get_db():
    """Yield a sqlite3 connection with row_factory set."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── Schema ───────────────────────────────────────────────────────────────────

def init_db():
    """Create all tables if they don't exist."""
    with get_db() as db:
        db.executescript("""
        -- ── users ─────────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            email       TEXT    UNIQUE NOT NULL,
            password_hash TEXT,                          -- NULL for OAuth users
            first_name  TEXT    NOT NULL DEFAULT '',
            last_name   TEXT    NOT NULL DEFAULT '',
            avatar_url  TEXT,
            oauth_provider TEXT,                         -- 'google' | NULL
            oauth_id    TEXT,
            study_streak INTEGER NOT NULL DEFAULT 0,
            last_active TEXT,                            -- ISO-8601 date string
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── chat_sessions ─────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title       TEXT    NOT NULL DEFAULT 'New Chat',
            icon        TEXT    NOT NULL DEFAULT '💬',
            mode        TEXT    NOT NULL DEFAULT 'Chat',  -- Chat|Quiz|Summarize|Plan
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── messages ──────────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS messages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id  INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role        TEXT    NOT NULL CHECK(role IN ('user','assistant')),
            content     TEXT    NOT NULL,
            content_type TEXT   NOT NULL DEFAULT 'text',  -- text|quiz|summary|plan
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── materials (uploaded files) ────────────────────────────────────
        CREATE TABLE IF NOT EXISTS materials (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            session_id  INTEGER REFERENCES chat_sessions(id) ON DELETE SET NULL,
            filename    TEXT    NOT NULL,
            original_name TEXT  NOT NULL,
            file_type   TEXT    NOT NULL,   -- pdf|docx|pptx|txt
            file_size   INTEGER NOT NULL DEFAULT 0,
            text_content TEXT,              -- extracted text
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── quiz_scores ───────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS quiz_scores (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            session_id  INTEGER REFERENCES chat_sessions(id) ON DELETE SET NULL,
            topic       TEXT    NOT NULL DEFAULT 'General',
            score       INTEGER NOT NULL DEFAULT 0,
            total       INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── study_plans ───────────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS study_plans (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            session_id  INTEGER REFERENCES chat_sessions(id) ON DELETE SET NULL,
            topic       TEXT    NOT NULL DEFAULT 'General',
            plan_content TEXT   NOT NULL,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        -- ── indexes ───────────────────────────────────────────────────────
        CREATE INDEX IF NOT EXISTS idx_sessions_user  ON chat_sessions(user_id);
        CREATE INDEX IF NOT EXISTS idx_messages_sess  ON messages(session_id);
        CREATE INDEX IF NOT EXISTS idx_materials_user ON materials(user_id);
        CREATE INDEX IF NOT EXISTS idx_scores_user    ON quiz_scores(user_id);
        """)
    print("[DB] Database initialised at", get_db_path())


# ── Password helpers ─────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    """SHA-256 based password hash (bcrypt-quality not needed for local dev)."""
    salt = os.urandom(16).hex()
    digest = hashlib.sha256((salt + plain).encode()).hexdigest()
    return f"{salt}:{digest}"


def verify_password(plain: str, stored: str) -> bool:
    try:
        salt, digest = stored.split(":", 1)
        return hashlib.sha256((salt + plain).encode()).hexdigest() == digest
    except Exception:
        return False


# ── User helpers ─────────────────────────────────────────────────────────────

def create_user(email, first_name, last_name, password=None,
                oauth_provider=None, oauth_id=None, avatar_url=None):
    ph = hash_password(password) if password else None
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO users
               (email, password_hash, first_name, last_name,
                oauth_provider, oauth_id, avatar_url, last_active)
               VALUES (?,?,?,?,?,?,?, date('now'))""",
            (email, ph, first_name, last_name, oauth_provider, oauth_id, avatar_url)
        )
        return cur.lastrowid


def get_user_by_email(email):
    with get_db() as db:
        return db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()


def get_user_by_id(user_id):
    with get_db() as db:
        return db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def get_user_by_oauth(provider, oauth_id):
    with get_db() as db:
        return db.execute(
            "SELECT * FROM users WHERE oauth_provider=? AND oauth_id=?",
            (provider, oauth_id)
        ).fetchone()


def update_user_streak(user_id):
    """Increment streak if user studied today; reset if they missed a day."""
    with get_db() as db:
        row = db.execute(
            "SELECT study_streak, last_active FROM users WHERE id=?", (user_id,)
        ).fetchone()
        if not row:
            return
        import datetime
        today = datetime.date.today().isoformat()
        last  = row["last_active"] or ""
        try:
            last_date = datetime.date.fromisoformat(last)
            delta = (datetime.date.today() - last_date).days
            if delta == 0:
                return          # already counted today
            elif delta == 1:
                new_streak = row["study_streak"] + 1
            else:
                new_streak = 1  # streak broken
        except ValueError:
            new_streak = 1

        db.execute(
            "UPDATE users SET study_streak=?, last_active=? WHERE id=?",
            (new_streak, today, user_id)
        )


# ── Chat session helpers ──────────────────────────────────────────────────────

def create_chat_session(user_id, mode="Chat"):
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO chat_sessions (user_id, mode) VALUES (?,?)",
            (user_id, mode)
        )
        return cur.lastrowid


def get_chat_sessions(user_id, limit=30):
    with get_db() as db:
        return db.execute(
            """SELECT * FROM chat_sessions
               WHERE user_id=?
               ORDER BY updated_at DESC LIMIT ?""",
            (user_id, limit)
        ).fetchall()


def update_session_title(session_id, title, icon="💬"):
    with get_db() as db:
        db.execute(
            """UPDATE chat_sessions
               SET title=?, icon=?, updated_at=datetime('now')
               WHERE id=?""",
            (title[:60], icon, session_id)
        )


def delete_chat_session(session_id, user_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM chat_sessions WHERE id=? AND user_id=?",
            (session_id, user_id)
        )


# ── Message helpers ───────────────────────────────────────────────────────────

def add_message(session_id, role, content, content_type="text"):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO messages (session_id, role, content, content_type)
               VALUES (?,?,?,?)""",
            (session_id, role, content, content_type)
        )
        # Keep session updated_at fresh
        db.execute(
            "UPDATE chat_sessions SET updated_at=datetime('now') WHERE id=?",
            (session_id,)
        )
        return cur.lastrowid


def get_messages(session_id, limit=50):
    with get_db() as db:
        return db.execute(
            """SELECT * FROM messages
               WHERE session_id=?
               ORDER BY created_at ASC LIMIT ?""",
            (session_id, limit)
        ).fetchall()


# ── Material (file) helpers ───────────────────────────────────────────────────
def get_user_storage_used(user_id):
    with get_db() as db:
        res = db.execute("SELECT SUM(file_size) FROM materials WHERE user_id=?", (user_id,)).fetchone()
        return res[0] or 0


def save_material(user_id, session_id, filename, original_name,
                  file_type, file_size, text_content):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO materials
               (user_id, session_id, filename, original_name,
                file_type, file_size, text_content)
               VALUES (?,?,?,?,?,?,?)""",
            (user_id, session_id, filename, original_name,
             file_type, file_size, text_content)
        )
        return cur.lastrowid


def get_materials(user_id, session_id=None):
    with get_db() as db:
        if session_id:
            return db.execute(
                "SELECT * FROM materials WHERE user_id=? AND session_id=? ORDER BY created_at DESC",
                (user_id, session_id)
            ).fetchall()
        return db.execute(
            "SELECT * FROM materials WHERE user_id=? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()


def get_material_by_id(mat_id, user_id):
    with get_db() as db:
        return db.execute(
            "SELECT * FROM materials WHERE id=? AND user_id=?",
            (mat_id, user_id)
        ).fetchone()


def delete_material(mat_id, user_id):
    with get_db() as db:
        db.execute("DELETE FROM materials WHERE id=? AND user_id=?", (mat_id, user_id))


# ── Quiz score helpers ────────────────────────────────────────────────────────

def save_quiz_score(user_id, session_id, topic, score, total):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO quiz_scores (user_id, session_id, topic, score, total)
               VALUES (?,?,?,?,?)""",
            (user_id, session_id, topic, score, total)
        )
        return cur.lastrowid


def get_quiz_stats(user_id):
    with get_db() as db:
        row = db.execute(
            """SELECT
                COUNT(*) as total_quizzes,
                COALESCE(SUM(score),0) as total_correct,
                COALESCE(SUM(total),0) as total_questions
               FROM quiz_scores WHERE user_id=?""",
            (user_id,)
        ).fetchone()
        accuracy = 0
        if row and row["total_questions"] > 0:
            accuracy = round(row["total_correct"] / row["total_questions"] * 100)
        return dict(row) | {"accuracy": accuracy} if row else {}


# ── Study plan helpers ────────────────────────────────────────────────────────

def save_study_plan(user_id, session_id, topic, plan_content):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO study_plans (user_id, session_id, topic, plan_content)
               VALUES (?,?,?,?)""",
            (user_id, session_id, topic, plan_content)
        )
        return cur.lastrowid
