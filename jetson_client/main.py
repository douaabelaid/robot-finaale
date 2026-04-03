"""
MAIN.PY - FITNESS COACH V2 - Jetson Client (STANDALONE)
All processing happens locally on Jetson - no PC server required
Includes LCD display + Bluetooth audio + Web dashboard + local AI coaching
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
from coaching_engine import CoachingEngine  # ✅ LOCAL coaching engine
from tts_engine      import TTSEngine

# ── Optional LCD & servo ────────────────────────────────────────────────────────
try:
    from lcd_display import LCDDisplay
    _LCD_AVAILABLE = True
except ImportError:
    _LCD_AVAILABLE = False

try:
    from servo_controller import ServoController
    _SERVO_AVAILABLE = True
except ImportError:
    _SERVO_AVAILABLE = False

# ── Constants ─────────────────────────────────────────────────────────────────
COLOR_GREEN  = (0, 255, 0)
COLOR_RED    = (0, 0, 255)
COLOR_CYAN   = (0, 255, 255)
COLOR_ORANGE = (0, 165, 255)
COLOR_YELLOW = (0, 255, 255)
COLOR_WHITE  = (255, 255, 255)
COLOR_DARK   = (30, 30, 30)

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


# ── Config loader ─────────────────────────────────────────────────────────────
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
def handle_web_commands(app_state, coach, bio, tracker, current_exercise_ref: list):
    """Process web interface commands."""
    if not app_state or not app_state.command_queue:
        return

    try:
        cmd_data = app_state.command_queue.get_nowait()
        cmd = cmd_data.get('cmd', '')
        
        print(f"🌐 Web command: {cmd}")
        
        if cmd == 'lock':
            tracker.lock_person()
            coach.speak_immediate("Person locked! Let's begin your workout!")
            
        elif cmd == 'unlock':
            tracker.unlock()
            coach.speak_immediate("Person unlocked. Wave to get detected again!")
            
        elif cmd == 'reset':
            bio.reset_session()
            tracker.unlock()
            coach.speak_immediate("Session reset! Ready for a new workout!")
            
        elif cmd == 'set_exercise':
            exercise_name = cmd_data.get('exercise', 'squat')
            try:
                new_exercise = ExerciseType[exercise_name.upper()]
                current_exercise_ref[0] = new_exercise
                bio.reset_session()
                coach.speak_immediate(f"Exercise changed to {exercise_name}!")
                print(f"✅ Exercise set to: {exercise_name}")
            except KeyError:
                print(f"⚠️  Unknown exercise: {exercise_name}")
                
    except:
        pass  # Queue empty


# ── Main function ──────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("🏋️  FITNESS COACH V2 - JETSON STANDALONE")
    print("   Local AI coaching with facebook/opt-125m")
    print("=" * 60)

    # ✅ Fixed config path - directly in jetson_client/
    config_path = os.path.join(_HERE, 'config.yaml')
    cfg = load_config(config_path)

    # Initialize components
    camera = CameraCapture(cfg.get('camera', {}))
    pose = PoseEstimator(cfg.get('pose', {}))
    bio = BiomechanicsAnalyzer()
    
    # ✅ Local TTS
    tts = TTSEngine(cfg.get('tts', {}))
    
    # ✅ Local AI Coaching Engine (no PC server!)
    coach = CoachingEngine(tts, cfg.get('coaching', {}))
    
    # Initialize tracker
    from person_tracker import PersonTracker
    tracker = PersonTracker()

    # Optional LCD
    lcd = None
    if _LCD_AVAILABLE:
        try:
            lcd = LCDDisplay()
            print("✅ LCD display ready")
        except Exception as e:
            print(f"⚠️  LCD init failed: {e}")

    # Optional servo
    servo = None
    if _SERVO_AVAILABLE:
        try:
            servo = ServoController(cfg.get('servo', {}))
            print("✅ Servo controller ready")
        except Exception as e:
            print(f"⚠️  Servo init failed: {e}")

    # Video streamer for PC viewer (optional)
    streamer = VideoStreamer(PC_IP, STREAM_PORT)
    streamer.start()

    # Web interface
    web = None
    app_state = None
    if _WEB_AVAILABLE:
        try:
            app_state = AppState()
            web = WebInterface(app_state, cfg.get('web', {}))
            web.start()
            print(f"✅ Web interface: http://{get_local_ip()}:8080")
        except Exception as e:
            print(f"⚠️  Web interface failed: {e}")

    # Exercise tracking
    current_exercise_ref = [ExerciseType.SQUAT]
    
    # FPS tracking
    fps_start = time.time()
    fps_count = 0
    current_fps = 0
    frame_count = 0

    print("\n🎬 Starting main loop...")
    print("   Press 'q' to quit")
    print("   Press 'l' to lock person")
    print("   Press 'u' to unlock")
    print("   Press 'r' to reset session")

    try:
        while True:
            # ── Get frame ──────────────────────────────────────────────────────
            frame = camera.get_frame()
            if frame is None:
                time.sleep(0.01)
                continue

            frame_count += 1

            # ── FPS calculation ────────────────────────────────────────────────
            fps_count += 1
            if fps_count % 30 == 0:
                current_fps = 30 / (time.time() - fps_start)
                fps_start = time.time()

            # ── Pose detection ─────────────────────────────────────────────────
            keypoints, frame_with_pose = pose.process_frame(frame)

            # ── Person tracking ────────────────────────────────────────────────
            locked = tracker.update(keypoints, frame_with_pose)

            # ── Biomechanics analysis ───────────────────────────────────────────
            if locked and keypoints:
                exercise = current_exercise_ref[0]
                phase, errors, angles = bio.analyze_frame(
                    keypoints, 
                    exercise, 
                    frame.shape
                )
                
                # ✅ Process with LOCAL coaching engine
                coach.process(
                    exercise=exercise.value,
                    errors=errors,
                    angles=angles,
                    rep_count=bio.rep_count
                )
                
                # Rep milestone announcements
                if bio.rep_count > 0:
                    coach.announce_rep(bio.rep_count, exercise.value)

            else:
                phase, errors, angles = "idle", [], {}

            # ── Servo control ──────────────────────────────────────────────────
            if servo and locked and keypoints:
                servo.track_person(keypoints, frame.shape)

            # ── Update web app state ────────────────────────────────────────────
            if app_state:
                coaching_stats = coach.get_stats()
                app_state.update({
                    'rep_count': bio.rep_count,
                    'exercise': current_exercise_ref[0].value,
                    'phase': phase,
                    'errors': errors,
                    'angles': angles,
                    'fps': current_fps,
                    'locked': locked,
                    'session_secs': int(time.time() - bio._session_start),
                    'total_feedbacks': coaching_stats.get('total_feedbacks', 0),
                    'ai_ready': coaching_stats.get('local_ai_used', False)  # ✅ Local AI status
                })

            # ── Handle web commands ────────────────────────────────────────────
            handle_web_commands(app_state, coach, bio, tracker, current_exercise_ref)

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
                    f"REPS: {bio.rep_count}",
                    f"PHASE: {phase.upper()}",
                    f"FPS: {current_fps:.0f}",
                    f"STATUS: {'LOCKED' if locked else 'SEARCHING'}"
                )

            # ── Keyboard controls ──────────────────────────────────────────────
            if camera.should_display():
                cv2.imshow("FITNESS COACH V2", frame)
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q'):
                    break
                elif key == ord('l'):
                    tracker.lock_person()
                    coach.speak_immediate("Person locked!")
                elif key == ord('u'):
                    tracker.unlock()
                    coach.speak_immediate("Person unlocked!")
                elif key == ord('r'):
                    bio.reset_session()
                    tracker.unlock()
                    coach.speak_immediate("Session reset!")

    except KeyboardInterrupt:
        print("\n🛑 Interrupted by user")

    finally:
        # Cleanup
        print("\n🧹 Cleaning up...")
        coach.announce_session_end()
        time.sleep(2)  # Let TTS finish
        
        camera.release()
        streamer.stop()
        if web:
            web.stop()
        if lcd:
            lcd.close()
        if servo:
            servo.close()
        coach.close()
        
        cv2.destroyAllWindows()
        print("✅ Shutdown complete")


if __name__ == "__main__":
    main()