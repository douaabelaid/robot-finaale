"""
COACHING_ENGINE.PY
Smart rule-based coach — contextual, angle-aware, varied.
Sounds like AI, zero hallucination, instant response.
"""

import time
import random
import threading
from typing import Dict, List, Optional

<<<<<<< HEAD
# ── Contextual feedback: uses actual angle values ─────────────────────────────
# Each entry is a lambda(angles) -> string
CONTEXTUAL_FEEDBACK = {
    "knees_inward": [
        lambda a: f"Knees caving in! Push them out over your toes.",
        lambda a: f"Drive your knees outward — activate your glutes!",
        lambda a: f"Spread the floor with your feet, knees wide!",
        lambda a: f"Knee alignment off — push them out now!",
    ],
    "depth_insufficient": [
        lambda a: f"Only {a.get('avg_knee',0):.0f} degrees — go deeper, hit parallel!",
        lambda a: f"Squat lower! You need under 110 degrees at the knee.",
        lambda a: f"More depth! Hips below knees for a full rep.",
        lambda a: f"Knee angle is {a.get('avg_knee',0):.0f}° — push down further!",
    ],
    "asymmetry": [
        lambda a: f"Left and right are uneven — stay balanced!",
        lambda a: f"Weight not centered — distribute evenly on both feet.",
        lambda a: f"One side stronger, compensate and stay symmetric!",
        lambda a: f"Asymmetry detected — focus on even engagement.",
    ],
    "back_bent": [
        lambda a: f"Back rounding! Chest up, brace your core.",
        lambda a: f"Spine neutral — do not round your lower back!",
        lambda a: f"Torso leaning too far — keep your chest proud.",
        lambda a: f"Tighten your core and straighten that back!",
    ],
    "hips_too_high": [
        lambda a: f"Hips too high — drop them for a straight plank line.",
        lambda a: f"Lower your hips! Your body should be a straight line.",
    ],
    "hips_too_low": [
        lambda a: f"Hips sagging — squeeze your glutes and lift them up!",
        lambda a: f"Raise your hips! Keep a straight line shoulder to heel.",
    ],
}

# ── Progress-aware encouragement ──────────────────────────────────────────────
ENCOURAGEMENT = {
    "early": [   # < 5 min
        "Good start! Keep that energy up!",
        "Nice form! Stay focused and breathe.",
        "You are warming up well — keep moving!",
        "Great beginning — build that momentum!",
    ],
    "mid": [     # 5-20 min
        "Halfway there — stay strong!",
        "Excellent effort! Keep pushing!",
        "You are doing amazing — do not stop now!",
        "Strong reps! Maintain that pace!",
        "Looking good — keep that form tight!",
    ],
    "late": [    # > 20 min
        "Almost done — give it everything!",
        "Final push — leave nothing behind!",
        "You are a machine! Finish strong!",
        "Last stretch — maximum effort now!",
    ],
}

# ── Rep milestone messages ────────────────────────────────────────────────────
REP_MILESTONES = {
    5:  "5 reps! Solid start!",
    10: "10 reps! Great work!",
    15: "15 reps! You are on fire!",
    20: "20 reps! Incredible effort!",
    25: "25 reps! Beast mode activated!",
    30: "30 reps! Absolute champion!",
    40: "40 reps! Unstoppable!",
    50: "50 reps! Legendary performance!",
}

# ── Rep-count aware comments (fires every N reps) ─────────────────────────────
REP_COMMENTS = [
    (3,  "Keep that rhythm going!"),
    (7,  "Solid reps — stay consistent!"),
    (12, "Great endurance — keep it up!"),
    (18, "You are building real strength!"),
]

ERROR_COOLDOWN     = 25   # seconds between same error feedback
ENCOURAGE_INTERVAL = 40   # seconds between encouragements
=======
# ── Contextual feedback: ULTRA-SIMPLIFIED for memory optimization ────────────
# Each entry is a lambda(angles) -> string
CONTEXTUAL_FEEDBACK = {
    "knees_inward": [
        lambda a: "Knees out",  # Ultra short
        lambda a: "Push knees wide",
        lambda a: "Knees outward",
    ],
    "depth_insufficient": [
        lambda a: "Go deeper",  # Ultra short
        lambda a: "More depth",
        lambda a: "Lower down",
    ],
    "asymmetry": [
        lambda a: "Stay balanced",  # Ultra short
        lambda a: "Center weight",
        lambda a: "Even weight",
    ],
    "back_bent": [
        lambda a: "Chest up",  # Ultra short
        lambda a: "Straight back",
        lambda a: "Spine neutral",
    ],
    "hips_too_high": [
        lambda a: "Hips down",
        lambda a: "Lower hips",
    ],
    "hips_too_low": [
        lambda a: "Hips up",
        lambda a: "Lift hips",
    ],
}

# ── ULTRA-SIMPLIFIED encouragement for memory optimization ──────────────────
ENCOURAGEMENT = {
    "early": [   # < 5 min
        "Good start",
        "Nice form",
        "Keep going",
        "Great work",
    ],
    "mid": [     # 5-20 min
        "Stay strong",
        "Keep pushing",
        "Great job",
        "Maintain pace",
    ],
    "late": [    # > 20 min
        "Almost done",
        "Final push",
        "Finish strong",
        "Last stretch",
    ],
}

# ── ULTRA-SIMPLIFIED rep milestones for memory optimization ──────────────────
REP_MILESTONES = {
    5:  "5 reps",  # Ultra short
    10: "10 reps",
    15: "15 reps",
    20: "20 reps",
    25: "25 reps",
    30: "30 reps",
}

# ── REMOVED: Rep comments to save memory ──────────────────────────────────────
# REP_COMMENTS = []  # Disabled to prevent memory overload

# ── MEMORY-OPTIMIZED constants ──────────────────────────────────────────────────
ERROR_COOLDOWN     = 5    # Lowered for more frequent feedback
ENCOURAGE_INTERVAL = 10   # Lowered for more frequent encouragement
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58


class CoachingEngine:

<<<<<<< HEAD
    def __init__(self, tts_engine, config: dict = None):
        self.tts    = tts_engine
        self.config = config or {}
=======
    def __init__(self, tts_engine, config: dict = None,
                 feedback_callback=None):
        self.tts    = tts_engine
        self.config = config or {}
        # Optional callback(msg_type: str, message: str) — used by web dashboard
        # to populate the feedback log displayed on the Analysis page.
        self._feedback_cb = feedback_callback
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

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

        # No external AI — pure contextual logic
        self._ai_ready   = False
        self._ai_loading = False
        self._ai_pipe    = None

        print("🧠 CoachingEngine ready | Contextual rule-based (angle-aware)")
<<<<<<< HEAD
        print(f"   Error cooldown    : {self._error_cooldown}s")
        print(f"   Encouragement     : {self._encouragement_interval}s")
=======
        print(f"   Error cooldown    : {self._error_cooldown}s (MEMORY OPTIMIZED)")
        print(f"   Encouragement     : {self._encouragement_interval}s (MEMORY OPTIMIZED)")
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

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
<<<<<<< HEAD
        return self._pending or self.tts.is_speaking()

    def _speak(self, message: str):
        def _worker():
            self._pending = True
            print(f"🔊 Coach: {message}")
            self.tts.speak(message)
=======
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
            
            # Ultra-short message (20 chars max)
            short_msg = message[:20]
            print(f"🔊 Coach: {short_msg}")
            
            # Only send if TTS is completely idle
            if self.tts and not self.tts.is_speaking():
                self.tts.speak(short_msg, priority=False)
            
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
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

        # ── Priority 1: errors ────────────────────────────────────────────────
        if errors and not self._is_busy():
            for error in errors:
                if self._can_speak_error(error):
                    self._last_error_time[error] = now
                    phrase = self._get_error_phrase(error, angles)
                    self._speak(phrase)
                    return

        # ── Priority 2: encouragement timer ───────────────────────────────────
        if not errors and not self._is_busy():
            if (now - self._last_encouragement) >= self._encouragement_interval:
                self._last_encouragement = now
                self._speak(self._get_encouragement())

    def announce_rep(self, rep_count: int, exercise: str):
<<<<<<< HEAD
        # Milestone announcements
        if rep_count in REP_MILESTONES and rep_count != self._last_rep_milestone:
            if not self.tts.is_speaking():
                self._last_rep_milestone = rep_count
                self._speak(REP_MILESTONES[rep_count])
                return
        # Periodic rep comments
        for interval, msg in REP_COMMENTS:
            if rep_count > 0 and rep_count % interval == 0 and rep_count != self._last_rep_comment:
                if not self.tts.is_speaking():
                    self._last_rep_comment = rep_count
                    self._speak(msg)
                    return

    def speak_immediate(self, text: str):
        print(f"🔊 Immediate: {text}")
        self.tts.speak(text, priority=True)

    def announce_session_end(self):
        mins = round(self._elapsed_min(), 1)
        msg  = f"Session complete! {mins} minutes of great work!"
        self.tts.speak(msg, priority=True)
=======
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
        if self.tts and len(text) < 30:  # Limit length
            print(f"🔊 Immediate: {text}")
            self.tts.speak(text[:20], priority=True)  # Truncate to 20 chars

    def announce_session_end(self):
        """Session completion message."""
        msg = "Session complete"  # Ultra short
        if self.tts:
            self.tts.speak(msg, priority=True)
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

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
<<<<<<< HEAD
=======

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
