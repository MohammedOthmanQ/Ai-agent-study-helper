#!/usr/bin/env python3
"""
setup.py — StudyMind AI setup helper
Run once to install dependencies and create .env
"""

import os
import sys
import subprocess
import shutil

print("═" * 55)
print("  🧠  StudyMind AI — Setup")
print("═" * 55)

# ── 1. Check Python version ───────────────────────────────────────
if sys.version_info < (3, 10):
    print("❌ Python 3.10+ required. Current:", sys.version)
    sys.exit(1)
print(f"✅ Python {sys.version.split()[0]}")

# ── 2. Install dependencies ───────────────────────────────────────
print("\n📦 Installing Python dependencies...")
packages = [
    "flask", "flask-cors", "python-dotenv",
    "pdfplumber", "python-docx", "python-pptx",
    "requests", "openai",
]
result = subprocess.run(
    [sys.executable, "-m", "pip", "install", "--quiet"] + packages,
    capture_output=True, text=True
)
if result.returncode == 0:
    print("✅ Dependencies installed")
else:
    print("⚠️  Some packages failed (network may be offline)")
    print("   Core packages (flask, pdfplumber, etc.) must be installed manually:")
    print("   pip install flask pdfplumber python-docx python-pptx requests")

# ── 3. Create .env from example ───────────────────────────────────
if not os.path.exists(".env"):
    if os.path.exists(".env.example"):
        shutil.copy(".env.example", ".env")
        print("✅ Created .env from .env.example")
        print("   ⚠️  Edit .env and add your API keys!")
    else:
        with open(".env", "w") as f:
            f.write("SECRET_KEY=studymind-change-this\n")
            f.write("OPENAI_API_KEY=\n")
            f.write("OLLAMA_BASE_URL=http://localhost:11434\n")
            f.write("OLLAMA_MODEL=qwen3\n")
            f.write("GOOGLE_CLIENT_ID=\n")
            f.write("GOOGLE_CLIENT_SECRET=\n")
        print("✅ Created .env (please edit it)")
else:
    print("✅ .env already exists")

# ── 4. Create folders ─────────────────────────────────────────────
os.makedirs("uploads", exist_ok=True)
os.makedirs("instance", exist_ok=True)
print("✅ Created uploads/ and instance/ folders")

# ── 5. Init database ──────────────────────────────────────────────
print("\n🗄️  Initializing database...")
try:
    from models import init_db
    init_db()
    print("✅ Database ready at instance/studymind.db")
except Exception as e:
    print(f"❌ DB error: {e}")

print("\n" + "═" * 55)
print("  Setup complete!")
print("═" * 55)
print()
print("To start StudyMind AI:")
print("  python app.py")
print()
print("Then open: http://localhost:5000")
print()
print("Optional — Enable AI models:")
print("  • Qwen3 (local):  Install Ollama → ollama pull qwen3")
print("  • OpenAI:         Add OPENAI_API_KEY to .env")
print("  • Google OAuth:   Add credentials to .env")
print("═" * 55)
