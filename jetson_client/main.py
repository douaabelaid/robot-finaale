"""
MAIN.PY - FITNESS COACH V2 - Jetson Client (STANDALONE)
<<<<<<< HEAD
Audio : jack speaker via espeak (HDMI output)
Display: HDMI screen via cv2.imshow (fullscreen, no desktop)
No LCD, no Bluetooth
"""

=======
Audio : HDMI speaker via espeak (PulseAudio routing)
Display: HDMI screen via cv2.imshow (fullscreen)
No LCD, no Bluetooth, no PC server
"""

# CRITICAL: Clean environment before ANY imports to fix TLS memory errors
import os
import sys

def clean_jetson_environment():
    """Clean environment to prevent TLS memory errors - run before any imports"""
    # Remove ALL problematic environment variables
    problematic_vars = [
        'LD_PRELOAD', 'CONDA_DEFAULT_ENV', 'CONDA_PREFIX', 
        'CONDA_PREFIX_1', 'CONDA_SHLVL', '_CE_CONDA'
    ]
    
    cleaned = False
    for var in problematic_vars:
        if var in os.environ:
            if not cleaned:  # Only print header once
                print("🔧 Auto-cleaning environment for TLS memory fix...")
                cleaned = True
            print(f"  ➜ Removing {var}")
            del os.environ[var]
    
    # Set clean environment
    os.environ['LD_PRELOAD'] = ''
    
    # Memory and threading optimizations
    optimizations = {
        'OPENBLAS_NUM_THREADS': '1',
        'OMP_NUM_THREADS': '1', 
        'MKL_NUM_THREADS': '1',
        'PYTORCH_CUDA_ALLOC_CONF': 'max_split_size_mb:128',
        'CUDA_LAUNCH_BLOCKING': '1',
        'MALLOC_ARENA_MAX': '1'
    }
    
    for key, value in optimizations.items():
        os.environ[key] = value
        if cleaned:  # Only print if we're doing cleanup
            print(f"  ➜ Set {key}={value}")
    
    if cleaned:
        print("✅ Environment auto-cleaned - main.py should now work!")

# Clean environment immediately
clean_jetson_environment()

# ── Ensure audio_server.py is running ─────────────────────────────────────
import subprocess
import time
import socket

def ensure_audio_server():
    SOCKET_PATH = '/tmp/tts_audio_server.sock'
    audio_server_path = os.path.join(os.path.dirname(__file__), 'audio_server.py')
    # Check if socket exists and is connectable
    if os.path.exists(SOCKET_PATH):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(1)
                client.connect(SOCKET_PATH)
            print("[main.py] audio_server.py is already running.")
            return
        except Exception:
            print("[main.py] audio_server.py socket exists but not connectable. Will restart.")
            os.remove(SOCKET_PATH)
    # Start audio_server.py in background
    print("[main.py] Starting audio_server.py in background...")
    subprocess.Popen(['python3', audio_server_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Wait for socket to appear (max 2s)
    for _ in range(20):
        if os.path.exists(SOCKET_PATH):
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.settimeout(1)
                    client.connect(SOCKET_PATH)
                print("[main.py] audio_server.py started and socket is ready.")
                return
            except Exception:
                pass
        time.sleep(0.1)
    print("[main.py] WARNING: audio_server.py did not start or socket not ready.")

ensure_audio_server()

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
import cv2
import time
import yaml
import os
import sys
<<<<<<< HEAD
import socket
import threading
import struct
=======
import threading
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
import numpy as np
import qrcode
import subprocess

<<<<<<< HEAD
# ── Path setup ────────────────────────────────────────────────────────────────
=======
# ── Path setup ──────────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

<<<<<<< HEAD
# ── Constants ─────────────────────────────────────────────────────────────────
=======
# ── Core modules (from root directory) ──────────────────────────────────────
try:
    from biomechanics import BiomechanicsAnalyzer, ExerciseType
    from tts_engine import TTSEngine
    from coaching_engine import CoachingEngine
except ImportError as e:
    print(f"❌ Failed to import root modules: {e}")
    sys.exit(1)

# ── Constants ───────────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
COLOR_GREEN  = (0, 255, 0)
COLOR_RED    = (0, 0, 255)
COLOR_CYAN   = (0, 255, 255)
COLOR_ORANGE = (0, 165, 255)
COLOR_YELLOW = (0, 255, 255)
COLOR_WHITE  = (255, 255, 255)
COLOR_DARK   = (30, 30, 30)

<<<<<<< HEAD
JETSON_IP      = "10.109.159.83"
PC_IP          = "10.109.159.83"
STREAM_PORT    = 5001
STREAM_QUALITY = 60
DASHBOARD_URL  = f"http://10.109.159.83:8080"
HDMI_SINK      = "alsa_output.platform-70030000.hda.hdmi-stereo"

# ── Global screens ──────────────��─────────────────────────────────────────────
_qr_screen    = None
_hello_screen = None

# ── TTS lock ──────────────────────────────────────────────────────────────────
_tts_lock     = threading.Lock()
_last_spoken  = ""
_last_speak_t = 0.0


# ── TTS via espeak → HDMI (wake sink first, pad silence) ─────────────────────
def speak(text: str, force: bool = False):
    """Speak text through HDMI speaker — non-blocking, dedup."""
    global _last_spoken, _last_speak_t
=======
JETSON_IP      = "10.125.223.83"  # ← IP mise à jour depuis hostname -I
STREAM_QUALITY = 60
DASHBOARD_URL  = f"http://{JETSON_IP}:8080"
HDMI_SINK      = "alsa_output.platform-70030000.hda.hdmi-stereo"

# ── Global screens ──────────────────────────────────────────────────────────
_qr_screen    = None
_hello_screen = None

# ── TTS lock ────────────────────────────────────────────────────────────────
_tts_lock     = threading.Lock()
_last_spoken  = ""
_last_speak_t = 0.0
_tts_engine   = None  # Global TTS engine instance


# ── TTS via pygame.mixer → HDMI (memory-efficient) ─────────────────────────
def speak(text: str, force: bool = False):
    """Speak text through HDMI using pygame.mixer for memory efficiency."""
    global _last_spoken, _last_speak_t, _tts_engine
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    now = time.time()
    with _tts_lock:
        if not force and text == _last_spoken and now - _last_speak_t < 4.0:
            return
        _last_spoken  = text
        _last_speak_t = now
<<<<<<< HEAD
    # leading commas = silent pause so HDMI sink wakes before speech starts
    padded = f",,, {text}"
    try:
        subprocess.Popen(
            ['bash', '-c',
             f'pactl suspend-sink {HDMI_SINK} 0 2>/dev/null; '
             f'PULSE_SINK={HDMI_SINK} espeak -v en+m3 -s 140 -a 180 "{padded}" 2>/dev/null'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
    except Exception as e:
        print(f"⚠️  TTS error: {e}")


# ── Optional web interface ────────────────────────────────────────────────────
=======
    
    # Don't print coaching messages to avoid duplicates - only print system messages
    if not text.startswith(('Great beginning', 'Keep that', 'Spread the floor', 'One side stronger', 'Knees caving')):
        print(f"🔊 TTS: {text}")
    
    try:
        # Initialize TTS engine once
        if _tts_engine is None:
            _tts_engine = TTSEngine()
        _tts_engine.speak(text)
    except Exception as e:
        print(f"⚠️  TTS error: {e}")
        # Fallback to ALSA aplay if pygame/espeak fails
        try:
            import re
            # Normalize text to match WAV filename and use _stereo.wav
            def phrase_to_filename(phrase):
                fname = phrase.lower()
                fname = re.sub(r'[^a-z0-9]+', '_', fname)
                fname = fname.strip('_')
                return fname + '_stereo.wav'
            wav_dir = os.path.join(os.path.dirname(__file__), 'tts_wavs')
            wav_file = os.path.join(wav_dir, phrase_to_filename(text))
            if os.path.exists(wav_file):
                cmd = f'aplay -D hw:0,3 "{wav_file}" 2>/dev/null &'
                os.system(cmd)
            else:
                print(f"⚠️  WAV file not found for phrase: {text}")
        except Exception as e2:
            print(f"⚠️  ALSA fallback error: {e2}")


# ── Optional web interface ──────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
try:
    from web_interface import WebInterface, AppState
    _WEB_AVAILABLE = True
except ImportError:
    _WEB_AVAILABLE = False

<<<<<<< HEAD
# ── Session tracker ───────────────────────────────────────────────────────────
=======
# ── Session tracker ─────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
try:
    from session_tracker import SessionTracker
    _TRACKER_AVAILABLE = True
except ImportError:
    _TRACKER_AVAILABLE = False
    print("⚠️  session_tracker not found - progress tracking disabled")

<<<<<<< HEAD
# ── Core modules ──────────────────────────────────────────────────────────────
from biomechanics    import BiomechanicsAnalyzer, ExerciseType
from tts_engine      import TTSEngine
from coaching_engine import CoachingEngine

# ── Jetson-specific modules ───────────────────────────────────────────────────
=======
# ── Jetson-specific modules (from jetson_client directory) ──────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
from camera_capture  import CameraCapture
from pose_estimator  import PoseEstimator
from person_tracker  import PersonTracker

<<<<<<< HEAD
# ── Optional servo ────────────────────────────────────────────────────────────
=======
# ── Optional servo ──────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
try:
    from servo_controller import ServoController
    _SERVO_AVAILABLE = True
except ImportError:
    _SERVO_AVAILABLE = False


<<<<<<< HEAD
# ── Hello screen (shown at boot before camera loads) ─────────────────────────
=======
# ── Hello screen (shown at boot before camera loads) ────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
def generate_hello_screen(width=1280, height=720):
    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

<<<<<<< HEAD
    # Big HELLO
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, "Hello!",
                (width // 2 - 210, height // 2 - 70),
                cv2.FONT_HERSHEY_SIMPLEX, 4.2, COLOR_CYAN, 9)

<<<<<<< HEAD
    # Subtitle
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, "Scan me to start your session",
                (width // 2 - 370, height // 2 + 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1.4, COLOR_WHITE, 3)

<<<<<<< HEAD
    # Loading hint
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, "Loading system, please wait...",
                (width // 2 - 290, height // 2 + 115),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_YELLOW, 2)

<<<<<<< HEAD
    # URL bottom
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, DASHBOARD_URL,
                (width // 2 - 240, height - 35),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (60, 100, 140), 2)
    return screen


<<<<<<< HEAD
# ── QR screen for HDMI ────────────────────────────────────────────────────────
def generate_qr_screen(url: str, width=1280, height=720):
    try:
        qr = qrcode.QRCode(box_size=9, border=3)
=======
# ── QR screen for HDMI ──────────────────────────────────────────────────────
def generate_qr_screen(url: str, width=1280, height=720):
    try:
        # Larger QR code with higher resolution
        qr = qrcode.QRCode(box_size=12, border=2)  # Increased from box_size=9
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
        qr.add_data(url)
        qr.make(fit=True)
        qr_pil = qr.make_image(fill_color="black", back_color="white")
        qr_np  = cv2.cvtColor(
            np.array(qr_pil.convert('RGB')), cv2.COLOR_RGB2BGR)
<<<<<<< HEAD
        qr_np  = cv2.resize(qr_np, (380, 380))
    except Exception as e:
        print(f"⚠️  QR generation failed: {e}")
        qr_np = np.ones((380, 380, 3), dtype=np.uint8) * 200
=======
        qr_np  = cv2.resize(qr_np, (480, 480))  # Increased from 380x380
    except Exception as e:
        print(f"⚠️  QR generation failed: {e}")
        qr_np = np.ones((480, 480, 3), dtype=np.uint8) * 200
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

<<<<<<< HEAD
    # Top bar
    cv2.rectangle(screen, (0, 0), (width, 95), (20, 35, 55), -1)
    cv2.putText(screen, "Hello!   Scan me to open the dashboard",
                (width // 2 - 430, 65),
                cv2.FONT_HERSHEY_SIMPLEX, 1.6, COLOR_CYAN, 3)
    cv2.line(screen, (0, 95), (width, 95), (40, 80, 120), 2)

    # QR with white border
    x_off = (width  - 380) // 2
    y_off = 115
    cv2.rectangle(screen,
                  (x_off - 14, y_off - 14),
                  (x_off + 394, y_off + 394),
                  COLOR_WHITE, -1)
    screen[y_off:y_off + 380, x_off:x_off + 380] = qr_np

    # URL below QR
    cv2.putText(screen, url,
                (width // 2 - 255, y_off + 418),
                cv2.FONT_HERSHEY_SIMPLEX, 1.05, COLOR_YELLOW, 2)

    # Bottom instruction bar
    cv2.rectangle(screen, (0, height - 65), (width, height), (0, 50, 0), -1)
    cv2.putText(screen,
                "Open the link above  →  click  LOCK  to begin your session",
                (width // 2 - 430, height - 22),
=======
    # Header with larger text
    cv2.rectangle(screen, (0, 0), (width, 120), (20, 35, 55), -1)
    cv2.putText(screen, "🤖 FITNESS COACH - SCAN QR CODE 📱",
                (width // 2 - 420, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 1.8, COLOR_CYAN, 4)
    cv2.line(screen, (0, 120), (width, 120), (40, 80, 120), 3)

    # Larger QR code positioning
    x_off = (width  - 480) // 2
    y_off = 140
    cv2.rectangle(screen,
                  (x_off - 20, y_off - 20),
                  (x_off + 500, y_off + 500),
                  COLOR_WHITE, -1)
    # Add green border around QR code for visibility
    cv2.rectangle(screen,
                  (x_off - 25, y_off - 25),
                  (x_off + 505, y_off + 505),
                  COLOR_GREEN, 5)
    screen[y_off:y_off + 480, x_off:x_off + 480] = qr_np

    # URL with larger, more visible text
    cv2.putText(screen, f"📱 {url}",
                (width // 2 - 280, y_off + 540),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, COLOR_YELLOW, 3)

    # Instructions section
    cv2.rectangle(screen, (0, height - 120), (width, height), (0, 50, 0), -1)
    cv2.putText(screen,
                "1️⃣  Scan QR code with your phone camera",
                (width // 2 - 350, height - 85),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    cv2.putText(screen,
                "2️⃣  Open the fitness coach dashboard",
                (width // 2 - 350, height - 55),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    cv2.putText(screen,
                "3️⃣  Click 'Start Session' to begin workout",
                (width // 2 - 350, height - 25),
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_GREEN, 2)
    return screen


<<<<<<< HEAD
# ── Exercise screen for HDMI (no camera feed) ─────────────────────────────────
=======
# ── Exercise screen for HDMI (no camera feed) ───────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
def draw_exercise_screen(exercise: str, phase: str, rep_count: int,
                         errors: list, fps: float,
                         width=1280, height=720):
    screen = np.zeros((height, width, 3), dtype=np.uint8)
    screen[:] = (15, 15, 25)

<<<<<<< HEAD
    # Top bar — exercise name
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.rectangle(screen, (0, 0), (width, 95), (20, 40, 60), -1)
    cv2.putText(screen, exercise.upper(),
                (width // 2 - 220, 72),
                cv2.FONT_HERSHEY_SIMPLEX, 2.8, COLOR_CYAN, 6)
    cv2.line(screen, (0, 95), (width, 95), (40, 80, 120), 3)

<<<<<<< HEAD
    # Big rep counter — centred
    rep_str = str(rep_count)
    (tw, _), _ = cv2.getTextSize(rep_str, cv2.FONT_HERSHEY_SIMPLEX, 14, 28)
    rep_x = max((width - tw) // 2, 0)
    # Shadow
    cv2.putText(screen, rep_str,
                (rep_x + 6, height // 2 + 100),
                cv2.FONT_HERSHEY_SIMPLEX, 14, (0, 80, 0), 28)
    # Main
=======
    rep_str = str(rep_count)
    (tw, _), _ = cv2.getTextSize(rep_str, cv2.FONT_HERSHEY_SIMPLEX, 14, 28)
    rep_x = max((width - tw) // 2, 0)
    cv2.putText(screen, rep_str,
                (rep_x + 6, height // 2 + 100),
                cv2.FONT_HERSHEY_SIMPLEX, 14, (0, 80, 0), 28)
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, rep_str,
                (rep_x, height // 2 + 94),
                cv2.FONT_HERSHEY_SIMPLEX, 14, COLOR_GREEN, 28)
    cv2.putText(screen, "REPETITIONS",
                (width // 2 - 185, height // 2 + 170),
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (100, 220, 100), 3)

<<<<<<< HEAD
    # Phase pill
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    phase_color = (COLOR_GREEN
                   if phase.lower() in ['top', 'ascending']
                   else COLOR_ORANGE)
    phase_bg    = (0, 60, 0) if phase.lower() in ['top', 'ascending'] else (0, 50, 80)
    ph_text     = f"  {phase.upper()}  "
    (pw, _), _  = cv2.getTextSize(ph_text, cv2.FONT_HERSHEY_SIMPLEX, 1.1, 2)
    px = (width - pw) // 2
    cv2.rectangle(screen, (px - 10, height - 205),
                  (px + pw + 10, height - 158), phase_bg, -1)
    cv2.rectangle(screen, (px - 10, height - 205),
                  (px + pw + 10, height - 158), phase_color, 2)
    cv2.putText(screen, ph_text,
                (px, height - 168),
                cv2.FONT_HERSHEY_SIMPLEX, 1.1, phase_color, 2)

<<<<<<< HEAD
    # Error banner
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    if errors:
        cv2.rectangle(screen,
                      (0, height - 120), (width, height - 60),
                      (100, 0, 0), -1)
        err_txt = "  |  ".join(
            e.replace('_', ' ').upper() for e in errors[:3])
        cv2.putText(screen, f"!  {err_txt}",
                    (20, height - 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_WHITE, 2)

<<<<<<< HEAD
    # Bottom bar
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.rectangle(screen, (0, height - 45), (width, height), (15, 15, 20), -1)
    cv2.putText(screen,
                "U = unlock    R = reset    Q = quit    1 = squat    2 = pushup",
                (width // 2 - 390, height - 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 100), 1)
    cv2.putText(screen, f"FPS: {fps:.0f}",
                (10, height - 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 60, 80), 1)

<<<<<<< HEAD
    # Dashboard URL top-right
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.putText(screen, DASHBOARD_URL,
                (width - 370, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (60, 100, 140), 1)

    return screen


<<<<<<< HEAD
# ── Video Streamer ────────────────────────────────────────────────────────────
class VideoStreamer:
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
            self._thread = threading.Thread(
                target=self._accept_loop, daemon=True)
            self._thread.start()
            print(f"📡 Video stream server on port {self.port}")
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
                    print(f"⚠️  Streamer error: {e}")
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
                self.conn.sendall(struct.pack('>I', len(data)) + data)
            except Exception:
                self._connected = False
                self.conn = None
                break

    def send_frame(self, frame):
        if not self._connected:
            return
        encoded = cv2.imencode(
            '.jpg', frame,
            [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])[1]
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
=======
# ── Config loader ───────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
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


<<<<<<< HEAD
# ── Overlay drawing (for web stream only) ────────────────────────────────────
=======
# ── Overlay drawing (for web stream only) ───────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
def draw_overlay(frame, exercise: str, phase: str, rep_count: int,
                 fps: float, locked: bool, errors: list, angles: dict):
    h, w = frame.shape[:2]

    cv2.rectangle(frame, (0, 0), (w, 40), COLOR_DARK, -1)
    cv2.putText(frame, f"{exercise.upper()}  |  {phase.upper()}",
                (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_WHITE, 2)
    cv2.putText(frame, f"REPS: {rep_count}",
                (w - 130, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_GREEN, 2)
    cv2.putText(frame, f"{fps:.0f} FPS",
                (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_CYAN, 1)

    lock_color = COLOR_GREEN if locked else COLOR_ORANGE
    lock_txt   = "LOCKED" if locked else "searching..."
    cv2.putText(frame, lock_txt,
                (w - 150, h - 10), cv2.FONT_HERSHEY_SIMPLEX,
                0.4, lock_color, 1)

    for i, err in enumerate(errors[:3]):
        cv2.putText(frame, f"! {err.replace('_', ' ')}",
                    (10, 60 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_RED, 1)

    y = h - 80
    for k, v in list(angles.items())[:4]:
        if isinstance(v, (int, float)):
            cv2.putText(frame, f"{k}: {v:.0f}deg",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                        0.4, COLOR_YELLOW, 1)
            y += 16

    return frame


<<<<<<< HEAD
# ── Handle web commands ───────────────────────────────────────────────────────
=======
# ── Handle web commands ─────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
def handle_web_commands(app_state, coach, bio, tracker,
                        current_exercise_ref: list,
                        session_tracker_ref: list,
                        keypoints=None, frame=None):
    if not app_state or not app_state.command_queue:
        return
    try:
        cmd_data = app_state.command_queue.get_nowait()
        cmd = cmd_data.get('cmd', '')
        print(f"🌐 Web command: {cmd}")

        if cmd == 'lock':
            if keypoints:
                tracker.lock_person(keypoints, frame)
            else:
                tracker.lock_person()
            bio.reset()
            speak("Person locked! Lets begin!", force=True)

        elif cmd == 'unlock':
            tracker.unlock()
            speak("Person unlocked!")
<<<<<<< HEAD
=======
            
            if app_state and _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                if bio.rep_count > 0:
                    app_state.update({'last_session_available': True})
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

        elif cmd == 'reset':
            bio.reset()
            tracker.unlock()
            if _TRACKER_AVAILABLE:
                session_tracker_ref[0] = SessionTracker(
                    exercise=current_exercise_ref[0].value)
            speak("Session reset!")

        elif cmd == 'set_exercise':
            ex = cmd_data.get('exercise', 'squat')
            try:
                new_ex = ExerciseType[ex.upper()]
                current_exercise_ref[0] = new_ex
                bio.set_exercise(new_ex)
                if _TRACKER_AVAILABLE:
                    session_tracker_ref[0] = SessionTracker(
                        exercise=ex.lower())
                speak(f"Exercise changed to {ex}!")
                print(f"✅ Exercise set to: {ex}")
            except KeyError:
                print(f"⚠️  Unknown exercise: {ex}")

    except Exception:
        pass


<<<<<<< HEAD
# ── Main ──────────────────────────────────────────────────────────────────────
=======
# ── Main ────────────────────────────────────────────────────────────────────
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
def main():
    global _qr_screen, _hello_screen

    print("=" * 60)
    print("  FITNESS COACH V2 - JETSON STANDALONE")
    print(f"  Dashboard : {DASHBOARD_URL}")
    print("=" * 60)

<<<<<<< HEAD
    # ── Prevent sleep / screensaver ───────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    for cmd in [['xset', 's', 'off'],
                ['xset', '-dpms'],
                ['xset', 's', 'noblank']]:
        try:
            subprocess.Popen(cmd, stderr=subprocess.DEVNULL)
        except Exception:
            pass

<<<<<<< HEAD
    # ── Set HDMI as default audio sink ───────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    try:
        subprocess.Popen(
            ['pactl', 'set-default-sink', HDMI_SINK],
            stderr=subprocess.DEVNULL)
        subprocess.Popen(
            ['pactl', 'suspend-sink', HDMI_SINK, '0'],
            stderr=subprocess.DEVNULL)
    except Exception:
        pass

    config_path = os.path.join(_HERE, 'config.yaml')
    cfg = load_config(config_path)

<<<<<<< HEAD
    # ── Generate screens ──────────────────────────────────────────────────────
    _hello_screen = generate_hello_screen()
    _qr_screen    = generate_qr_screen(DASHBOARD_URL)

    # ── HDMI fullscreen — show HELLO immediately ──────────────────────────────
=======
    _hello_screen = generate_hello_screen()
    _qr_screen    = generate_qr_screen(DASHBOARD_URL)

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.namedWindow("FC", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("FC", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.moveWindow("FC", 0, 0)
    cv2.imshow("FC", _hello_screen)
    cv2.waitKey(1)

<<<<<<< HEAD
    # ── Speak hello ───────────────────────────────────────────────────────────
    speak("Hello! Scan me to start your session.", force=True)

    # ── Web interface — start early so dashboard is reachable ─────────────────
=======
    speak("Hello! Scan me to start your session.", force=True)

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    web       = None
    app_state = None
    if _WEB_AVAILABLE:
        try:
            app_state = AppState()
            web_cfg   = cfg.get('web', {})
            web_cfg['host'] = '0.0.0.0'
            web_cfg['port'] = 8080
            web = WebInterface(app_state, web_cfg)
            web.start()
            print(f"📱 Web Dashboard : {DASHBOARD_URL}")
            print(f"📈 History page  : {DASHBOARD_URL}/history")
<<<<<<< HEAD
=======
            print(f"📊 Analysis page : {DASHBOARD_URL}/analysis")
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            print(f"📷 QR code image : {DASHBOARD_URL}/qr")
        except Exception as e:
            print(f"⚠️  Web interface failed: {e}")

<<<<<<< HEAD
    # ── Show QR on HDMI as soon as web is up ─────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    cv2.imshow("FC", _qr_screen)
    cv2.waitKey(1)
    print(f"📱 QR points to  : {DASHBOARD_URL}")

<<<<<<< HEAD
    # ── Load components (camera, AI) ──────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    print("Loading camera and AI model...")
    camera  = CameraCapture(cfg.get('camera', {}))
    pose    = PoseEstimator(cfg.get('pose', {}))
    bio     = BiomechanicsAnalyzer(cfg.get('biomechanics', {}))
<<<<<<< HEAD
    tts     = TTSEngine(cfg.get('tts', {}))
=======
    # Force TTS to use aplay and pre-generate WAVs
    tts     = TTSEngine(method='aplay')
    tts.generate_wavs()  # Pre-generate all WAVs at startup
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    coach   = CoachingEngine(tts, cfg.get('coaching', {}))
    tracker = PersonTracker()
    bio.set_exercise(ExerciseType.SQUAT)

<<<<<<< HEAD
    # ── Session tracker ───────────────────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    session_tracker_ref = [None]
    if _TRACKER_AVAILABLE:
        session_tracker_ref[0] = SessionTracker(exercise='squat')
        print("✅ Session tracker ready")

<<<<<<< HEAD
    # ── Optional servo ────────────────────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    servo = None
    if _SERVO_AVAILABLE:
        try:
            servo = ServoController(cfg.get('servo', {}))
            print("✅ Servo controller ready")
        except Exception as e:
            print(f"⚠️  Servo init failed: {e}")

<<<<<<< HEAD
    # ── Streamer ──────────────────────────────────────────────────────────────
    streamer = VideoStreamer(PC_IP, STREAM_PORT)
    streamer.start()

=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    current_exercise_ref = [ExerciseType.SQUAT]
    session_start_time   = time.time()
    fps_start            = time.time()
    fps_count            = 0
    current_fps          = 0.0
    frame_count          = 0
    latest_keypoints     = [None]
    latest_frame         = [None]

<<<<<<< HEAD
    # Ready voice
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
    speak("System ready. Scan the QR code and click lock to begin.", force=True)

    print("\n✅ System ready!")
    print("   L = lock | U = unlock | R = reset | 1 = squat | 2 = pushup | Q = quit\n")

<<<<<<< HEAD
    try:
=======

    try:
        sweep_direction = 1
        sweep_angle = 60
        sweep_step = 2
        sweep_delay = 0.02
        locked = False
        was_locked = False
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
        while True:
            frame = camera.get_frame()
            if frame is None:
                time.sleep(0.01)
                continue

            frame_count += 1
            fps_count   += 1
            if fps_count % 30 == 0:
                current_fps = 30 / (time.time() - fps_start)
                fps_start   = time.time()

<<<<<<< HEAD
            # ── Pose + tracking ───────────────────────────────────────────────
            keypoints, frame_with_pose = pose.process_frame(frame)
            latest_keypoints[0] = keypoints
            latest_frame[0]     = frame
            locked = tracker.update(keypoints, frame_with_pose)

            # ── Biomechanics ──────────────────────────────────────────────────
=======
            keypoints, frame_with_pose = pose.process_frame(frame)
            latest_keypoints[0] = keypoints
            latest_frame[0]     = frame

            was_locked = tracker.is_locked
            locked = tracker.update(keypoints, frame_with_pose)

            # Sweep servo if not locked
            if servo and not locked:
                servo.set_angle(sweep_angle)
                sweep_angle += sweep_direction * sweep_step
                if sweep_angle >= 120:
                    sweep_angle = 120
                    sweep_direction = -1
                elif sweep_angle <= 60:
                    sweep_angle = 60
                    sweep_direction = 1
                time.sleep(sweep_delay)

            # Handle auto-locking: reset biomechanics if just locked
            if locked and not was_locked:
                bio.reset()
                speak("Person locked! Lets begin!", force=True)

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            if locked and keypoints:
                result = bio.analyze(keypoints)
                phase  = result.get('phase', 'idle')
                if hasattr(phase, 'value'):
                    phase = phase.value
                errors = result.get('errors', [])
                angles = result.get('angles', {})

                coach.process(
                    exercise  = current_exercise_ref[0].value,
                    errors    = errors,
                    angles    = angles,
                    rep_count = bio.rep_count
                )
                if bio.rep_count > 0:
                    coach.announce_rep(bio.rep_count,
                                       current_exercise_ref[0].value)

                if _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                    session_tracker_ref[0].update(bio.rep_count, errors, angles)
                    session_tracker_ref[0].user_id = getattr(
                        tracker, 'locked_id', '')
            else:
                phase, errors, angles = "idle", [], {}

<<<<<<< HEAD
            if servo and locked and keypoints:
                servo.track_person(keypoints, frame.shape)

            # ── Web state update ──────────────────────────────────────────────
=======
            # Track person with servo if locked
            if servo and locked and keypoints:
                servo.track_person(keypoints, frame.shape)

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            if app_state:
                coaching_stats = coach.get_stats()
                app_state.update({
                    'rep_count':       bio.rep_count,
                    'exercise':        current_exercise_ref[0].value,
                    'phase':           phase,
                    'errors':          errors,
                    'angles':          angles,
                    'fps':             current_fps,
                    'locked':          locked,
                    'session_secs':    int(time.time() - session_start_time),
                    'total_feedbacks': coaching_stats.get('total_feedbacks', 0),
                    'ai_ready':        coaching_stats.get('ollama_used', False),
                    'user_id':         getattr(tracker, 'locked_id', ''),
                    'body_visible':    (len(keypoints) >= 17
                                        if keypoints else False),
                })

<<<<<<< HEAD
            # ── Handle dashboard commands ─────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            handle_web_commands(
                app_state, coach, bio, tracker,
                current_exercise_ref, session_tracker_ref,
                keypoints = latest_keypoints[0],
                frame     = latest_frame[0],
            )

<<<<<<< HEAD
            # ── Build web frame ───────────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            web_frame = draw_overlay(
                frame_with_pose.copy()
                if frame_with_pose is not None else frame.copy(),
                exercise  = current_exercise_ref[0].value,
                phase     = phase,
                rep_count = bio.rep_count,
                fps       = current_fps,
                locked    = locked,
                errors    = errors,
                angles    = angles,
            )

<<<<<<< HEAD
            # ── Push to web dashboard ─────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            if web and app_state:
                ok, buf = cv2.imencode(
                    '.jpg', web_frame,
                    [cv2.IMWRITE_JPEG_QUALITY, STREAM_QUALITY])
                if ok:
                    web.push_frame(buf.tobytes())

<<<<<<< HEAD
            streamer.send_frame(web_frame)

            # ── HDMI: Hello+QR when unlocked, exercise screen when locked ─────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            if locked:
                hdmi = draw_exercise_screen(
                    exercise  = current_exercise_ref[0].value,
                    phase     = phase,
                    rep_count = bio.rep_count,
                    errors    = errors,
                    fps       = current_fps,
                )
            else:
                hdmi = _qr_screen.copy()

            cv2.imshow("FC", hdmi)

<<<<<<< HEAD
            # ── Keyboard controls ─────────────────────────────────────────────
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('l'):
                if keypoints:
                    tracker.lock_person(keypoints, frame)
                else:
                    tracker.lock_person()
                bio.reset()
                speak("Person locked!", force=True)
            elif key == ord('u'):
                tracker.unlock()
                speak("Person unlocked!")
<<<<<<< HEAD
=======
                if app_state and _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
                    if bio.rep_count > 0:
                        app_state.update({'last_session_available': True})
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
            elif key == ord('r'):
                bio.reset()
                tracker.unlock()
                if _TRACKER_AVAILABLE:
                    session_tracker_ref[0] = SessionTracker(
                        exercise=current_exercise_ref[0].value)
                speak("Session reset!")
            elif key == ord('1'):
                current_exercise_ref[0] = ExerciseType.SQUAT
                bio.set_exercise(ExerciseType.SQUAT)
                speak("Switching to squat.")
            elif key == ord('2'):
                current_exercise_ref[0] = ExerciseType.PUSHUP
                bio.set_exercise(ExerciseType.PUSHUP)
                speak("Switching to pushup.")

    except KeyboardInterrupt:
        print("\nInterrupted by user")

    finally:
        print("\nCleaning up...")

        if _TRACKER_AVAILABLE and session_tracker_ref[0] is not None:
            try:
                session_data = session_tracker_ref[0].finish()
                reps = session_data.get('rep_count', 0)
                print("\n" + "=" * 50)
                print(session_data['summary'])
                print("=" * 50 + "\n")
<<<<<<< HEAD
                if reps > 0:
                    speak(f"Session complete! You did {reps} reps. Great work!",
                          force=True)
=======
                speak("Session complete", force=True)
                if reps > 0:
                    speak("Great work", force=True)
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
                    time.sleep(3)
                else:
                    print("ℹ️  No reps recorded - skipping voice summary.")
            except Exception as e:
                print(f"⚠️  Summary error: {e}")

<<<<<<< HEAD
=======
        time.sleep(1)
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
        speak("Goodbye!", force=True)
        time.sleep(2)

        camera.release()
<<<<<<< HEAD
        streamer.stop()
=======
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
        if web:
            web.stop()
        if servo:
            servo.close()
        coach.close()
        cv2.destroyAllWindows()
        print("✅ Shutdown complete")


if __name__ == "__main__":
    main()
