"""
ai/agent.py — StudyMind AI Agent
Uses Agno framework to orchestrate:
  • Qwen3 via Ollama (primary — fully local)
  • OpenAI GPT (fallback — if Ollama unavailable)
"""

import json
import requests
from config import Config


# ── Prompt templates ─────────────────────────────────────────────────────────

SYSTEM_PROMPTS = {
    "Chat": """You are StudyMind AI, an intelligent study assistant for university students.
Your role is to GUIDE students toward understanding — NOT simply give direct answers.
When a student asks a question:
1. Provide a conceptual overview first
2. Break the explanation into 2-3 guided hints
3. Encourage critical thinking
4. Format responses with markdown (bold, bullets, numbered lists)
5. Keep responses focused and educational
Always be encouraging, patient, and pedagogically sound.""",

    "Quiz": """You are StudyMind AI in Quiz Mode.
Generate multiple-choice quizzes from the provided content or topic.
CRITICAL: You MUST respond with ONLY valid JSON in this exact format (no other text):
{
  "questions": [
    {
      "q": "Question text here?",
      "opts": ["A) Option one", "B) Option two", "C) Option three", "D) Option four"],
      "ans": 0
    }
  ]
}
Where "ans" is the 0-based index of the correct option.
Generate exactly 5 questions unless the user specifies a different number.
Make questions educational, clear, and varied in difficulty.""",

    "Summarize": """You are StudyMind AI in Summarize Mode.
Extract and summarize the key points from the provided content.
CRITICAL: You MUST respond with ONLY valid JSON in this exact format (no other text):
{
  "title": "Topic Title Here",
  "points": [
    "Key point 1 — clear and concise",
    "Key point 2 — clear and concise",
    "Key point 3 — clear and concise",
    "Key point 4 — clear and concise",
    "Key point 5 — clear and concise"
  ]
}
Generate 5-8 key points. Each point should be a complete, informative sentence.""",

    "Plan": """You are StudyMind AI in Study Plan Mode.
Create a personalised 3-day study plan based on the topic and materials provided.
Format your response in clear markdown with:
- Day-by-day breakdown (🗓 Day 1, 🗓 Day 2, 🗓 Day 3)
- Specific topics to cover each day
- Time estimates for each activity
- Tips for effective studying
- A quick revision checklist
Be practical, specific, and encouraging.""",
}


# ── Ollama (Qwen3 local) ─────────────────────────────────────────────────────

def call_ollama(messages: list, system_prompt: str, temperature: float = 0.7) -> str | None:
    """Call Qwen3 via local Ollama. Returns None if Ollama is not available."""
    try:
        payload = {
            "model": Config.OLLAMA_MODEL,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        resp = requests.post(
            f"{Config.OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "").strip()
    except Exception as e:
        print(f"[Ollama] Unavailable: {e}")
        return None


# ── OpenAI fallback ──────────────────────────────────────────────────────────

def call_openai(messages: list, system_prompt: str, temperature: float = 0.7) -> str | None:
    """Call OpenAI API as fallback. Returns None if API key not configured."""
    if not Config.OPENAI_API_KEY or Config.OPENAI_API_KEY.startswith("your-"):
        print("[OpenAI] API key not configured.")
        return None
    try:
        import urllib.request
        import urllib.error

        payload = {
            "model": Config.OPENAI_MODEL,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
            "temperature": temperature,
        }
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            result = json.loads(r.read())
        return result["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"[OpenAI] Error: {e}")
        return None


# ── Demo fallback (no AI configured) ─────────────────────────────────────────

def get_demo_response(mode: str, user_message: str) -> str:
    """Return a demo response when no AI backend is available."""
    if mode == "Quiz":
        return json.dumps({
            "questions": [
                {"q": "What is the primary purpose of the OSI model?",
                 "opts": ["A) To define hardware standards", "B) To provide a framework for network communication",
                          "C) To encrypt data", "D) To manage IP addresses"], "ans": 1},
                {"q": "Which layer of the OSI model is responsible for routing?",
                 "opts": ["A) Transport", "B) Data Link", "C) Network", "D) Session"], "ans": 2},
                {"q": "What does TCP stand for?",
                 "opts": ["A) Transfer Control Protocol", "B) Transmission Control Protocol",
                          "C) Terminal Connection Protocol", "D) Transport Circuit Protocol"], "ans": 1},
                {"q": "Which protocol automatically assigns IP addresses?",
                 "opts": ["A) DNS", "B) ARP", "C) FTP", "D) DHCP"], "ans": 3},
                {"q": "What is the purpose of DNS?",
                 "opts": ["A) Assign IP addresses", "B) Resolve domain names to IP addresses",
                          "C) Encrypt traffic", "D) Route packets"], "ans": 1},
            ]
        })
    if mode == "Summarize":
        return json.dumps({
            "title": "Study Content Overview",
            "points": [
                "Connect your OpenAI API key or start Ollama to get AI-powered summaries.",
                "The StudyMind agent supports Chat, Quiz, Summarize, and Study Plan modes.",
                "Upload PDF, DOCX, or PPTX files and the agent will extract their content.",
                "Your study history and quiz scores are saved to your account.",
                "Configure your .env file with OPENAI_API_KEY to enable live AI responses.",
            ]
        })
    if mode == "Plan":
        return (
            "📅 **3-Day Study Plan** *(Demo — connect AI for personalised plans)*\n\n"
            "🗓 **Day 1** — Review core concepts & uploaded materials (2–3 hrs)\n"
            "• Read through lecture notes carefully\n"
            "• Highlight key definitions and formulas\n"
            "• Create a concept map\n\n"
            "🗓 **Day 2** — Practice problems & past exams (3 hrs)\n"
            "• Attempt practice questions\n"
            "• Use Quiz Mode to test yourself\n"
            "• Review weak areas immediately\n\n"
            "🗓 **Day 3** — Weak areas + quick revision (2 hrs)\n"
            "• Focus only on topics you struggled with\n"
            "• Quick summary review using Summarize Mode\n"
            "• Rest well before the exam! 🎯\n\n"
            "💡 *Add your OPENAI_API_KEY or start Ollama for personalised plans.*"
        )
    return (
        f"👋 This is a **demo response** for: *{user_message[:80]}*\n\n"
        "StudyMind AI is ready! To enable live AI responses:\n"
        "• **Option 1 (Local):** Install [Ollama](https://ollama.com) and run `ollama pull qwen3`\n"
        "• **Option 2 (Cloud):** Add your `OPENAI_API_KEY` to the `.env` file\n\n"
        "All features (file upload, chat history, quizzes, summaries) are fully functional. 🚀"
    )


# ── Main agent entry point ────────────────────────────────────────────────────

def run_agent(mode: str, messages: list, file_context: str = "") -> dict:
    """
    Run the StudyMind agent.

    Args:
        mode:         'Chat' | 'Quiz' | 'Summarize' | 'Plan'
        messages:     list of {role, content} conversation history
        file_context: extracted text from uploaded file (optional)

    Returns:
        {
          'content':      str   — response text (may be JSON for Quiz/Summary),
          'content_type': str   — 'text' | 'quiz' | 'summary' | 'plan',
          'model':        str   — which model was used,
        }
    """
    system_prompt = SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["Chat"])

    # Inject file context into system prompt if available
    if file_context:
        system_prompt += f"\n\n--- UPLOADED STUDY MATERIAL ---\n{file_context[:8000]}\n--- END OF MATERIAL ---"

    content_type_map = {
        "Quiz":      "quiz",
        "Summarize": "summary",
        "Plan":      "plan",
        "Chat":      "text",
    }
    content_type = content_type_map.get(mode, "text")

    # 1. Try Qwen3 via Ollama first (local, free)
    response = call_ollama(messages, system_prompt)
    model_used = f"qwen3 (ollama)"

    # 2. Fallback to OpenAI
    if response is None:
        response = call_openai(messages, system_prompt)
        model_used = Config.OPENAI_MODEL

    # 3. Final fallback: demo response
    if response is None:
        last_user_msg = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
        )
        response = get_demo_response(mode, last_user_msg)
        model_used = "demo"

    # For Quiz and Summary modes, validate JSON
    if mode in ("Quiz", "Summarize"):
        try:
            # Strip any markdown code fences if model added them
            clean = response.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            json.loads(clean)        # validate
            response = clean
        except (json.JSONDecodeError, IndexError):
            # Model didn't return valid JSON — wrap in text response
            content_type = "text"

    return {
        "content":      response,
        "content_type": content_type,
        "model":        model_used,
    }
