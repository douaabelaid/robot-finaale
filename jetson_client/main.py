"""
MAIN.PY - FITNESS COACH V2 - Jetson Client
Streams video to PC via MJPEG + sends coaching requests via HTTP
Includes LCD display + Bluetooth audio + Web dashboard + systemd autostart support
Date: 2025
"""

import cv2
import time
import yaml
import os
import sys
import socket
import threading
import struct

# ── COCO-17 part names (indices 0-16) ─────────────────────────────────────────
_COCO_PARTS = [
    'nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear',
    'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
    'left_wrist', 'right_wrist', 'left_hip', 'right_hip',
    'left_knee', 'right_knee', 'left_ankle', 'right_ankle',
]

def _check_full_body(keypoints, conf_threshold: float = 0.3):
    """
    Returns (is_full_body, missing_parts, guidance_message).
    keypoints: list of 17 dicts {'x': float, 'y': float, 'visibility': float}
    """
    if not keypoints or len(keypoints) < 17:
        return False, ['body'], "Step into frame so I can see your full body"

    missing = []
    for i, kp in enumerate(keypoints):
        vis = kp.get('visibility', 0.0) if isinstance(kp, dict) else 0.0
        x   = kp.get('x', 0.0)         if isinstance(kp, dict) else 0.0
        y   = kp.get('y', 0.0)         if isinstance(kp, dict) else 0.0
        if vis < conf_threshold or x <= 0 or y <= 0:
            missing.append(_COCO_PARTS[i])

    if not missing:
        return True, [], ''

    # Derive guidance from which parts are missing
    upper = {'nose', 'left_eye', 'right_eye', 'left_ear', 'right_ear',
             'left_shoulder', 'right_shoulder'}
    lower = {'left_ankle', 'right_ankle', 'left_knee', 'right_knee'}
    left  = {'left_wrist', 'left_ankle', 'left_knee', 'left_shoulder', 'left_elbow', 'left_hip'}
    right = {'right_wrist', 'right_ankle', 'right_knee', 'right_shoulder', 'right_elbow', 'right_hip'}

    missing_set = set(missing)
    if missing_set & upper:
        guidance = "Step back – I can't see your head and shoulders"
    elif missing_set & lower:
        guidance = "Step back – show your full legs"
    elif missing_set <= left:
        guidance = "Move right a little"
    elif missing_set <= right:
        guidance = "Move left a little"
    elif len(missing) > 4:
        guidance = "Step back and centre yourself in the frame"
    else:
        guidance = "Please show your full body"

    return False, missing, guidance

# ── Path setup (works whether launched from jetson_client/ or repo root) ──────
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))   # repo root
sys.path.insert(0, _HERE)                    # jetson_client/

# ── Optional web interface ─────────────────────────────────────────────────────
try:
    from web_interface import WebInterface, AppState, get_local_ip
    _WEB_AVAILABLE = True
except ImportError:
    _WEB_AVAILABLE = False

from camera_capture  import CameraCapture
from pose_estimator  import PoseEstimator
from biomechanics    import BiomechanicsAnalyzer, ExerciseType
from coaching_client import CoachingClient
from tts_engine      import TTSEngine
from person_tracker  import PersonTracker

try:
    from lcd_display import LCDDisplay
    _LCD_AVAILABLE = True
except ImportError:
    _LCD_AVAILABLE = False

try:
    from bluetooth_audio import BluetoothAudio
    _BT_AVAILABLE = True
except ImportError:
    _BT_AVAILABLE = False


# ── Constants ──────────────────────────────────────────────────────────────────
CONFIG_PATH      = os.path.join(os.path.dirname(_HERE), "config", "config.yaml")
SESSION_DURATION = 30 * 60

# Colors BGR
COLOR_GREEN  = (0, 255, 0)
COLOR_RED    = (0, 0, 255)
COLOR_ORANGE = (0, 165, 255)
COLOR_CYAN   = (255, 255, 0)
COLOR_WHITE  = (255, 255, 255)
COLOR_YELLOW = (0, 255, 255)
COLOR_DARK   = (30, 30, 30)
COLOR_PURPLE = (255, 0, 255)

# Streaming config (Jetson → PC for pc_viewer.py)
PC_IP          = "192.168.1.14"
STREAM_PORT    = 5001
STREAM_QUALITY = 60  # JPEG quality (0-100)


# ── Video Streamer (Jetson → PC TCP) ─────────────────────────────────────────
class VideoStreamer:
    """Streams annotated frames to pc_viewer.py via TCP socket (MJPEG)."""

    def __init__(self, host: str, port: int):
        self.host       = host
        self.port       = port
        self.sock       = None
        self.conn       = None
        self.running    = False
        self._thread    = None
        self._frame     = None
        self._lock      = threading.Lock()
        self._connected = False

    def start(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(('0.0.0.0', self.port))
            self.sock.listen(1)
            self.sock.settimeout(5)
            self.running = True
            self._thread = threading.Thread(target=self._accept_loop, daemon=True)
            self._thread.start()
            print(f"📡 Video stream server started on port {self.port}")
            print(f"   Waiting for PC ({self.host}) to connect…")
        except Exception as e:
            print(f"⚠️  VideoStreamer start error: {e}")

    def _accept_loop(self):
        while self.running:
            try:
                conn, addr = self.sock.accept()
                self._connected = True
                self.conn = conn
                print(f"✅ PC connected from {addr}")
                self._send_loop()
            except socket.timeout:
                pass
            except Exception as e:
                if self.running:
                    print(f"⚠️  Streamer accept error: {e}")
                self._connected = False
                time.sleep(1)

    def _send_loop(self):
        while self.running and self.conn:
            with self._lock:
                frame = self._frame
            if frame is None:
                time.sleep(0.01)
                continue
            try:
                data = frame.tobytes()
                size = len(data)
                self.conn.sendall(struct.pack('>I', size) + data)
            except Exception:
                self._connected = False
                self.conn = None
                break

    def send_frame(self, frame):
        """Non-blocking: just store the latest frame for the sender thread."""
        if not self._connected:
            return
        encoded = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])[1]
        with self._lock:
            self._frame = encoded

    def stop(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass


# ── Config loader ─────────────────────────────────────────────────��────────────
def load_config(path: str) -> dict:
    try:
        with open(path, 'r') as f:
            cfg = yaml.safe_load(f) or {}
        print(f"✅ Config loaded: {path}")
        return cfg
    except FileNotFoundError:
        print(f"⚠️  Config not found at {path}, using defaults.")
        return {}
    except Exception as e:
        print(f"⚠️  Config load error: {e}")
        return {}


# ── Overlay drawing ────────────────────────────────────────────────────────────
def draw_overlay(frame, exercise: str, phase: str, rep_count: int,
                 fps: float, locked: bool, errors: list, angles: dict):
    h, w = frame.shape[:2]

    # Top bar
    cv2.rectangle(frame, (0, 0), (w, 40), COLOR_DARK, -1)
    cv2.putText(frame, f"{exercise.upper()}  |  {phase.upper()}",
                (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_WHITE, 2)
    cv2.putText(frame, f"REPS: {rep_count}",
                (w - 130, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_GREEN, 2)

    # FPS
    cv2.putText(frame, f"{fps:.0f} FPS",
                (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_CYAN, 1)

    # Lock indicator
    lock_txt   = "🔒 LOCKED" if locked else "🔓 searching"
    lock_color = COLOR_GREEN if locked else COLOR_ORANGE
    cv2.putText(frame, lock_txt, (w - 140, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, lock_color, 1)

    # Errors
    for i, err in enumerate(errors[:3]):
        cv2.putText(frame, f"⚠ {err.replace('_',' ')}",
                    (10, 60 + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_RED, 1)

    # Angles (bottom-left)
    y = h - 80
    for k, v in list(angles.items())[:4]:
        if isinstance(v, (int, float)):
            cv2.putText(frame, f"{k}: {v:.0f}°",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_YELLOW, 1)
            y += 16

    return frame


# ── Handle web-UI commands ─────────────────────────────────────────────────────
def handle_web_commands(app_state, coach, bio, tracker,
                        current_exercise_ref: list):
    """Drain commands queued by the web dashboard. Call once per frame."""
    while True:
        cmd = app_state.pop_command()
        if cmd is None:
            break
        action = cmd.get('cmd', '')
        if action == 'lock':
            tracker.force_lock()
        elif action == 'unlock':
            tracker.unlock()
        elif action == 'reset_reps':
            bio.reset_reps()
        elif action == 'set_exercise':
            ex = cmd.get('exercise', 'squat')
            current_exercise_ref[0] = (
                ExerciseType.SQUAT   if ex == 'squat'  else
                ExerciseType.PUSHUP  if ex == 'pushup' else
                current_exercise_ref[0]
            )
            bio.set_exercise(current_exercise_ref[0])


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("🏋️  FITNESS COACH V2 – Jetson Client")
    print("=" * 60)
    print("Controls (SSH keyboard):")
    print("  q / ESC → Quit")
    print("  SPACE   → Lock onto person")
    print("  u       → Unlock")
    print("  r       → Reset reps")
    print("  1       → Squat")
    print("  2       → Push-up")
    print()

    config = load_config(CONFIG_PATH)

    # ── AppState & Web interface ───────────────────────────────────────────────
    app_state = AppState() if _WEB_AVAILABLE else None
    web       = None
    web_url   = None
    web_cfg   = config.get('web', {})

    if _WEB_AVAILABLE and web_cfg.get('enabled', True):
        _srv        = config.get('server', {})
        pc_srv_url  = f"http://{_srv.get('pc_url','127.0.0.1')}:{_srv.get('port',5000)}"
        web         = WebInterface(app_state, port=web_cfg.get('port', 8080))
        web_url     = web.start()

    # ── LCD Display ────────────────────────────────────────────────────────────
    lcd = None
    if _LCD_AVAILABLE and config.get('lcd', {}).get('enabled', True):
        lcd_cfg = dict(config.get('lcd', {}))
        if 'bus' in lcd_cfg and 'i2c_bus' not in lcd_cfg:
            lcd_cfg['i2c_bus'] = lcd_cfg.pop('bus')
        try:
            lcd = LCDDisplay(lcd_cfg)
            lcd.show("FitnessCoach V2", "Starting…")
        except Exception as e:
            print(f"⚠️  LCD init error: {e}")
            lcd = None

    if lcd and web_url:
        lcd.show("📱 Dashboard", get_local_ip()[:16])
        time.sleep(3)

    # ── Bluetooth audio ────────────────────────────────────────────────────────
    bt_audio = None
    if _BT_AVAILABLE and config.get('bluetooth', {}).get('enabled', True):
        bt_cfg = config.get('bluetooth', {})
        try:
            bt_audio = BluetoothAudio(bt_cfg)
            bt_audio.connect()
        except Exception as e:
            print(f"⚠️  Bluetooth init error: {e}")

    # ── Camera ────────────────────────────────────────────────────────────────
    cam_cfg = config.get('camera', {})
    camera  = CameraCapture(cam_cfg)
    camera.start()

    # ── Pose / Bio / Coach / TTS ───────────────────────────────────────────────
    pose_cfg = config.get('pose', {})
    pose     = PoseEstimator(pose_cfg)

    bio_cfg  = config.get('biomechanics', {})
    bio      = BiomechanicsAnalyzer(bio_cfg)

    _srv     = config.get('server', {})
    pc_url   = f"http://{_srv.get('pc_url','127.0.0.1')}:{_srv.get('port',5000)}"
    coach    = CoachingClient(pc_url)

    tts_cfg  = config.get('tts', {})
    tts      = TTSEngine(tts_cfg)

    tracker  = PersonTracker()

    # ── TCP video streamer (Jetson → pc_viewer.py) ────────────────────────────
    streamer = VideoStreamer(PC_IP, STREAM_PORT)
    streamer.start()

    # ── Session setup ─────────────────────────────────────────────────────────
    current_exercise_ref = [ExerciseType.SQUAT]
    bio.set_exercise(ExerciseType.SQUAT)

    frame_count  = 0
    fps_counter  = 0
    fps_timer    = time.time()
    current_fps  = 0.0
    session_start = time.time()
    session_dur  = config.get('session', {}).get('duration_minutes', 30) * 60

    tts.speak("Fitness Coach ready. Scan QR code on your phone.", priority=True)
    if lcd:
        lcd.show("Scan QR code", "to open dashboard")

    print("\n▶  Running – press q to quit\n")

    # ── Main loop ─────────────────────────────────────────────────────────────
    try:
        while True:
            # Session timeout
            if time.time() - session_start >= session_dur:
                print("⏰ Session duration reached.")
                break

            ret, frame = camera.read()
            if not ret or frame is None:
                time.sleep(0.05)
                continue

            frame_count += 1
            fps_counter += 1
            now = time.time()
            if now - fps_timer >= 1.0:
                current_fps = fps_counter / (now - fps_timer)
                fps_counter = 0
                fps_timer   = now

            # ── Pose estimation ────────────────────────────────���──────────────
            keypoints, bbox = pose.estimate(frame)
            locked = tracker.update(bbox)

            angles = {}
            phase  = 'idle'
            errors = []

            if locked and keypoints is not None:
                angles, phase, errors, reps = bio.update(
                    keypoints, current_exercise_ref[0]
                )

                # Coaching feedback
                if errors:
                    msg = coach.request_correction(
                        exercise=current_exercise_ref[0].value,
                        error=errors[0],
                        angles=angles,
                        rep_count=reps,
                    )
                    if msg:
                        tts.speak(msg)
                        if app_state:
                            app_state.log_feedback('correction', msg)

            # ── Update AppState ───────────────────────────────────────────────
            if app_state:
                app_state.update(
                    rep_count = bio.rep_count,
                    exercise  = current_exercise_ref[0].value,
                    phase     = phase,
                    errors    = errors,
                    angles    = angles,
                    fps       = current_fps,
                    locked    = locked,
                )

            # ── Handle commands from web UI ───────────────────────────────────
            if app_state:
                handle_web_commands(app_state, coach, bio, tracker,
                                    current_exercise_ref)

            # ── Draw overlay ──────────────────────────────────────────────────
            frame = draw_overlay(
                frame,
                exercise  = current_exercise_ref[0].value,
                phase     = phase,
                rep_count = bio.rep_count,
                fps       = current_fps,
                locked    = locked,
                errors    = errors,
                angles    = angles,
            )

            # ── Push JPEG to web dashboard ────────────────────────────────────
            if web and app_state:
                ok, buf = cv2.imencode(
                    '.jpg', frame,
                    [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY]
                )
                if ok:
                    web.push_frame(buf.tobytes())

            # ── Stream to PC viewer ────────────────────────────────────────────
            streamer.send_frame(frame)

            # ── LCD periodic update ───────────────────────────────────────────
            if lcd and frame_count % 30 == 0:
                lcd.show(
                    f"{current_exercise_ref[0].value.upper()} {bio.rep_count} reps",
                    f"{current_fps:.0f}fps {'LOCKED' if locked else 'searching'}"
                )

            # ── Keyboard (local display / SSH) ────────────────────────────────
            key = cv2.waitKey(1) & 0xFF
            if key in (ord('q'), 27):       # q or ESC
                break
            elif key == ord(' '):
                tracker.force_lock()
            elif key == ord('u'):
                tracker.unlock()
            elif key == ord('r'):
                bio.reset_reps()
            elif key == ord('1'):
                current_exercise_ref[0] = ExerciseType.SQUAT
                bio.set_exercise(ExerciseType.SQUAT)
            elif key == ord('2'):
                current_exercise_ref[0] = ExerciseType.PUSHUP
                bio.set_exercise(ExerciseType.PUSHUP)

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user.")
    finally:
        print("\n🛑 Shutting down…")
        camera.stop()
        streamer.stop()
        tts.stop()
        if lcd:
            try:
                lcd.clear()
            except Exception:
                pass
        if bt_audio:
            try:
                bt_audio.disconnect()
            except Exception:
                pass
        cv2.destroyAllWindows()

        stats = coach.get_stats() if hasattr(coach, 'get_stats') else {}
        print(f"\n📊 Session summary:")
        print(f"   Frames    : {frame_count}")
        print(f"   Reps      : {bio.rep_count}")
        if stats:
            print(f"   Feedbacks : {stats.get('total_feedbacks', '?')}")
        print("\n✅ Done!")

# Body-guidance TTS throttle: [last_spoken_time]
_body_guidance_ts = [0.0]

if __name__ == '__main__':
    main()