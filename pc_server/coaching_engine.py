"""
PC SERVER - coaching_engine.py
Flask + Ollama + Phi3
Receives requests from Jetson, returns corrections
Run this on your PC: python coaching_engine.py
Date: 2025
"""

from flask import Flask, request, jsonify
import requests
import random

app = Flask(__name__)

# ── Ollama config ─────────────────────────────────────────────────────────────
OLLAMA_URL        = "http://localhost:11434/api/generate"
OLLAMA_MODEL      = "phi3:mini"
OLLAMA_TIMEOUT    = 8

# ── Fallback messages (if Ollama offline) ─────────────────────────────────────
FALLBACK_ERRORS = {
    "depth_insufficient": "Go deeper! Thighs parallel to floor.",
    "asymmetry":          "Both sides uneven. Focus on balance.",
    "knees_inward":       "Push knees out! Keep them over toes.",
    "back_bent":          "Straighten your back! Tighten your core.",
}

FALLBACK_ENCOURAGEMENT = [
    "Great work! Keep pushing!",
    "Excellent form! Stay focused!",
    "You are doing amazing!",
    "Strong effort! Maintain that pace!",
    "Perfect! Keep that rhythm going!",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _ask_phi3(prompt: str):
    """Send prompt to Phi3 via Ollama"""
    try:
        payload = {
            "model":  OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.7, "num_predict": 30}
        }
        r = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
        if r.status_code == 200:
            return r.json().get("response", "").strip()
    except Exception as e:
        print(f"⚠️  Phi3 error: {e}")
    return None


def _truncate(text: str, max_words: int = 12) -> str:
    """Truncate AI response to first sentence, max N words"""
    if not text:
        return text

    intro_patterns = [
        "as a fitness coach,", "as a coach,", "as your coach,",
        "i would say", "i recommend", "i suggest",
        "correction:", "feedback:", "advice:", "note:",
    ]
    text_lower = text.lower()
    for pattern in intro_patterns:
        if text_lower.startswith(pattern):
            text = text[len(pattern):].strip()
            text_lower = text.lower()

    if ':' in text:
        after_colon = text.split(':', 1)[1].strip()
        if len(after_colon) > 5:
            text = after_colon

    for sep in ['.', '!', '?', '\n', ' - ', '—']:
        if sep in text:
            text = text.split(sep)[0].strip()
            break

    words = text.split()
    if len(words) > max_words:
        text = ' '.join(words[:max_words])

    return text.strip()


def _build_error_prompt(exercise: str, error: str, angles: dict) -> str:
    angle_summary = ", ".join(
        f"{k.replace('_', ' ')}: {v:.0f}°"
        for k, v in angles.items()
        if isinstance(v, (int, float))
    )
    return (
        f"You are a strict but motivating fitness coach. "
        f"Exercise: {exercise}. "
        f"Problem: {error.replace('_', ' ')}. "
        f"Angles: {angle_summary}. "
        f"Give ONE short spoken correction (max 8 words). "
        f"Direct, energetic, action verb first. "
        f"No intro. No explanation."
    )


def _build_encouragement_prompt() -> str:
    return (
        f"You are a high-energy fitness coach. "
        f"Write ONE short hype sentence (max 6 words). "
        f"Examples: 'Let's go, stay strong!' 'Powerful reps, keep moving!' "
        f"No intro."
    )


# ── Flask Routes ──────────────────────────────────────────────────────────────

@app.route('/health', methods=['GET'])
def health():
    """Jetson pings this to check PC server is alive"""
    return jsonify({'status': 'ok'})


@app.route('/correct', methods=['POST'])
def correct():
    """Jetson sends error → PC returns correction text"""
    data     = request.json
    exercise = data.get('exercise', 'squat')
    error    = data.get('error', '')
    angles   = data.get('angles', {})

    prompt   = _build_error_prompt(exercise, error, angles)
    response = _ask_phi3(prompt)
    message  = _truncate(response, 12) if response else FALLBACK_ERRORS.get(
        error, f"Watch your {error.replace('_', ' ')}!"
    )

    print("\n" + "=" * 50)
    print("📥  POST /correct — received payload:")
    print(f"    exercise : {exercise}")
    print(f"    error    : {error}")
    print(f"    angles   : {angles}")
    print("─" * 50)
    print(f"🤖  Phi-3 raw response : {response}")
    print(f"✅  Final correction   : {message}")
    print("=" * 50 + "\n")
    return jsonify({'correction': message})


@app.route('/encourage', methods=['POST'])
def encourage():
    """Jetson requests encouragement → PC returns hype message"""
    prompt   = _build_encouragement_prompt()
    response = _ask_phi3(prompt)
    message  = _truncate(response, 8) if response else random.choice(FALLBACK_ENCOURAGEMENT)

    print(f"💬 /encourage → {message}")
    return jsonify({'correction': message})

@app.route('/evaluate', methods=['POST'])
def evaluate():
    """Jetson sends session summary → PC returns evaluation"""
    data = request.json
    exercise = data.get('exercise', 'squat')
    reps = data.get('total_reps', 0)
    errors = data.get('errors', [])
    duration = data.get('duration_minutes', 0)
    
    prompt = (
        f"You are a fitness coach. Give a short session evaluation. "
        f"Exercise: {exercise}. Reps: {reps}. "
        f"Duration: {duration:.1f} minutes. "
        f"Errors detected: {errors}. "
        f"Write 2 sentences max. Be encouraging."
    )
    
    response = _ask_phi3(prompt)
    message = _truncate(response, 20) if response else \
        f"Great session! {reps} reps completed. Keep it up!"
    
    print(f"📊 /evaluate → {message}")
    return jsonify({'evaluation': message})

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print("=" * 50)
    print("🧠 FITNESS COACH — PC Server")
    print("=" * 50)
    print("Make sure Ollama is running: ollama serve")
    print("Make sure Phi3 is pulled:    ollama pull phi3:mini")
    print("Listening on port 5000...")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False)
