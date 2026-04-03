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

try:
    from web_interface import WebInterface, AppState
    _WEB_AVAILABLE = True
except ImportError:
    _WEB_AVAILABLE = False

# Make imports work whether running from jetson_client/ or from repo root
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))   # repo root
sys.path.insert(0, _HERE)                    # jetson_client/

from camera_capture  import CameraCapture
from pose_estimator  import PoseEstimator
from biomechanics    import BiomechanicsAnalyzer, ExerciseType
from coaching_client import CoachingClient
from tts_engine      import TTSEngine
from person_tracker  import PersonTracker
from web_interface   import WebInterface, AppState, get_local_ip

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

try:
    from web_interface import WebInterface, AppState
    _WEB_AVAILABLE = True
except ImportError:
    _WEB_AVAILABLE = False

# ── Constants ──────────────────────────────────────────────────────────────────
# Config path: try script-relative first, then CWD fallback
_CFG_CANDIDATES = [
    os.path.join(_HERE, '../config/config.yaml'),
    os.path.join(_HERE, 'config/config.yaml'),
    'config/config.yaml',
]
CONFIG_PATH = next((p for p in _CFG_CANDIDATES if os.path.exists(p)), _CFG_CANDIDATES[0])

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

# Streaming config
PC_IP          = "192.168.1.14"
STREAM_PORT    = 5001
STREAM_QUALITY = 60


# ── Video Streamer ─────────────────────────────────────────────────────────────
class VideoStreamer:
    """Streams frames to PC via TCP socket (MJPEG)"""

    def __init__(self, host: str, port: int):
        self.host    = host
        self.port    = port
        self.sock    = None
        self.conn    = None
        self.running = False
        self._thread = None
        self._frame  = None
        self._lock   = threading.Lock()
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
            print(f"   Waiting for PC ({self.host}) to connect...")
        except Exception as e:
            print(f"⚠️  Streamer error: {e}")

    def _accept_loop(self):
        while self.running:
            try:
                conn, addr = self.sock.accept()
                self.conn = conn
                self._connected = True
                print(f"✅ PC connected for video stream: {addr}")
                self._stream_loop()
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"⚠️  Stream accept error: {e}")
                self._connected = False

    def _stream_loop(self):
        while self.running and self.conn:
            try:
                with self._lock:
                    frame = self._frame
                if frame is None:
                    time.sleep(0.01)
                    continue
                ret, encoded = cv2.imencode(
                    '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY]
                )
                if not ret:
                    continue
                data = encoded.tobytes()
                self.conn.sendall(struct.pack('>I', len(data)) + data)
            except Exception as e:
                print(f"⚠️  Stream send error: {e}")
                self._connected = False
                self.conn = None
                break

    def send_frame(self, frame):
        with self._lock:
            self._frame = frame.copy()

    def is_connected(self):
        return self._connected

    def stop(self):
        self.running = False
        if self.conn:
            try: self.conn.close()
            except Exception: pass
        if self.sock:
            try: self.sock.close()
            except Exception: pass
        print("🛑 VideoStreamer stopped")


# ── Config loader ──────────────────────────────────────────────────────────────
def load_config(path: str) -> dict:
    if os.path.exists(path):
        with open(path, 'r') as f:
            cfg = yaml.safe_load(f)
        print(f"✅ Configuration loaded from {path}")
        return cfg
    print(f"⚠️  Config not found ({path}) — using defaults")
    return {
        'camera':  {'width': 640, 'height': 480, 'fps': 30},
        'pose':    {'min_detection_confidence': 0.5, 'min_tracking_confidence': 0.5},
        'biomechanics': {
            'squat':  {'min_knee_angle': 85,  'max_knee_angle': 160},
            'pushup': {'min_elbow_angle': 70, 'max_elbow_angle': 160},
        },
    }
app_state = AppState()
web = None
if _WEB_AVAILABLE and config.get('web', {}).get('enabled', True):
    port = config.get('web', {}).get('port', 8080)
    web  = WebInterface(app_state, port=port)
    web.start()

# ── HUD drawing ────────────────────────────────────────────────────────────────
def draw_hud(frame, analysis, exercise, tracker_status, fps,
             detections, streaming, web_url=""):
    h, w, _ = frame.shape

    angles    = analysis.get('angles', {})
    phase     = analysis.get('phase')
    errors    = analysis.get('errors', [])
    rep_count = analysis.get('rep_count', 0)

    # Top bar
    cv2.rectangle(frame, (0, 0), (w, 50), COLOR_DARK, -1)
    cv2.putText(frame, exercise.upper(), (10, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_YELLOW, 2)

    # Stream indicator
    stream_color = COLOR_GREEN if streaming else COLOR_RED
    stream_text  = "● LIVE" if streaming else "● NO VIEWER"
    cv2.putText(frame, stream_text, (w - 130, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, stream_color, 2)

    # Lock status
    if tracker_status['locked']:
        remaining  = tracker_status['time_remaining']
        mins = int(remaining // 60)
        secs = int(remaining % 60)
        lock_text  = f"LOCKED {mins:02d}:{secs:02d}"
        lock_color = COLOR_GREEN if remaining > 60 else COLOR_RED
        cv2.putText(frame, lock_text, (w - 200, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, lock_color, 2)
    else:
        cv2.putText(frame, "UNLOCKED", (w - 130, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_ORANGE, 2)

    cv2.putText(frame, f"People: {detections}", (w // 2 - 50, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_WHITE, 1)

    # Left panel – angles
    y = 75
    cv2.putText(frame, "ANGLES", (10, y),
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
            cv2.putText(frame, f"{label}: {angles[key]:.0f}°", (10, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.48, COLOR_WHITE, 1)
            y += 20

    # Rep counter
    cv2.putText(frame, str(rep_count), (w // 2 - 30, h - 50),
                cv2.FONT_HERSHEY_SIMPLEX, 2.5, COLOR_GREEN, 4)
    cv2.putText(frame, "REPS", (w // 2 - 20, h - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_GREEN, 1)

    # Phase
    phase_name  = phase.value.upper() if phase else "IDLE"
    phase_color = COLOR_GREEN if phase_name in ["TOP", "ASCENDING"] else COLOR_ORANGE
    cv2.putText(frame, phase_name, (w - 160, h - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, phase_color, 2)

    # FPS
    cv2.putText(frame, f"FPS: {fps:.0f}", (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_WHITE, 1)

    # Error banner
    if errors:
        banner_y = h - 95
        cv2.rectangle(frame, (0, banner_y - 20), (w, banner_y + 5), (0, 0, 180), -1)
        error_text = " | ".join(e.replace("_", " ").upper() for e in errors)
        cv2.putText(frame, f"! {error_text}", (10, banner_y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_WHITE, 2)

    if not tracker_status['locked']:
        cv2.putText(frame, "Press SPACE to lock | Q to quit",
                    (20, h - 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_YELLOW, 1)
        if web_url:
            cv2.putText(frame, f"📱 {web_url}", (20, h - 140),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_CYAN, 1)

    return frame


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("🏋️  FITNESS COACH V2 – Jetson Client")
    print(f"   Streaming video to PC: {PC_IP}:{STREAM_PORT}")
    print("=" * 60)
    print("Controls (SSH keyboard):")
    print("  q      → Quit")
    print("  SPACE  → Lock onto person")
    print("  u      → Unlock user")
    print("  r      → Reset reps")
    print("  1      → Squat")
    print("  2      → Pushup")
    print()

    config = load_config(CONFIG_PATH)
    # ── AppState & Web Interface ──────────────────────────────────────────────
    app_state = AppState() if _WEB_AVAILABLE else None
    web_ui    = None
    web_url   = None
    web_cfg   = config.get('web', {})
    if _WEB_AVAILABLE and web_cfg.get('enabled', True):
        coaching_cfg  = config.get('coaching', {})
        pc_server_url = coaching_cfg.get('server_url', 'http://127.0.0.1:5000')
        web_ui = WebInterface(
            app_state     = app_state,
            pc_server_url = pc_server_url,
        )
    else:
        print("ℹ️  Web interface not loaded (web_interface.py not found or disabled in config)")
    # ── Shared web state ───────────────────────────────────────────────────────
    app_state = AppState() if _WEB_AVAILABLE else None

    # ── LCD Display ────────────────────────────────────────────────────────────
    lcd = None
    if _LCD_AVAILABLE and config.get('lcd', {}).get('enabled', True):
        lcd_cfg = config.get('lcd', {})
        # normalise config key: support both 'bus' and 'i2c_bus'
        if 'bus' in lcd_cfg and 'i2c_bus' not in lcd_cfg:
            lcd_cfg['i2c_bus'] = lcd_cfg.pop('bus')
        lcd = LCDDisplay(lcd_cfg)
        lcd.start()
        lcd.show_boot()
        app_state.update(lcd_enabled=True)
    else:
        print("ℹ️  LCD module not loaded (lcd_display.py not found or disabled in config)")

    # ── Bluetooth Audio ────────────────────────────────────────────────────────
    bt = None
    if _BT_AVAILABLE and config.get('bluetooth', {}).get('enabled', True):
        bt = BluetoothAudio(config.get('bluetooth', {}))
        if bt.connect():
            bt.set_default_sink()
            sink_label = bt.sink_name or 'Speaker'
            app_state.update(bt_connected=True)
            if lcd:
                lcd.show("BT Connected", sink_label[:16])
            time.sleep(1)
    else:
        print("ℹ️  Bluetooth module not loaded (bluetooth_audio.py not found or disabled in config)")

    print("🔧 Initializing modules...")

    # Camera
    cam_cfg = config.get('camera', {})
    camera  = CameraCapture(
        width  = cam_cfg.get('width',  640),
        height = cam_cfg.get('height', 480),
        device = cam_cfg.get('device', 0),
    )
    if not camera.start():
        print("❌ Camera failed to start")
        if lcd:
            lcd.show_error("Camera failed")
        sys.exit(1)

    # Modules
    pose_estimator = PoseEstimator(config.get('pose', {}))
    person_tracker = PersonTracker(config.get('tracking', {}))
    biomechanics   = BiomechanicsAnalyzer(config.get('biomechanics', {}))
    tts            = TTSEngine(config.get('tts', {}))
    coach          = CoachingClient(tts, config.get('coaching', {}))

    # Share TTS backend info
    app_state.update(tts_backend=tts._backend or 'none')

    # Video streamer
    streamer = VideoStreamer(PC_IP, STREAM_PORT)
    streamer.start()

    # ── Web dashboard ──────────────────────────────────────────────────────────
    web     = None
    web_url = ""
    _srv    = config.get('server', {})
    pc_srv_url = f"http://{_srv.get('pc_url','127.0.0.1')}:{_srv.get('port',5000)}"
    web_cfg = config.get('web', {})

    if web_cfg.get('enabled', True):
        web = WebInterface(
            app_state, person_tracker, biomechanics,
            pc_server_url=pc_srv_url
        )
        web_url = web.start(port=web_cfg.get('port', 8080))
        if lcd:
            lcd.show("📱 Dashboard", get_local_ip()[:16])
            time.sleep(3)

    # ── Main loop setup ────────────────────────────────────────────────────────
    current_exercise = ExerciseType.SQUAT
    frame_count      = 0
    fps_counter      = 0
    fps_timer        = time.time()
    current_fps      = 0.0

    import select

    tts.speak("Fitness Coach ready. Open viewer on PC.", priority=True)
    if lcd:
        lcd.show_ready()
    print("\n✅ System ready!")
    print(f"   On your PC run  : python pc_viewer.py")
    if web_url:
        print(f"   Phone dashboard : {web_url}")
    print(f"   Keyboard: q=quit, space=lock, u=unlock, r=reset, 1=squat, 2=pushup\n")

    try:
        while True:
            ret, frame = camera.read()
            if not ret or frame is None:
                continue

            frame_count += 1
            fps_counter += 1

            if time.time() - fps_timer >= 1.0:
                current_fps = fps_counter
                fps_counter = 0
                fps_timer   = time.time()

            detections     = pose_estimator.detect_people(frame)
            num_detections = len(detections)
            tracker_status = person_tracker.get_status()

            analysis = {'angles': {}, 'phase': None, 'errors': [], 'rep_count': 0}

            if tracker_status['locked']:
                locked_detection = person_tracker.find_locked_person(frame, detections)
                if locked_detection:
                    pose_result = pose_estimator.process(frame, locked_detection['bbox'])
                    if pose_result:
                        frame = pose_estimator.draw_landmarks(frame, pose_result, color=COLOR_GREEN)
                        landmarks = pose_result['landmarks']
                        if current_exercise == ExerciseType.SQUAT:
                            analysis = biomechanics.analyze_squat(landmarks)
                        elif current_exercise == ExerciseType.PUSHUP:
                            analysis = biomechanics.analyze_pushup(landmarks)

                        coach.process(
                            exercise  = current_exercise.value,
                            errors    = analysis['errors'],
                            angles    = analysis['angles'],
                            rep_count = analysis['rep_count'],
                        )
                        coach.announce_rep(analysis['rep_count'], current_exercise.value)
                else:
                    cv2.putText(frame, "LOCKED PERSON NOT FOUND", (20, 100),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, COLOR_RED, 2)
            else:
                for detection in detections:
                    x1, y1, x2, y2 = detection['bbox']
                    cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_ORANGE, 2)
                    cv2.putText(frame, "Type SPACE to lock", (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_ORANGE, 1)

            # Update LCD every 30 frames
            if lcd and frame_count % 30 == 0:
                ts = tracker_status
                if ts['locked']:
                    lcd.show_status(
                        current_exercise.value,
                        analysis.get('rep_count', 0),
                        analysis.get('phase').value if analysis.get('phase') else 'idle',
                        int(ts['time_remaining'])
                    )
                else:
                    lcd.show("SEARCHING...", f"Ex:{current_exercise.value[:10]}")

            # Draw HUD
            frame = draw_hud(
                frame, analysis, current_exercise.value,
                tracker_status, current_fps, num_detections,
                streamer.is_connected(), web_url
            )

            # Stream to PC viewer
            streamer.send_frame(frame)

            # Update shared web state
            app_state.update(
                reps           = analysis.get('rep_count', 0),
                phase          = analysis.get('phase'),
                angles         = analysis.get('angles', {}),
                errors         = analysis.get('errors', []),
                current_frame  = frame,
                locked         = tracker_status['locked'],
                fps            = current_fps,
                num_detections = num_detections,
                streaming      = streamer.is_connected(),
            )

            # ── Process web UI commands ──────────────────────────────────────
            if app_state:
                cmd = app_state.consume_command()
                if cmd == 'lock' and not tracker_status['locked'] and detections:
                    person_tracker.lock_person(frame, detections[0]['bbox'])
                    tts.speak(f"Locked! Starting {current_exercise.value} session.", priority=True)
                    biomechanics.reset()
                    if lcd:
                        lcd.show_locked("user")
                elif cmd == 'unlock' and tracker_status['locked']:
                    person_tracker.unlock()
                    biomechanics.reset()
                    tts.speak("Unlocked.", priority=True)
                    if lcd:
                        lcd.show_ready()
                elif cmd == 'reset':
                    biomechanics.reset()
                    tts.speak("Counter reset.")
                elif cmd == 'squat':
                    current_exercise = ExerciseType.SQUAT
                    biomechanics.set_exercise(ExerciseType.SQUAT)
                    tts.speak("Switching to squat.")
                elif cmd == 'pushup':
                    current_exercise = ExerciseType.PUSHUP
                    biomechanics.set_exercise(ExerciseType.PUSHUP)
                    tts.speak("Switching to push up.")
                elif cmd == 'switch_exercise':
                    if current_exercise == ExerciseType.SQUAT:
                        current_exercise = ExerciseType.PUSHUP
                        biomechanics.set_exercise(ExerciseType.PUSHUP)
                        tts.speak("Switching to push up.")
                    else:
                        current_exercise = ExerciseType.SQUAT
                        biomechanics.set_exercise(ExerciseType.SQUAT)
                        tts.speak("Switching to squat.")

            # ── SSH keyboard input (non-blocking) ────────────────────────────
            if select.select([sys.stdin], [], [], 0)[0]:
                key = sys.stdin.read(1)

                if key == 'q':
                    break
                elif key == ' ':
                    if not tracker_status['locked'] and detections:
                        person_tracker.lock_person(frame, detections[0]['bbox'])
                        tts.speak(f"Locked! Starting {current_exercise.value} session.", priority=True)
                        biomechanics.reset()
                        if lcd:
                            lcd.show_locked("user")
                    elif tracker_status['locked']:
                        tts.speak("Already locked.", priority=True)
                    else:
                        tts.speak("No person detected.", priority=True)
                elif key == 'u':
                    if tracker_status['locked']:
                        person_tracker.unlock()
                        biomechanics.reset()
                        tts.speak("Unlocked.", priority=True)
                        if lcd:
                            lcd.show_ready()
                elif key == 'r':
                    biomechanics.reset()
                    tts.speak("Counter reset.")
                elif key == '1':
                    current_exercise = ExerciseType.SQUAT
                    biomechanics.set_exercise(ExerciseType.SQUAT)
                    tts.speak("Switching to squat.")
                elif key == '2':
                    current_exercise = ExerciseType.PUSHUP
                    biomechanics.set_exercise(ExerciseType.PUSHUP)
                    tts.speak("Switching to push up.")

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted")

    finally:
        print("\n🧹 Cleaning up...")

        if lcd:
            lcd.show("Goodbye!", "Shutting down...")
            time.sleep(1)
            lcd.stop()

        if bt:
            bt.disconnect()

        if web:
            web.stop()

        streamer.stop()
        camera.stop()
        pose_estimator.close()
        coach.close()
        tts.stop()

        stats = coach.get_stats()
        print(f"\n📊 Session summary:")
        print(f"   Duration  : {stats['session_minutes']} min")
        print(f"   Feedbacks : {stats['total_feedbacks']}")
        print(f"   Frames    : {frame_count}")
        print("\n✅ Done!")


if __name__ == "__main__":
    main()