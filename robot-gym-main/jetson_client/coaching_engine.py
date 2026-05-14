"""
COACHING_ENGINE.PY
Smart rule-based coach — contextual, angle-aware, varied.
Sounds like AI, zero hallucination, instant response.
"""

import time
import random
import threading
from typing import Dict, List, Optional

# ── Contextual feedback: Longer detailed phrases ────────────
# Each entry is a lambda(angles) -> string
CONTEXTUAL_FEEDBACK = {
    "knees_inward": [
        lambda a: "Push your knees outward",
        lambda a: "Push your knees wider apart",
        lambda a: "Keep your knees tracking outward",
    ],
    "depth_insufficient": [
        lambda a: "Go deeper into the squat position",
        lambda a: "Aim for more depth in your squat",
        lambda a: "Lower yourself down further",
    ],
    "asymmetry": [
        lambda a: "Keep your balance centered",
        lambda a: "Make sure your weight stays centered",
        lambda a: "Distribute your weight evenly on both feet",
    ],
    "back_bent": [
        lambda a: "Lift your chest up higher",
        lambda a: "Keep your back straight and tall",
        lambda a: "Maintain a neutral spine position",
    ],
    "hips_too_high": [
        lambda a: "Lower your hips down more",
        lambda a: "Drop your hips lower",
    ],
    "hips_too_low": [
        lambda a: "Bring your hips up higher",
        lambda a: "Lift your hips up as you stand",
    ],
}

# ── Longer encouragement phrases ──────────────────
ENCOURAGEMENT = {
    "early": [   # < 5 min
        "Good start, keep up that form",
        "Nice form, you are doing great",
        "Keep going, you are doing well",
        "Great work, maintain that intensity",
    ],
    "mid": [     # 5-20 min
        "Stay strong, you can do this",
        "Keep pushing, you are almost there",
        "Great job, excellent execution",
        "Maintain this pace throughout",
    ],
    "late": [    # > 20 min
        "Almost done, final reps coming up",
        "Final push, give it everything you have",
        "Finish strong, keep that form perfect",
        "Last stretch, you are doing amazing",
    ],
}

# ── Rep milestones with longer phrases ──────────────────
REP_MILESTONES = {
    5:  "Great job, you completed 5 repetitions",
    10: "Great job, you completed 10 repetitions",
    15: "Great job, you completed 15 repetitions",
    20: "Great job, you completed 20 repetitions",
    25: "Great job, you completed 25 repetitions",
    30: "Great job, you completed 30 repetitions",
}

# ── REMOVED: Rep comments to save memory ──────────────────────────────────────
# REP_COMMENTS = []  # Disabled to prevent memory overload

# ── MEMORY-OPTIMIZED constants ──────────────────────────────────────────────────
ERROR_COOLDOWN     = 8    # Increased to reduce spam - wait 8 seconds before repeating same error
ENCOURAGE_INTERVAL = 15   # Increased to reduce overall verbosity
ERROR_DEBOUNCE     = 2    # Error must persist for 2 frames before coaching

# ── Error priority (higher = more important) ──────────────────────────────────
ERROR_PRIORITY = {
    "back_bent": 10,          # Safety critical
    "knees_inward": 9,        # Injury prevention
    "depth_insufficient": 7,  # Form quality
    "asymmetry": 6,           # Balance
    "hips_too_high": 5,       # Form detail
    "hips_too_low": 4,        # Form detail
}


class CoachingEngine:

    def __init__(self, tts_engine, config: dict = None,
                 feedback_callback=None):
        self.tts    = tts_engine
        self.config = config or {}
        # Optional callback(msg_type: str, message: str) — used by web dashboard
        # to populate the feedback log displayed on the Analysis page.
        self._feedback_cb = feedback_callback

        self._error_cooldown         = self.config.get("error_cooldown_sec",         ERROR_COOLDOWN)
        self._encouragement_interval = self.config.get("encouragement_interval_sec", ENCOURAGE_INTERVAL)

        self._last_error_time:   Dict[str, float] = {}
        self._last_encouragement = time.time()
        self._last_rep_milestone = 0
        self._last_rep_comment   = 0
        self._total_feedbacks    = 0
        self._session_start      = time.time()
        self._pending            = False
        self._debug_counter      = 0
        self._phrase_idx:        Dict[str, int] = {}
        
        # Error debouncing - track error occurrences to filter flickering
        self._error_count:       Dict[str, int] = {}
        self._last_coached_error = None
        self._last_coached_time  = 0

        # No external AI — pure contextual logic
        self._ai_ready   = False
        self._ai_loading = False
        self._ai_pipe    = None

        print("🧠 CoachingEngine ready | Contextual rule-based (angle-aware)")
        print(f"   Error cooldown    : {self._error_cooldown}s (prevents spam)")
        print(f"   Encouragement     : {self._encouragement_interval}s")
        print(f"   Error debounce    : {ERROR_DEBOUNCE} frames (filters flickering)")

    def _elapsed_min(self) -> float:
        return (time.time() - self._session_start) / 60

    def _session_stage(self) -> str:
        e = self._elapsed_min()
        if e < 5:   return "early"
        elif e < 20: return "mid"
        else:        return "late"

    def _get_error_phrase(self, error: str, angles: Dict) -> str:
        options = CONTEXTUAL_FEEDBACK.get(
            error,
            [lambda a: f"Watch your {error.replace('_', ' ')}!"]
        )
        idx    = self._phrase_idx.get(error, 0)
        phrase = options[idx % len(options)](angles)
        self._phrase_idx[error] = idx + 1
        return phrase

    def _get_encouragement(self) -> str:
        stage = self._session_stage()
        pool  = ENCOURAGEMENT.get(stage, ENCOURAGEMENT["mid"])
        return random.choice(pool)

    def _can_speak_error(self, error: str) -> bool:
        return (time.time() - self._last_error_time.get(error, 0)) >= self._error_cooldown

    def _is_busy(self) -> bool:
        return self._pending or (self.tts and self.tts.is_speaking())

    def _speak(self, message: str):
        """Ultra-conservative TTS to prevent memory overload."""
        if self._pending or not message:
            return
            
        # Immediate skip if TTS queue has ANY messages (memory optimization)
        if self.tts and hasattr(self.tts, 'tts_queue'):
            if self.tts.tts_queue.qsize() > 0:  # Even 1 message = skip
                return
                
        # Skip if TTS memory check failed
        if self.tts and hasattr(self.tts, '_memory_check_failed'):
            if self.tts._memory_check_failed:
                return
        
        def _worker():
            self._pending = True
            print(f"🔊 Coach: {message}")
            # Only send if TTS is completely idle
            if self.tts and not self.tts.is_speaking():
                self.tts.speak(message, priority=False)
            self._total_feedbacks += 1
            self._pending = False
        threading.Thread(target=_worker, daemon=True).start()

    def process(self, exercise: str, errors: List[str],
                angles: Dict, rep_count: int):
        now = time.time()

        self._debug_counter += 1
        if self._debug_counter % 90 == 0:
            print(f"[COACH] errors={errors} busy={self._is_busy()} "
                  f"reps={rep_count} stage={self._session_stage()}")

        # ── Update error debounce counters ────────────────────────────────────
        # Increment count for current errors, decay for absent errors
        for error in list(self._error_count.keys()):
            if error in errors:
                self._error_count[error] = min(self._error_count[error] + 1, 5)
            else:
                self._error_count[error] = max(self._error_count[error] - 1, 0)
                if self._error_count[error] == 0:
                    del self._error_count[error]
        
        for error in errors:
            if error not in self._error_count:
                self._error_count[error] = 1

        # ── Priority 1: errors (with debouncing and prioritization) ───────────
        if errors and not self._is_busy():
            # Filter errors: only coach if error has persisted for ERROR_DEBOUNCE frames
            stable_errors = [e for e in errors if self._error_count.get(e, 0) >= ERROR_DEBOUNCE]
            
            if stable_errors:
                # Sort by priority (highest first)
                stable_errors.sort(key=lambda e: ERROR_PRIORITY.get(e, 0), reverse=True)
                
                # Only coach the HIGHEST priority error that passed cooldown
                for error in stable_errors:
                    if self._can_speak_error(error):
                        self._last_error_time[error] = now
                        self._last_coached_error = error
                        self._last_coached_time = now
                        phrase = self._get_error_phrase(error, angles)
                        self._speak(phrase)
                        return  # Only one error per cycle

        # ── Priority 2: encouragement timer ───────────────────────────────────
        if not errors and not self._is_busy():
            if (now - self._last_encouragement) >= self._encouragement_interval:
                self._last_encouragement = now
                self._speak(self._get_encouragement())

    def announce_rep(self, rep_count: int, exercise: str):
        """Announce only once per milestone (every 5 reps)."""
        # Only announce at milestones (every 5 reps)
        if rep_count > 0 and rep_count % 5 == 0 and rep_count != self._last_rep_milestone:
            # Skip if any TTS activity
            if self.tts and (self.tts.is_speaking() or self.tts.tts_queue.qsize() > 0):
                return
            # Skip if memory issues
            if hasattr(self.tts, '_memory_check_failed') and self.tts._memory_check_failed:
                return
            # Ultra-short milestone message
            msg = f"{rep_count} reps"
            self._speak(msg)
            self._last_rep_milestone = rep_count

    def speak_immediate(self, text: str):
        """Immediate TTS for critical messages."""
        if self.tts:
            print(f"🔊 Immediate: {text}")
            self.tts.speak(text, priority=True)

    def announce_session_end(self):
        """Session completion message."""
        msg = "Session complete"  # Ultra short
        if self.tts:
            self.tts.speak(msg, priority=True)

    def get_stats(self) -> Dict:
        return {
            "total_feedbacks": self._total_feedbacks,
            "session_minutes": round(self._elapsed_min(), 1),
            "local_ai_used":   False,
            "ollama_used":     False,
        }

    def close(self):
        stats = self.get_stats()
        print(f"   Feedbacks given  : {stats['total_feedbacks']}")
        print(f"   Session duration : {stats['session_minutes']} min")
        print(f"   AI used          : False (contextual rule-based)")


