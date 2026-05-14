"""
SESSION_TRACKER.PY - Progress Tracking + AI Summary (Option 2 & 3)
Saves every session to JSON, generates smart post-session summary,
tracks progress over time and compares sessions.
"""

import json
import os
import time
from datetime import datetime
from typing import List, Dict


SESSIONS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sessions.json')


# ── Session Storage ────────────────────────────────────────────────────────────

def load_sessions() -> List[Dict]:
    try:
        if os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'r') as f:
                return json.load(f)
    except Exception:
        pass
    return []


def save_session(session: Dict):
    sessions = load_sessions()
    sessions.append(session)
    # Keep last 30 sessions
    if len(sessions) > 30:
        sessions = sessions[-30:]
    try:
        with open(SESSIONS_FILE, 'w') as f:
            json.dump(sessions, f, indent=2)
        print(f"💾 Session saved ({len(sessions)} total)")
    except Exception as e:
        print(f"⚠️  Could not save session: {e}")


# ── AI Summary Generator (Option 2) ───────────────────────────────────────────

def generate_summary(session: Dict) -> str:
    """
    Generate a smart post-session summary from collected stats.
    Rule-based but sounds like AI coaching intelligence.
    """
    exercise    = session.get('exercise', 'squat')
    rep_count   = session.get('rep_count', 0)
    duration    = session.get('duration_secs', 0)
    errors      = session.get('error_counts', {})
    avg_angles  = session.get('avg_angles', {})
    prev        = session.get('prev_session', None)

    lines = []
    lines.append(f"=== SESSION SUMMARY ===")
    lines.append(f"Exercise : {exercise.upper()}")
    lines.append(f"Reps     : {rep_count}")
    lines.append(f"Duration : {duration // 60}m {duration % 60}s")
    lines.append("")

    # ── Performance rating ─────────────────────────────────────────────────────
    if rep_count == 0:
        lines.append("⚠️  No reps detected this session.")
        lines.append("   Make sure your full body is visible to the camera.")
        return "\n".join(lines)

    mins = max(duration / 60, 1)
    rate = rep_count / mins
    if rate >= 15:
        lines.append("🔥 Excellent pace! High intensity session.")
    elif rate >= 10:
        lines.append("✅ Good pace. Solid workout.")
    elif rate >= 5:
        lines.append("👍 Moderate pace. Focus on consistency.")
    else:
        lines.append("🐢 Slow pace. Try to increase tempo.")

    # ── Form analysis ──────────────────────────────────────────────────────────
    lines.append("")
    lines.append("📐 Form Analysis:")

    if exercise == 'squat':
        avg_knee = avg_angles.get('avg_knee', 0)
        if avg_knee > 0:
            if avg_knee < 100:
                lines.append(f"  ✅ Great squat depth! Avg knee angle: {avg_knee:.0f}°")
            elif avg_knee < 120:
                lines.append(f"  👍 Decent depth. Avg knee angle: {avg_knee:.0f}°")
            else:
                lines.append(f"  ⚠️  Shallow squats. Avg knee: {avg_knee:.0f}° — aim for <110°")

        avg_hip = avg_angles.get('avg_hip', 0)
        if avg_hip > 0:
            if avg_hip < 80:
                lines.append(f"  ✅ Good hip hinge. Avg hip angle: {avg_hip:.0f}°")
            else:
                lines.append(f"  ⚠️  Insufficient hip hinge: {avg_hip:.0f}° — lean forward slightly")

    elif exercise == 'pushup':
        avg_elbow = avg_angles.get('avg_elbow', 0)
        if avg_elbow > 0:
            if avg_elbow < 90:
                lines.append(f"  ✅ Full range of motion! Avg elbow: {avg_elbow:.0f}°")
            else:
                lines.append(f"  ⚠️  Partial range. Avg elbow: {avg_elbow:.0f}° — go deeper")

    # ── Error breakdown ────────────────────────────────────────────────────────
    total_errors = sum(errors.values())
    if total_errors > 0:
        lines.append("")
        lines.append("⚠️  Form Errors Detected:")
        error_labels = {
            'knees_inward':        'Knees caving inward',
            'depth_insufficient':  'Insufficient squat depth',
            'asymmetry':           'Left/right asymmetry',
            'back_bent':           'Back not straight',
            'forward_lean':        'Excessive forward lean',
        }
        for err, count in sorted(errors.items(), key=lambda x: -x[1]):
            label = error_labels.get(err, err.replace('_', ' ').title())
            pct   = int(count / rep_count * 100) if rep_count > 0 else 0
            icon  = "🔴" if pct > 50 else "🟡" if pct > 25 else "🟢"
            lines.append(f"  {icon} {label}: {count}x ({pct}% of reps)")

        # Top correction tip
        top_error = max(errors, key=errors.get)
        tips = {
            'knees_inward':       'Tip: Push knees outward over your toes. Widen stance slightly.',
            'depth_insufficient': 'Tip: Sit back and down further. Aim to break parallel.',
            'asymmetry':          'Tip: Focus on equal weight distribution left and right.',
            'back_bent':          'Tip: Keep chest up and core tight throughout the movement.',
            'forward_lean':       'Tip: Keep torso more upright. Raise your chest.',
        }
        tip = tips.get(top_error, '')
        if tip:
            lines.append("")
            lines.append(f"💡 {tip}")
    else:
        lines.append("")
        lines.append("✅ Perfect form throughout! No errors detected.")

    # ── Progress comparison (Option 3) ────────────────────────────────────────
    if prev:
        lines.append("")
        lines.append("📈 Progress vs Last Session:")
        prev_reps = prev.get('rep_count', 0)
        diff      = rep_count - prev_reps
        if diff > 0:
            lines.append(f"  🆙 +{diff} more reps than last session ({prev_reps} → {rep_count})")
        elif diff < 0:
            lines.append(f"  📉 {abs(diff)} fewer reps than last session ({prev_reps} → {rep_count})")
        else:
            lines.append(f"  ➡️  Same rep count as last session ({rep_count})")

        # Angle improvement
        if exercise == 'squat':
            prev_knee = prev.get('avg_angles', {}).get('avg_knee', 0)
            curr_knee = avg_angles.get('avg_knee', 0)
            if prev_knee > 0 and curr_knee > 0:
                knee_diff = prev_knee - curr_knee  # lower = better depth
                if knee_diff > 3:
                    lines.append(f"  ✅ Squat depth improved by {knee_diff:.0f}° since last session!")
                elif knee_diff < -3:
                    lines.append(f"  ⚠️  Squat depth decreased by {abs(knee_diff):.0f}° — focus on depth")

        # Error improvement
        prev_errors = sum(prev.get('error_counts', {}).values())
        if total_errors < prev_errors and prev_errors > 0:
            lines.append(f"  ✅ Form improved! Fewer errors ({prev_errors} → {total_errors})")
        elif total_errors > prev_errors and prev_errors > 0:
            lines.append(f"  ⚠️  More form errors than last session ({prev_errors} → {total_errors})")

    # ── Final motivation ───────────────────────────────────────────────────────
    lines.append("")
    if rep_count >= 20:
        lines.append("🏆 Outstanding session! Keep it up!")
    elif rep_count >= 10:
        lines.append("💪 Great work! You're building strength.")
    else:
        lines.append("🎯 Good start! Aim for more reps next session.")

    return "\n".join(lines)


# ── SessionTracker class ───────────────────────────────────────────────────────

class SessionTracker:
    """
    Collects per-frame stats during a session.
    Call finish() at end to get summary + save to disk.
    """

    def __init__(self, exercise: str = 'squat'):
        self.exercise     = exercise
        self.start_time   = time.time()
        self.rep_count    = 0
        self.error_counts = {}
        self.angle_samples = []   # list of angle dicts per frame
        self.frames       = 0
        self.user_id      = ""

    def update(self, rep_count: int, errors: List[str], angles: Dict):
        self.rep_count = rep_count
        self.frames   += 1

        for err in errors:
            self.error_counts[err] = self.error_counts.get(err, 0) + 1

        if angles:
            self.angle_samples.append(angles.copy())
            # Keep memory small
            if len(self.angle_samples) > 500:
                self.angle_samples = self.angle_samples[-500:]

    def finish(self) -> Dict:
        """End session, generate summary, save to file."""
        duration = int(time.time() - self.start_time)

        # Average angles over session
        avg_angles = {}
        if self.angle_samples:
            keys = self.angle_samples[0].keys()
            for k in keys:
                vals = [s[k] for s in self.angle_samples if k in s and isinstance(s[k], (int, float))]
                if vals:
                    avg_angles[k] = round(sum(vals) / len(vals), 1)

        # Find previous session for same exercise
        prev = None
        sessions = load_sessions()
        for s in reversed(sessions):
            if s.get('exercise') == self.exercise:
                prev = s
                break

        session = {
            'user_id':       self.user_id,
            'date':          datetime.now().strftime('%Y-%m-%d %H:%M'),
            'exercise':      self.exercise,
            'rep_count':     self.rep_count,
            'duration_secs': duration,
            'error_counts':  self.error_counts,
            'avg_angles':    avg_angles,
            'prev_session':  prev,
        }

        summary = generate_summary(session)
        session['summary'] = summary

        # Save (without embedding prev recursively)
        to_save = session.copy()
        to_save.pop('prev_session', None)
        save_session(to_save)

        return session
