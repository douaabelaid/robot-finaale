"""
COACHING_ENGINE.PY - AI Coaching with Ollama + Phi3
- Error feedback with cooldown
- Encouragement every 60 seconds
- Male voice via TTSEngine
Date: 2025
"""

import requests
import threading
import time
from typing import Dict, List, Optional


# â”€â”€ Ollama config â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
OLLAMA_URL   = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "tinyllama"

# â”€â”€ Timing â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
ERROR_COOLDOWN_SEC     = 60        # âœ… 1 minute avant de rÃ©pÃ©ter la mÃªme erreur
ENCOURAGEMENT_INTERVAL = 300       # âœ… encouragement toutes les 5 minutes
OLLAMA_TIMEOUT_SEC     = 25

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


class CoachingEngine:
    """
    AI coaching engine using Ollama + Phi3
    Generates spoken feedback via TTSEngine
    """

    def __init__(self, tts_engine, config: dict = None):
        self.tts    = tts_engine
        self.config = config or {}

        # Read intervals from config (fallback to module-level constants)
        self._error_cooldown         = self.config.get('error_cooldown_sec',         ERROR_COOLDOWN_SEC)
        self._encouragement_interval = self.config.get('encouragement_interval_sec', ENCOURAGEMENT_INTERVAL)

        # Cooldown tracking per error
        self._last_error_time: Dict[str, float] = {}

        # Encouragement tracking
        self._last_encouragement  = time.time()
        self._encouragement_idx   = 0

        # Session stats
        self._total_feedbacks = 0
        self._session_start   = time.time()

        # Ollama availability
        self._ollama_available = self._check_ollama()

        # Pending flag (avoid overlapping Ollama calls)
        self._pending = False

        # Debug counter
        self._debug_counter = 0

        status = (
            "âœ… Ollama + Phi3 connectÃ©"
            if self._ollama_available
            else "âš ï¸  Ollama offline â€” fallback messages actifs"
        )
        print(f"ðŸ§  CoachingEngine initialisÃ© | {status}")
        print(f"   â±ï¸  Error cooldown    : {self._error_cooldown}s")
        print(f"   â±ï¸  Encouragement     : {self._encouragement_interval}s")

    # â”€â”€ Ollama â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _check_ollama(self) -> bool:
        """Ping Ollama to check availability"""
        try:
            r = requests.get(
                "http://localhost:11434/api/tags",
                timeout=2
            )
            return r.status_code == 200
        except Exception:
            return False

    def _ask_phi3(self, prompt: str) -> Optional[str]:
        """Send prompt to Phi3 via Ollama"""
        try:
            payload = {
                "model":  OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 30   # âœ… reduced from 40 to 30
                }
            }
            r = requests.post(
                OLLAMA_URL,
                json=payload,
                timeout=OLLAMA_TIMEOUT_SEC
            )
            if r.status_code == 200:
                return r.json().get("response", "").strip()
        except Exception as e:
            print(f"âš ï¸  Phi3 error: {e}")
        return None

    def _truncate(self, text: str, max_words: int = 12) -> str:
        """
        âœ… Truncate AI response to first sentence, max N words.
        Also strips common Phi3 intro phrases like 'As a coach, I...'
        """
        if not text:
            return text

        # âœ… Remove common Phi3 intro patterns before the real advice
        intro_patterns = [
            "as a fitness coach,",
            "as a coach,",
            "as your coach,",
            "i would say",
            "i recommend",
            "i suggest",
            "correction:",
            "feedback:",
            "advice:",
            "note:",
        ]
        text_lower = text.lower()
        for pattern in intro_patterns:
            if text_lower.startswith(pattern):
                text = text[len(pattern):].strip()
                text_lower = text.lower()

        # âœ… If response contains a colon (e.g. "Coach: Align your knees")
        # take only what's after the colon
        if ':' in text:
            after_colon = text.split(':', 1)[1].strip()
            if len(after_colon) > 5:   # make sure it's not empty
                text = after_colon

        # Take first sentence only
        for sep in ['.', '!', '?', '\n', ' - ', 'â€”']:
            if sep in text:
                text = text.split(sep)[0].strip()
                break

        # Hard word limit
        words = text.split()
        if len(words) > max_words:
            text = ' '.join(words[:max_words])

        return text.strip()

    def _build_error_prompt(
        self,
        exercise: str,
        error: str,
        angles: Dict
    ) -> str:
        """Build coaching prompt for Phi3"""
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
            f"Examples: 'Push knees out now' "
            f"'Chest up, core tight' "
            f"No intro. No explanation."
        )

    def _build_encouragement_prompt(
        self,
        exercise: str,
        rep_count: int,
        elapsed_min: float
    ) -> str:
        """Build encouragement prompt for Phi3"""
        return (
            f"You are a high-energy fitness coach. "
            f"Write ONE short hype sentence (max 6 words). "
            f"Examples: "
            f"'Let's go, stay strong!' "
            f"'Powerful reps, keep moving!' "
            f"'You got this!' "
            f"No intro."
        )

    # â”€â”€ Feedback logic â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _can_speak_error(self, error: str) -> bool:
        """Check cooldown for this error"""
        now  = time.time()
        last = self._last_error_time.get(error, 0)
        return (now - last) >= self._error_cooldown

    def _is_busy(self) -> bool:
        """Returns True if pending Ollama call OR TTS is actively speaking"""
        return self._pending or self.tts.is_speaking()

    def _get_feedback_async(self, prompt: str, fallback: str):
        """Fetch Phi3 response in background then speak"""
        def _worker():
            self._pending = True
            response      = None

            if self._ollama_available:
                response = self._ask_phi3(prompt)

            # âœ… Truncate to first sentence + max 12 words
            message = self._truncate(response, max_words=12) if response else fallback

            print(f"ðŸ”Š Speaking: {message}")
            self.tts.speak(message)
            self._total_feedbacks += 1
            self._pending = False

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def process(
        self,
        exercise:  str,
        errors:    List[str],
        angles:    Dict,
        rep_count: int
    ):
        """
        Main method â€” call every frame from main loop
        """
        now        = time.time()
        time_since = now - self._last_encouragement

        # Debug print every ~90 frames to avoid spam
        self._debug_counter += 1
        if self._debug_counter % 90 == 0:
            print(f"[COACH] errors={errors} | busy={self._is_busy()} | "
                  f"encourage_in={max(0, self._encouragement_interval - time_since):.0f}s")

        # â”€â”€ Error feedback â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        if errors and not self._is_busy():
            for error in errors:
                time_since_error = now - self._last_error_time.get(error, 0)
                can_speak = self._can_speak_error(error)
                if self._debug_counter % 90 == 0:
                    print(f"   â†’ error='{error}' | "
                          f"cooldown_remaining={max(0, self._error_cooldown - time_since_error):.0f}s | "
                          f"can_speak={can_speak}")
                if can_speak:
                    self._last_error_time[error] = now
                    prompt   = self._build_error_prompt(exercise, error, angles)
                    fallback = FALLBACK_ERRORS.get(
                        error,
                        f"Watch your {error.replace('_', ' ')}!"
                    )
                    print(f"âš ï¸  Error detected: {error} â†’ fetching feedback...")
                    self._get_feedback_async(prompt, fallback)
                    break

        # â”€â”€ Encouragement every 60s â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        elif not errors and not self._is_busy():
            if time_since >= self._encouragement_interval:
                self._last_encouragement = now
                elapsed_min = (now - self._session_start) / 60
                prompt   = self._build_encouragement_prompt(
                    exercise, rep_count, elapsed_min)
                fallback = FALLBACK_ENCOURAGEMENT[
                    self._encouragement_idx % len(FALLBACK_ENCOURAGEMENT)
                ]
                self._encouragement_idx += 1
                print(f"ðŸ’¬ Encouragement triggered â†’ fetching...")
                self._get_feedback_async(prompt, fallback)

    def speak_immediate(self, text: str):
        """Speak immediately bypassing queue"""
        self.tts.speak(text, priority=True)

    def announce_rep(self, rep_count: int, exercise: str):
        """
        âœ… Announce rep milestones only if TTS is free.
        Prevents rep announcements from blocking feedback.
        """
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
            'ollama_used':     self._ollama_available
        }

    def close(self):
        print("ðŸ›‘ CoachingEngine fermÃ©")
        stats = self.get_stats()
        print(f"   Feedbacks donnÃ©s : {stats['total_feedbacks']}")
        print(f"   DurÃ©e session    : {stats['session_minutes']} min")


# â”€â”€ Test â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if __name__ == "__main__":
    from tts_engine import TTSEngine

    print("ðŸ§ª Test CoachingEngine")

    tts   = TTSEngine()
    coach = CoachingEngine(tts)

    time.sleep(1)

    print("Testing error feedback...")
    coach.process(
        exercise  = "squat",
        errors    = ["knees_inward"],
        angles    = {"avg_knee": 87.0, "avg_hip": 92.0},
        rep_count = 5
    )

    time.sleep(6)

    print("Testing rep milestone...")
    coach.announce_rep(10, "squat")

    time.sleep(4)

    coach.close()
    tts.stop()
    print("âœ… Test terminÃ©")