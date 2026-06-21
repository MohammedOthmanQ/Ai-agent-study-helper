# StudyMind AI

A full-stack AI study assistant built with Flask and vanilla JavaScript.

---

## Project Structure

```
StudyAi/
├── .env                          ← Your config (edit this)
├── .env.example                  ← Config template
├── requirements.txt              ← Python dependencies
├── run.ps1                       ← Windows PowerShell startup script
├── run.bat                       ← Windows CMD startup script
├── backend/
│   ├── app.py                    ← Flask entry point
│   ├── config.py                 ← Loads .env, centralizes all settings
│   ├── models.py                 ← SQLite database + all CRUD functions
│   ├── auth.py                   ← /auth/* routes (login, register, Google OAuth)
│   ├── setup.py                  ← One-time setup script
│   ├── api/
│   │   └── routes.py             ← /api/* routes (chat, upload, sessions, stats)
│   ├── ai/
│   │   ├── agent.py              ← AI orchestration: Qwen3 → OpenAI → demo
│   │   └── file_parser.py        ← PDF/DOCX/PPTX/TXT text extraction
│   ├── instance/
│   │   └── studymind.db          ← SQLite database (auto-created)
│   └── uploads/                  ← Uploaded student files
└── frontend/
    ├── index.html                ← Single-page application (UI + inline JS)
    └── static/
        ├── css/
        │   ├── theme.css         ← CSS variables for dark/light modes
        │   └── main.css          ← Light mode color overrides
        └── js/
            └── theme.js          ← Dark/light toggle + localStorage persistence
```

---

## Quick Start

### Option 1 — Windows scripts (easiest)

```powershell
# PowerShell
.\run.ps1

# Or CMD
run.bat
```

### Option 2 — Manual

```bash
# Step 1: Install dependencies
pip install -r requirements.txt

# Step 2: Configure environment
copy .env.example .env
# Edit .env with your settings

# Step 3: Run
cd backend
py -3 app.py
```

### Step 4 — Open the app

```
http://localhost:5000
```

### First-time setup (optional helper)

```bash
python backend/setup.py
```

Checks Python 3.10+, installs deps, creates `.env`, and initializes the database.

---

## AI Models

The app works in **demo mode** with no configuration. To enable real AI:

### Option A: Qwen3 via Ollama — recommended (local, free)

```bash
# 1. Install Ollama from https://ollama.com
# 2. Pull the exact model the app uses:
ollama pull qwen3:8b
# 3. Ollama auto-starts — no extra config needed
```

Auto-detected at `http://localhost:11434`. Default model: **`qwen3:8b`** (8 billion parameters). Override in `.env` with `OLLAMA_MODEL=qwen3:14b` etc.

### Option B: OpenAI (cloud, requires API key)

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

**Priority order:** Qwen3 (Ollama) → OpenAI → Demo mode

---

## Google OAuth (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project → Enable "Google+ API"
3. Create OAuth credentials (Web application)
4. Set redirect URI: `http://localhost:5000/auth/google/callback`
5. Add to `.env`:

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
```

---

## Features

### Authentication
- Email/password registration and login (SHA-256 + salt)
- Google OAuth 2.0 (create or link account)
- Session-based auth (Flask sessions, 7-day expiry)
- User profile with name, email, avatar initial

### Chat & AI Modes
- **Chat** — Conversational Q&A using the Socratic method
- **Quiz** — 5 multiple-choice questions returned as JSON
- **Summarize** — 5–8 key points extracted as JSON
- **Plan** — 3-day study plan in Markdown format
- Mode auto-detected from message keywords ("quiz", "summarize", "plan")
- File context injection: attach an uploaded file to any conversation

### File Management
- Upload PDF, DOCX, PPTX, TXT (up to 16 MB per file)
- Automatic text extraction (pdfplumber, python-docx, python-pptx)
- 250 MB storage quota per user
- Storage usage bar in the right panel
- Delete files at any time

### Statistics & Tracking
- Study streak (consecutive days active)
- Quiz accuracy (percentage across all attempts)
- Topics covered (unique quiz topics)
- Total sessions and questions asked

### UI
- Dark mode (default) and light mode with one-click toggle
- Theme persisted to localStorage
- Sidebar with full session history
- Right panel for document context management
- Suggestion cards on empty chat
- Toast notifications and typing indicator
- Stop generation button

---

## API Endpoints

### Authentication

| Method | Route | Body / Params | Description |
|--------|-------|---------------|-------------|
| POST | `/auth/register` | `{first_name, last_name, email, password}` | Create account, auto sign-in |
| POST | `/auth/login` | `{email, password}` | Sign in |
| POST | `/auth/logout` | — | Sign out |
| GET | `/auth/me` | — | Current user from session |
| GET | `/auth/google` | — | Start Google OAuth flow |
| GET | `/auth/google/callback` | `?code&state` | OAuth callback, redirects to `/?login=success` |

### Chat & Files

| Method | Route | Body / Params | Description |
|--------|-------|---------------|-------------|
| POST | `/api/chat` | `{message, mode, session_id?, material_id?}` | Send message, get AI response |
| POST | `/api/upload` | FormData: `file`, `session_id?` | Upload and extract file text |
| GET | `/api/storage` | — | Storage quota usage |
| GET | `/api/health_ai` | — | Check if Ollama/OpenAI is available |

### Sessions & Messages

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/sessions` | List all user sessions |
| POST | `/api/sessions` | Create new session (`{mode?}`) |
| DELETE | `/api/sessions/<id>` | Delete session and all its messages |
| GET | `/api/sessions/<id>/messages` | Get up to 100 messages in a session |

### Quiz & Statistics

| Method | Route | Body | Description |
|--------|-------|------|-------------|
| POST | `/api/quiz/score` | `{session_id, topic, score, total}` | Save quiz attempt |
| GET | `/api/stats` | — | Streak, accuracy, topics, totals |

### Materials

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/materials` | List uploaded files (`?session_id` optional filter) |
| DELETE | `/api/materials/<id>` | Delete file from DB and disk |

### Other

| Route | Description |
|-------|-------------|
| `GET /` | Serves `frontend/index.html` |
| `GET /health` | `{status, app}` health check |

---

## Chat Request Example

```json
POST /api/chat
{
  "message": "What is polymorphism in OOP?",
  "mode": "Chat",
  "session_id": 1,
  "material_id": null
}
```

Response:
```json
{
  "session_id": 1,
  "message_id": 42,
  "content": "...",
  "content_type": "text",
  "model": "qwen3"
}
```

---

## Database Schema

SQLite at `backend/instance/studymind.db`. All tables auto-created on first run.

| Table | Key Columns |
|-------|-------------|
| `users` | `id`, `email`, `password_hash`, `first_name`, `last_name`, `oauth_provider`, `oauth_id`, `study_streak`, `last_active` |
| `chat_sessions` | `id`, `user_id`, `title`, `icon`, `mode`, `created_at`, `updated_at` |
| `messages` | `id`, `session_id`, `role` (user/assistant), `content`, `content_type`, `created_at` |
| `materials` | `id`, `user_id`, `session_id`, `filename`, `original_name`, `file_type`, `file_size`, `text_content` |
| `quiz_scores` | `id`, `user_id`, `session_id`, `topic`, `score`, `total` |
| `study_plans` | `id`, `user_id`, `session_id`, `topic`, `plan_content` |

WAL mode and foreign keys are enabled on every connection.

---

## Configuration (.env)

```env
# Flask
SECRET_KEY=studymind-secret-key-change-in-production

# OpenAI (optional)
OPENAI_API_KEY=your-openai-api-key-here
OPENAI_MODEL=gpt-4o-mini

# Ollama (optional, default shown)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3

# Google OAuth (optional)
GOOGLE_CLIENT_ID=your-google-client-id-here
GOOGLE_CLIENT_SECRET=your-google-client-secret-here

# App
UPLOAD_FOLDER=uploads
MAX_CONTENT_LENGTH_MB=16
DEBUG=true
```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Flask 3.0.3 |
| Database | SQLite via `sqlite3` (WAL mode) |
| Auth | SHA-256 + salt, Flask sessions, Google OAuth 2.0 |
| AI (primary) | Qwen3:8B via Ollama (local) — `qwen3:8b` |
| AI (fallback) | OpenAI GPT-4o-mini |
| File Parsing | pdfplumber, python-docx, python-pptx |
| Frontend | Vanilla HTML5 / CSS3 / ES6 JS (single page, no framework) |

## Dependencies

```
flask==3.0.3
flask-sqlalchemy==3.1.1
flask-session==0.8.0
flask-cors==4.0.1
werkzeug==3.0.3
authlib==1.3.1
requests==2.32.3
python-dotenv==1.0.1
openai==1.35.13
agno==1.1.9
pdfplumber==0.11.0
python-docx==1.1.2
python-pptx==0.6.23
bcrypt==4.1.3
itsdangerous==2.2.0
```
