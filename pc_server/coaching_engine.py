"""
PC SERVER - coaching_engine.py
Flask + Ollama + Phi3
Receives requests from Jetson, returns corrections
Run this on your PC: python coaching_engine.py
Date: 2025 (Optimized)
"""

from flask import Flask, request, jsonify
import requests
import random

app = Flask(__name__)

# â”€â”€ Ollama config â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
OLLAMA_URL        = "http://localhost:11434/api/generate"
OLLAMA_MODEL      = "phi3:mini"
OLLAMA_TIMEOUT    = 8

# â”€â”€ Fallback messages (if Ollama offline) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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

# â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def ollama_alive() -> bool:
    """Check if Ollama server is online"""
    try:
        r = requests.get("http://localhost:11434/api/version", timeout=3)
        return r.status_code == 200
    except:
        return False

def _ask_phi3(prompt: str):
    """Send prompt to Phi3 via Ollama with safe fallback"""
    if not ollama_alive():
        print("âš ï¸ Ollama offline, using fallback.")
        return None
    try:
        payload = {
            "model":  OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.7, "num_predict": 30}
        }
        r = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"âš ï¸ Phi3 error: {e}")
        return None

def _truncate(text: str, max_words: int = 12) -> str:
    """Truncate AI response to first sentence, max N words"""
    text = text or ""
    words = text.split()
    if not words:
        return "Keep going!"
    return ' '.join(words[:max_words]).strip()

def _build_error_prompt(exercise: str, error: str, angles: dict) -> str:
    angle_summary = ", ".join(
        f"{k.replace('_', ' ')}: {v:.0f}Â°"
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

# â”€â”€ Flask Routes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@app.route('/health', methods=['GET'])
def health():
    """Jetson pings this to check PC server is alive"""
    return jsonify({'status': 'ok'})

@app.route('/correct', methods=['POST'])
def correct():
    """Jetson sends error â†’ PC returns correction text"""
    data     = request.json
    exercise = data.get('exercise', 'squat')
    error    = data.get('error', '')
    angles   = data.get('angles', {})

    prompt   = _build_error_prompt(exercise, error, angles)
    response = _ask_phi3(prompt)
    message  = _truncate(response, 12) if response else FALLBACK_ERRORS.get(
        error, f"Watch your {error.replace('_', ' ')}!"
    )

    print(f"[CORRECT] {error} â†’ {message}")
    return jsonify({'correction': message})

@app.route('/encourage', methods=['POST'])
def encourage():
    """Jetson requests encouragement â†’ PC returns hype message"""
    prompt   = _build_encouragement_prompt()
    response = _ask_phi3(prompt)
    message  = _truncate(response, 8) if response else random.choice(FALLBACK_ENCOURAGEMENT)

    print(f"[ENCOURAGE] â†’ {message}")
    return jsonify({'correction': message})

@app.route('/evaluate', methods=['POST'])
def evaluate():
    """Jetson sends session summary â†’ PC returns evaluation"""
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
    
    print(f"[EVALUATE] â†’ {message}")
    return jsonify({'evaluation': message})

# â”€â”€ Entry point â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if __name__ == '__main__':
    print("=" * 50)
    print("ðŸ§  FITNESS COACH â€” PC Server")
    print("=" * 50)
    if not ollama_alive():
        print("âš ï¸ Ollama offline. All responses will fallback.")
    print("Make sure Ollama is running: ollama serve")
    print("Make sure Phi3 is pulled:    ollama pull phi3:mini")
    print("Listening on port 5000...")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)