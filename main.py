"""
MAIN.PY - FITNESS COACH V2 - With 30-Min Person Tracking
YOLOv8-pose + Face Recognition + Ollama Phi3 + TTS
Jetson Version — uses CoachingClient (HTTP) instead of CoachingEngine (local)
Date: 2025
"""

import cv2
import time
import yaml
import os
import sys

from camera_capture  import CameraCapture
from pose_estimator  import PoseEstimator
from biomechanics    import BiomechanicsAnalyzer, ExerciseType
from jetson_client.coaching_client import CoachingClient           # ← changed from CoachingEngine
from tts_engine      import TTSEngine
from person_tracker  import PersonTracker


# ── Constants ─────────────────────────────────────────────────────────────────
CONFIG_PATH      = "config/config.yaml"
SESSION_DURATION = 30 * 60  # 30 minutes in seconds

# Colors BGR
COLOR_GREEN  = (0, 255, 0)
COLOR_RED    = (0, 0, 255)
COLOR_ORANGE = (0, 165, 255)
COLOR_CYAN   = (255, 255, 0)
COLOR_WHITE  = (255, 255, 255)
COLOR_YELLOW = (0, 255, 255)
COLOR_DARK   = (30, 30, 30)
COLOR_PURPLE = (255, 0, 255)


# ── Config loader ─────────────────────────────────────────────────────────────
def load_config(path: str) -> dict:
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            cfg = yaml.safe_load(f)
        print(f"✅ Configuration chargée depuis {path}")
        return cfg
    print(f"⚠️  Config introuvable ({path}) — valeurs par défaut")
    return {
        'camera': {
            'width': 640, 'height': 480, 'fps': 30
        },
        'pose': {
            'min_detection_confidence': 0.5,
            'min_tracking_confidence':  0.5
        },
        'biomechanics': {
            'squat':  {
                'min_knee_angle': 85,
                'max_knee_angle': 160
            },
            'pushup': {
                'min_elbow_angle': 70,
                'max_elbow_angle': 160
            }
        }
    }


# ── HUD drawing ───────────────────────────────────────────────────────────────
def draw_hud(
    frame,
    analysis:  dict,
    exercise:  str,
    tracker_status: dict,
    fps:       float,
    detections: int
):
    h, w, _ = frame.shape

    angles    = analysis.get('angles', {})
    phase     = analysis.get('phase')
    errors    = analysis.get('errors', [])
    rep_count = analysis.get('rep_count', 0)

    # ── Top bar ───────────────────────────────────────────────────────────
    cv2.rectangle(frame, (0, 0), (w, 50), COLOR_DARK, -1)

    # Exercise name
    cv2.putText(frame, exercise.upper(),
                (10, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_YELLOW, 2)

    # Lock status
    if tracker_status['locked']:
        remaining = tracker_status['time_remaining']
        mins = int(remaining // 60)
        secs = int(remaining % 60)

        lock_text  = f"LOCKED | {mins:02d}:{secs:02d}"
        lock_color = COLOR_GREEN if remaining > 60 else COLOR_RED

        cv2.putText(frame, lock_text,
                    (w - 220, 32),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, lock_color, 2)
    else:
        cv2.putText(frame, "UNLOCKED",
                    (w - 180, 32),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, COLOR_ORANGE, 2)

    # Number of people detected
    cv2.putText(frame, f"People: {detections}",
                (w // 2 - 60, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_WHITE, 1)

    # ── Left panel — Angles ───────────────────────────────────────────────
    y = 75
    cv2.putText(frame, "ANGLES",
                (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_CYAN, 1)
    y += 22

    angle_map = {
        'avg_knee':  'Knee avg',
        'avg_elbow': 'Elbow avg',
        'left_hip':  'Hip L',
        'right_hip': 'Hip R',
        'back':      'Back',
    }
    for key, label in angle_map.items():
        if key in angles:
            cv2.putText(frame,
                        f"{label}: {angles[key]:.0f}°",
                        (10, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.48, COLOR_WHITE, 1)
            y += 20

    # ── Rep counter (big center bottom) ──────────────────────────────────
    cv2.putText(frame, str(rep_count),
                (w // 2 - 30, h - 50),
                cv2.FONT_HERSHEY_SIMPLEX, 2.5, COLOR_GREEN, 4)
    cv2.putText(frame, "REPS",
                (w // 2 - 20, h - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_GREEN, 1)

    # ── Phase indicator ───────────────────────────────────────────────────
    phase_name  = phase.value.upper() if phase else "IDLE"
    phase_color = (
        COLOR_GREEN
        if phase_name in ["TOP", "ASCENDING"]
        else COLOR_ORANGE
    )
    cv2.putText(frame, phase_name,
                (w - 160, h - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, phase_color, 2)

    # ── FPS ───────────────────────────────────────────────────────────────
    cv2.putText(frame, f"FPS: {fps:.0f}",
                (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_WHITE, 1)

    # ── Error banner ──────────────────────────────────────────────────────
    if errors:
        banner_y = h - 95
        cv2.rectangle(frame,
                      (0, banner_y - 20),
                      (w, banner_y + 5),
                      (0, 0, 180), -1)
        error_text = " | ".join(
            e.replace("_", " ").upper() for e in errors
        )
        cv2.putText(frame, f"! {error_text}",
                    (10, banner_y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_WHITE, 2)

    # ── Instructions (when unlocked) ──────────────────────────────────────
    if not tracker_status['locked']:
        instruction = "Press SPACE to lock onto a person | Press Q to quit"
        cv2.putText(frame, instruction,
                    (20, h - 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_YELLOW, 1)

    return frame


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("🏋️  FITNESS COACH V2 — Jetson Nano Edition")
    print("=" * 60)
    print("Controls:")
    print("  q      → Quit")
    print("  SPACE  → Lock onto person (30-min session)")
    print("  u      → Unlock current user")
    print("  r      → Reset rep counter")
    print("  1      → Switch to Squat")
    print("  2      → Switch to Pushup")
    print()

    # ── Load config ───────────────────────────────────────────────────────
    config = load_config(CONFIG_PATH)

    print("🔧 Initialisation des modules...")

    # ── Camera ────────────────────────────────────────────────────────────
    cam_cfg = config.get('camera', {})
    camera  = CameraCapture(
        width  = cam_cfg.get('width',  640),
        height = cam_cfg.get('height', 480),
        device = cam_cfg.get('device', 0)
    )
    if not camera.start():
        print("❌ Échec démarrage caméra")
        sys.exit(1)

    # ── Pose estimator ────────────────────────────────────────────────────
    pose_estimator = PoseEstimator(config.get('pose', {}))

    # ── Person tracker ────────────────────────────────────────────────────
    person_tracker = PersonTracker(config.get('tracking', {}))

    # ── Biomechanics ──────────────────────────────────────────────────────
    biomechanics = BiomechanicsAnalyzer(config.get('biomechanics', {}))

    # ── TTS ───────────────────────────────────────────────────────────────
    tts = TTSEngine(config.get('tts', {}))

    # ── Coaching client (HTTP → PC) ───────────────────────────────────────
    coach = CoachingClient(tts, config.get('coaching', {}))   # ← changed

    # ── Session init ──────────────────────────────────────────────────────
    current_exercise = ExerciseType.SQUAT
    frame_count      = 0
    fps_counter      = 0
    fps_timer        = time.time()
    current_fps      = 0.0

    tts.speak("Fitness Coach ready. Press space to lock onto a person.", priority=True)
    print("\n✅ System ready!\n")

    saved_detection_pc     = False
    saved_detection_jetson = False
    saved_pose             = False
    saved_repcounting      = False

    try:
        while True:
            ret, frame = camera.read()
            if not ret or frame is None:
                continue

            frame_count += 1
            fps_counter += 1

            # FPS calculation
            if time.time() - fps_timer >= 1.0:
                current_fps = fps_counter
                fps_counter = 0
                fps_timer   = time.time()

            # ── Person detection ──────────────────────────────────────────
            detections     = pose_estimator.detect_people(frame)
            num_detections = len(detections)

            # Get tracker status
            tracker_status = person_tracker.get_status()

            # ── Default empty analysis ────────────────────────────────────
            analysis = {
                'angles':    {},
                'phase':     None,
                'errors':    [],
                'rep_count': 0
            }

            pose_result      = None
            locked_detection = None

            # ── If locked, find and track locked person ───────────────────
            if tracker_status['locked']:
                locked_detection = person_tracker.find_locked_person(frame, detections)

                if locked_detection:
                    pose_result = pose_estimator.process(frame, locked_detection['bbox'])

                    if pose_result:
                        frame = pose_estimator.draw_landmarks(
                            frame, pose_result, color=COLOR_GREEN)

                        # ── One-time auto-save when skeleton is fully drawn ───
                        if not saved_pose:
                            visible_kp = sum(
                                1 for lm in pose_result['landmarks']
                                if lm['visibility'] > 0.5
                            )
                            if visible_kp >= 10:
                                cv2.imwrite("pose.png", frame)
                                saved_pose = True
                                print("📸 Saved pose.png")

                        landmarks = pose_result['landmarks']
                        if current_exercise == ExerciseType.SQUAT:
                            analysis = biomechanics.analyze_squat(landmarks)
                        elif current_exercise == ExerciseType.PUSHUP:
                            analysis = biomechanics.analyze_pushup(landmarks)

                        coach.process(
                            exercise  = current_exercise.value,
                            errors    = analysis['errors'],
                            angles    = analysis['angles'],
                            rep_count = analysis['rep_count']
                        )

                        coach.announce_rep(
                            analysis['rep_count'],
                            current_exercise.value
                        )
                else:
                    cv2.putText(frame, "LOCKED PERSON NOT FOUND",
                                (20, 100),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.7, COLOR_RED, 2)

            # ── If unlocked, show all detected people ─────────────────────
            else:
                for detection in detections:
                    x1, y1, x2, y2 = detection['bbox']
                    cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_ORANGE, 2)
                    cv2.putText(frame, "Press SPACE to lock",
                                (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_ORANGE, 1)

            # ── Draw HUD ──────────────────────────────────────────────────
            frame = draw_hud(
                frame, analysis,
                current_exercise.value,
                tracker_status,
                current_fps,
                num_detections
            )

            cv2.imshow("FITNESS COACH V2", frame)

            # ── One-time auto-save on first detection ─────────────────────
            if num_detections > 0 and not saved_detection_pc:
                cv2.imwrite("detection_pc.png", frame)
                saved_detection_pc = True
                print("📸 Saved detection_pc.png")

            # ── One-time auto-save when locked person is tracked ──────────
            if locked_detection is not None and not saved_detection_jetson:
                cv2.imwrite("detection_jetson.png", frame)
                saved_detection_jetson = True
                print("📸 Saved detection_jetson.png")

            # ── One-time auto-save on rep count ≥ 2 with errors ───────────
            if (not saved_repcounting
                    and analysis['rep_count'] >= 2
                    and len(analysis['errors']) > 0):
                cv2.imwrite("repcounting.png", frame)
                saved_repcounting = True
                print("📸 Saved repcounting.png")

            # ── Keyboard controls ─────────────────────────────────────────
            key = cv2.waitKey(1) & 0xFF

            if key == ord('q'):
                break

            elif key == ord(' '):
                if not tracker_status['locked'] and detections:
                    person_tracker.lock_person(frame, detections[0]['bbox'])
                    tts.speak(f"Locked! Starting {current_exercise.value} session.", priority=True)
                    biomechanics.reset()
                elif tracker_status['locked']:
                    tts.speak("Already locked to a user.", priority=True)
                else:
                    tts.speak("No person detected. Step into frame.", priority=True)

            elif key == ord('u'):
                if tracker_status['locked']:
                    person_tracker.unlock()
                    biomechanics.reset()
                    tts.speak("User unlocked. Ready for next session.", priority=True)

            elif key == ord('r'):
                biomechanics.reset()
                tts.speak("Counter reset.")

            elif key == ord('1'):
                current_exercise = ExerciseType.SQUAT
                biomechanics.set_exercise(ExerciseType.SQUAT)
                tts.speak("Switching to squat.")

            elif key == ord('2'):
                current_exercise = ExerciseType.PUSHUP
                biomechanics.set_exercise(ExerciseType.PUSHUP)
                tts.speak("Switching to push up.")

    except KeyboardInterrupt:
        print("\n⚠️  Interruption clavier")

    finally:
        print("\n🧹 Nettoyage...")
        camera.stop()
        pose_estimator.close()
        coach.close()
        tts.stop()
        cv2.destroyAllWindows()

        stats = coach.get_stats()
        print("\n📊 Résumé de session:")
        print(f"   Durée             : {stats['session_minutes']} min")
        print(f"   Feedbacks AI      : {stats['total_feedbacks']}")
        print(f"   PC Server utilisé : "
              f"{'Oui' if stats['server_used'] else 'Non (fallback)'}")  # ← changed
        print(f"   Frames totales    : {frame_count}")
        print("\n✅ À bientôt !")


if __name__ == "__main__":
    main()