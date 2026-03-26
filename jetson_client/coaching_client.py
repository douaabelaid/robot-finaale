"""
JETSON CLIENT - coaching_client.py
Replaces CoachingEngine on Jetson side.
Sends errors to PC Flask server, speaks corrections locally via TTS.
Same public API as CoachingEngine — drop-in replacement.
Date: 2025
"""

import requests
import threading
import time
import yaml
import os
from typing import Dict, List


# ── Load config ───────────────────────────────────────────────────────────────
config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
if not os.path.exists(config_path):
    config_path = os.path.join(os.path.dirname(__file__), 'config/config.yaml')

with open(config_path, encoding='utf-8') as f:        # ← encoding fix
    _cfg = yaml.safe_load(f)

_server   = _cfg.get('server', {})
_coaching = _cfg.get('coaching', {})

PC_SERVER_URL          = f"http://{_server.get('pc_url', 'localhost')}:{_server.get('port', 5000)}"
ERROR_COOLDOWN_SEC     = _coaching.get('error_cooldown_sec', 60)
ENCOURAGEMENT_INTERVAL = _coaching.get('encouragement_interval_sec', 300)
REQUEST_TIMEOUT        = _server.get('timeout_sec', 8)

# ── Fallback messages (if PC server offline) ──────────────────────────────────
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


class CoachingClient:
    """
    Jetson-side coaching — HTTP client version of CoachingEngine.
    Identical public API: process(), announce_rep(), announce_session_end()
    Drop-in replacement — only import changes in main.py.
    """

    def __init__(self, tts_engine, config: dict = None):
        self.tts    = tts_engine
        self.config = config or {}

        # Cooldown tracking per error
        self._last_error_time: Dict[str, float] = {}

        # Encouragement tracking
        self._last_encouragement = time.time()
        self._encouragement_idx  = 0

        # Session stats
        self._total_feedbacks = 0
        self._session_start   = time.time()

        # Server state
        self._server_available = self._check_server()
        self._pending          = False
        self._debug_counter    = 0

        status = (
            "✅ PC Server connecté"
            if self._server_available
            else "⚠️  PC offline — fallback messages actifs"
        )
        print(f"🧠 CoachingClient initialisé | {status}")
        print(f"   🌐 PC Server URL  : {PC_SERVER_URL}")
        print(f"   ⏱️  Error cooldown : {ERROR_COOLDOWN_SEC}s")
        print(f"   ⏱️  Encouragement  : {ENCOURAGEMENT_INTERVAL}s")

    # ── Server communication ──────────────────────────────────────────────────

    def _check_server(self) -> bool:
        """Ping PC server to check availability"""
        try:
            r = requests.get(f"{PC_SERVER_URL}/health", timeout=2)
            return r.status_code == 200
        except Exception:
            return False

    def _ask_server(self, endpoint: str, payload: dict) -> str:
        """Send request to PC Flask server, return correction text"""
        try:
            r = requests.post(
                f"{PC_SERVER_URL}/{endpoint}",
                json=payload,
                timeout=REQUEST_TIMEOUT
            )
            if r.status_code == 200:
                return r.json().get('correction', '')
        except Exception as e:
            print(f"⚠️  Server error: {e}")
            self._server_available = False
        return ''

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _is_busy(self) -> bool:
        return self._pending or self.tts.is_speaking()

    def _can_speak_error(self, error: str) -> bool:
        now  = time.time()
        last = self._last_error_time.get(error, 0)
        return (now - last) >= ERROR_COOLDOWN_SEC

    def _speak_async(self, endpoint: str, payload: dict, fallback: str):
        """Fetch correction from PC and speak — runs in background thread"""
        def _worker():
            self._pending = True
            message = ''

            if self._server_available:
                message = self._ask_server(endpoint, payload)

            if not message:
                message = fallback

            print(f"🔊 Speaking: {message}")
            self.tts.speak(message)
            self._total_feedbacks += 1
            self._pending = False

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

    # ── Public API — identical to CoachingEngine ──────────────────────────────

    def process(
        self,
        exercise:  str,
        errors:    List[str],
        angles:    Dict,
        rep_count: int
    ):
        """Main method — call every frame from main loop"""
        now        = time.time()
        time_since = now - self._last_encouragement

        self._debug_counter += 1
        if self._debug_counter % 90 == 0:
            print(f"[CLIENT] errors={errors} | busy={self._is_busy()} | "
                  f"encourage_in={max(0, ENCOURAGEMENT_INTERVAL - time_since):.0f}s")

        # ── Error feedback ─────────────────────────────────────────────────
        if errors and not self._is_busy():
            for error in errors:
                if self._can_speak_error(error):
                    self._last_error_time[error] = now
                    fallback = FALLBACK_ERRORS.get(
                        error, f"Watch your {error.replace('_', ' ')}!"
                    )
                    print(f"⚠️  Error: {error} → sending to PC...")
                    self._speak_async(
                        endpoint='correct',
                        payload={
                            'exercise': exercise,
                            'error':    error,
                            'angles':   angles
                        },
                        fallback=fallback
                    )
                    break

        # ── Encouragement every N minutes ──────────────────────────────────
        elif not errors and not self._is_busy():
            if time_since >= ENCOURAGEMENT_INTERVAL:
                self._last_encouragement = now
                fallback = FALLBACK_ENCOURAGEMENT[
                    self._encouragement_idx % len(FALLBACK_ENCOURAGEMENT)
                ]
                self._encouragement_idx += 1
                print("💬 Encouragement triggered...")
                self._speak_async(
                    endpoint='encourage',
                    payload={
                        'exercise':  exercise,
                        'rep_count': rep_count
                    },
                    fallback=fallback
                )

    def speak_immediate(self, text: str):
        """Speak immediately bypassing queue"""
        self.tts.speak(text, priority=True)

    def announce_rep(self, rep_count: int, exercise: str):
        """Announce rep milestones only if TTS is free"""
        milestones = [5, 10, 15, 20, 25, 30]
        if rep_count in milestones and not self.tts.is_speaking():
            self.tts.speak(f"{rep_count} reps! Keep going!")

    def announce_session_end(self):
        """Announce end of session"""
        self.tts.speak(
            "Session complete. Great work today!",
            priority=True
        )

    def get_stats(self) -> Dict:
        elapsed = (time.time() - self._session_start) / 60
        return {
            'total_feedbacks': self._total_feedbacks,
            'session_minutes': round(elapsed, 1),
            'server_used':     self._server_available
        }

    def close(self):
        print("🛑 CoachingClient fermé")
        stats = self.get_stats()
        print(f"   Feedbacks donnés  : {stats['total_feedbacks']}")
        print(f"   Durée session     : {stats['session_minutes']} min")
        print(f"   PC Server utilisé : "
              f"{'Oui' if stats['server_used'] else 'Non (fallback)'}")