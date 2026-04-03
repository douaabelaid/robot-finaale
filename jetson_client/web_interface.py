"""
web_interface.py — Fitness Coach Web Dashboard (STANDALONE)
Runs on the Jetson Nano; mobile phones connect via QR code on LAN.
No PC server dependencies - all local!

Architecture:
  Jetson (this file) ←→ Phone browser (Wi-Fi)
  - Flask serves the HTML dashboard (port 8080 by default)
  - /video_feed   → MJPEG stream of the annotated camera frame
  - /stream       → Server-Sent Events (SSE) with live session stats
  - /api/status   → JSON snapshot of current state
  - /api/feedback_log → last N coaching messages
  - /api/command  → POST to control session (lock, unlock, reset, set_exercise)
  - /health       → Local AI model status (not PC server!)

Usage: imported and started from jetson_client/main.py
  pip install flask qrcode[pil] pillow
"""

import io
import json
import os
import queue
import socket
import threading
import time

try:
    import qrcode
    _QRCODE_AVAILABLE = True
except ImportError:
    _QRCODE_AVAILABLE = False

from flask import Flask, Response, jsonify, render_template_string, request, stream_with_context


def get_local_ip():
    """Get local IP address for QR code generation."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


class AppState:
    """Shared application state between main loop and web interface."""
    
    def __init__(self):
        self.data = {
            'rep_count': 0,
            'exercise': 'squat',
            'phase': 'idle',
            'errors': [],
            'angles': {},
            'fps': 0,
            'locked': False,
            'session_secs': 0,
            'total_feedbacks': 0,
            'ai_ready': False  # ✅ Local AI status instead of ollama
        }
        self.command_queue = queue.Queue()
        self.feedback_log = []
        self.frame_data = None
        self.lock = threading.Lock()

    def update(self, new_data):
        with self.lock:
            self.data.update(new_data)

    def get_snapshot(self):
        with self.lock:
            return self.data.copy()

    def add_feedback(self, msg_type: str, message: str):
        with self.lock:
            self.feedback_log.append({
                'timestamp': time.strftime('%H:%M:%S'),
                'type': msg_type,
                'message': message
            })
            if len(self.feedback_log) > 100:
                self.feedback_log.pop(0)


class WebInterface:
    """Flask web server for the fitness coach dashboard."""
    
    def __init__(self, app_state: AppState, config: dict = None):
        self.app_state = app_state
        self.config = config or {}
        self.port = self.config.get('port', 8080)
        self.host = self.config.get('host', '0.0.0.0')
        
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'fitness-coach-2025'
        self._setup_routes()
        
        self.server_thread = None
        self.running = False

    def _setup_routes(self):
        """Set up all Flask routes."""
        
        @self.app.route('/')
        def dashboard():
            return render_template_string(DASHBOARD_HTML)

        @self.app.route('/video_feed')
        def video_feed():
            return Response(
                self._generate_frames(),
                mimetype='multipart/x-mixed-replace; boundary=frame'
            )

        @self.app.route('/stream')
        def stream():
            return Response(
                stream_with_context(self._generate_events()),
                mimetype='text/event-stream'
            )

        @self.app.route('/api/status')
        def api_status():
            return jsonify(self.app_state.get_snapshot())

        @self.app.route('/api/feedback_log')
        def api_feedback_log():
            with self.app_state.lock:
                return jsonify(self.app_state.feedback_log.copy())

        @self.app.route('/api/command', methods=['POST'])
        def api_command():
            try:
                data = request.get_json() or {}
                self.app_state.command_queue.put(data)
                return jsonify({'status': 'ok'})
            except Exception as e:
                return jsonify({'error': str(e)}), 400

        @self.app.route('/health')
        def health():
            """✅ Local AI model health check (not PC server)"""
            data = self.app_state.get_snapshot()
            return jsonify({
                'status': 'ok',
                'ai_model': data.get('ai_ready', False)  # Local AI status
            })

        @self.app.route('/qr')
        def qr_code():
            if not _QRCODE_AVAILABLE:
                return "QR code generation not available", 500
            
            local_ip = get_local_ip()
            url = f"http://{local_ip}:{self.port}"
            
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(url)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            img_io = io.BytesIO()
            img.save(img_io, 'PNG')
            img_io.seek(0)
            
            return Response(img_io.getvalue(), mimetype='image/png')

    def _generate_frames(self):
        """Generate MJPEG frames for video feed."""
        while self.running:
            if self.app_state.frame_data:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + 
                       self.app_state.frame_data + b'\r\n')
            time.sleep(0.033)  # ~30 FPS

    def _generate_events(self):
        """Generate Server-Sent Events for live updates."""
        while self.running:
            data = self.app_state.get_snapshot()
            yield f"data: {json.dumps(data)}\n\n"
            time.sleep(0.5)  # 2 Hz updates

    def push_frame(self, frame_bytes):
        """Update the current frame for video streaming."""
        self.app_state.frame_data = frame_bytes

    def start(self):
        """Start the web server in a separate thread."""
        self.running = True
        self.server_thread = threading.Thread(
            target=self._run_server,
            daemon=True
        )
        self.server_thread.start()
        
        # Generate QR code if available
        if _QRCODE_AVAILABLE:
            self._print_qr_info()

    def _run_server(self):
        """Run the Flask development server."""
        self.app.run(
            host=self.host,
            port=self.port,
            debug=False,
            threaded=True,
            use_reloader=False
        )

    def _print_qr_info(self):
        """Print QR code access information."""
        local_ip = get_local_ip()
        url = f"http://{local_ip}:{self.port}"
        
        print(f"📱 Web Dashboard: {url}")
        print(f"🔗 QR Code: {url}/qr")
        print("   Scan with your phone to access the dashboard!")

    def stop(self):
        """Stop the web server."""
        self.running = False


# ── Dashboard HTML Template ───────────────────────────────────────────────────
DASHBOARD_HTML = '''
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>🏋️ Fitness Coach - Jetson</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    
    body {
      font-family: 'Segoe UI', sans-serif;
      background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
      color: white;
      min-height: 100vh;
      padding: 10px;
    }
    
    .container {
      max-width: 1200px;
      margin: 0 auto;
    }
    
    .header {
      text-align: center;
      margin-bottom: 20px;
      padding: 20px;
      background: rgba(0,0,0,0.3);
      border-radius: 10px;
    }
    
    .title {
      font-size: 2.5rem;
      font-weight: bold;
      margin-bottom: 10px;
    }
    
    .status-bar {
      display: flex;
      justify-content: center;
      gap: 20px;
      flex-wrap: wrap;
    }
    
    .status-item {
      display: flex;
      align-items: center;
      gap: 8px;
      background: rgba(255,255,255,0.1);
      padding: 8px 15px;
      border-radius: 20px;
      font-size: 0.9rem;
    }
    
    .status-dot {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: #ff4444;
    }
    
    .status-dot.online { background: #00ff88; }
    
    .main-grid {
      display: grid;
      grid-template-columns: 1fr 300px;
      gap: 20px;
      margin-bottom: 20px;
    }
    
    @media (max-width: 768px) {
      .main-grid {
        grid-template-columns: 1fr;
      }
    }
    
    .video-section {
      background: rgba(0,0,0,0.4);
      border-radius: 15px;
      padding: 20px;
    }
    
    .video-container {
      position: relative;
      width: 100%;
      max-width: 640px;
      margin: 0 auto;
      border-radius: 10px;
      overflow: hidden;
      background: #000;
    }
    
    .video-stream {
      width: 100%;
      height: auto;
      display: block;
    }
    
    .stats-panel {
      background: rgba(0,0,0,0.4);
      border-radius: 15px;
      padding: 20px;
    }
    
    .rep-counter {
      text-align: center;
      margin-bottom: 30px;
    }
    
    .rep-number {
      font-size: 4rem;
      font-weight: bold;
      color: #00ff88;
      text-shadow: 0 0 20px rgba(0,255,136,0.5);
    }
    
    .rep-label {
      font-size: 1.2rem;
      opacity: 0.8;
      margin-top: 5px;
    }
    
    .exercise-badge {
      background: linear-gradient(45deg, #ff6b6b, #ee5a24);
      padding: 10px 20px;
      border-radius: 25px;
      font-weight: bold;
      text-align: center;
      margin-bottom: 20px;
      font-size: 1.1rem;
    }
    
    .phase-badge {
      padding: 8px 15px;
      border-radius: 20px;
      font-weight: bold;
      text-align: center;
      margin-bottom: 20px;
    }
    
    .phase-idle { background: #6c757d; }
    .phase-down { background: #17a2b8; }
    .phase-up { background: #28a745; }
    .phase-hold { background: #ffc107; color: #000; }
    
    .controls {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 20px;
    }
    
    .btn {
      padding: 12px;
      border: none;
      border-radius: 8px;
      font-weight: bold;
      cursor: pointer;
      transition: all 0.3s;
      font-size: 0.9rem;
    }
    
    .btn-primary { background: #007bff; color: white; }
    .btn-success { background: #28a745; color: white; }
    .btn-warning { background: #ffc107; color: #000; }
    .btn-danger { background: #dc3545; color: white; }
    
    .btn:hover { transform: translateY(-2px); }
    .btn:active { transform: translateY(0); }
    
    .angles-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 20px;
    }
    
    .angle-item {
      background: rgba(255,255,255,0.1);
      padding: 10px;
      border-radius: 8px;
      text-align: center;
    }
    
    .angle-label {
      font-size: 0.8rem;
      opacity: 0.7;
      margin-bottom: 5px;
    }
    
    .angle-value {
      font-size: 1.2rem;
      font-weight: bold;
      color: #ffc107;
    }
    
    .error-card {
      background: linear-gradient(45deg, #dc3545, #c82333);
      padding: 15px;
      border-radius: 10px;
      margin-bottom: 20px;
      display: none;
      text-align: center;
      font-weight: bold;
    }
    
    .exercise-selector {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 20px;
    }
    
    .pulse {
      animation: pulse 0.6s ease-in-out;
    }
    
    @keyframes pulse {
      0%, 100% { transform: scale(1); }
      50% { transform: scale(1.1); }
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="title">🏋️ FITNESS COACH</div>
      <div class="status-bar">
        <div class="status-item">
          <span class="status-dot" id="serverDot"></span>
          <span id="serverLabel">Jetson</span>
        </div>
        <div class="status-item">
          <span class="status-dot" id="aiDot"></span>
          <span id="aiLabel">AI Model</span>
        </div>
      </div>
    </div>
    
    <div class="main-grid">
      <div class="video-section">
        <div class="video-container">
          <img src="/video_feed" alt="Live Feed" class="video-stream" />
        </div>
      </div>
      
      <div class="stats-panel">
        <div class="rep-counter">
          <div class="rep-number" id="repCount">0</div>
          <div class="rep-label">REPETITIONS</div>
        </div>
        
        <div class="exercise-badge" id="exerciseBadge">SQUAT</div>
        <div class="phase-badge phase-idle" id="phaseBadge">IDLE</div>
        
        <div class="error-card" id="errorCard">
          <div id="errorText">No errors</div>
        </div>
        
        <div class="controls">
          <button class="btn btn-success" onclick="sendCmd('lock')">🔒 LOCK</button>
          <button class="btn btn-warning" onclick="sendCmd('unlock')">🔓 UNLOCK</button>
          <button class="btn btn-danger" onclick="sendCmd('reset')">🔄 RESET</button>
          <button class="btn btn-primary" onclick="location.reload()">📊 REFRESH</button>
        </div>
        
        <div class="angles-grid">
          <div class="angle-item">
            <div class="angle-label">AVG KNEE</div>
            <div class="angle-value" id="ang-avg_knee">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">LEFT HIP</div>
            <div class="angle-value" id="ang-left_hip">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">RIGHT HIP</div>
            <div class="angle-value" id="ang-right_hip">—</div>
          </div>
          <div class="angle-item">
            <div class="angle-label">BACK</div>
            <div class="angle-value" id="ang-back">—</div>
          </div>
        </div>
        
        <div class="exercise-selector">
          <button class="btn btn-primary" onclick="setExercise('squat')">SQUAT</button>
          <button class="btn btn-primary" onclick="setExercise('pushup')">PUSHUP</button>
          <button class="btn btn-primary" onclick="setExercise('lunge')">LUNGE</button>
          <button class="btn btn-primary" onclick="setExercise('plank')">PLANK</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    let prevRepCount = 0;

    // ── SSE connection ─────────────────────────────────────────────────
    function connectSSE() {
      const evtSource = new EventSource('/stream');

      evtSource.onopen = () => {
        setServerStatus(true);
      };

      evtSource.onerror = () => {
        setServerStatus(false);
        setTimeout(connectSSE, 3000);
        evtSource.close();
      };

      evtSource.onmessage = (e) => {
        try {
          const d = JSON.parse(e.data);
          updateDashboard(d);
        } catch (_) {}
      };
    }

    // ── Dashboard update ───────────────────────────────────────────────
    function updateDashboard(d) {
      // Rep counter with animation
      const repEl = document.getElementById('repCount');
      if (d.rep_count !== prevRepCount) {
        repEl.classList.remove('pulse');
        void repEl.offsetWidth;
        repEl.classList.add('pulse');
        prevRepCount = d.rep_count;
      }
      repEl.textContent = d.rep_count;

      // Exercise
      document.getElementById('exerciseBadge').textContent = d.exercise.toUpperCase();

      // Phase
      const phaseEl = document.getElementById('phaseBadge');
      phaseEl.textContent = (d.phase || 'IDLE').toUpperCase();
      phaseEl.className = 'phase-badge phase-' + (d.phase || 'idle').toLowerCase();

      // Errors
      const errorCard = document.getElementById('errorCard');
      if (d.errors && d.errors.length > 0) {
        errorCard.style.display = 'block';
        document.getElementById('errorText').textContent =
          d.errors.map(e => e.replace(/_/g, ' ').toUpperCase()).join(' | ');
      } else {
        errorCard.style.display = 'none';
      }

      // Angles
      const angleKeys = ['avg_knee', 'left_hip', 'right_hip', 'back'];
      angleKeys.forEach(key => {
        const el = document.getElementById('ang-' + key);
        if (el) {
          const val = d.angles && d.angles[key];
          el.textContent = (val !== undefined && val !== null) ? Math.round(val) + '°' : '—';
        }
      });
    }

    // ── Commands ───────────────────────────────────────────────────────
    function sendCmd(cmd) {
      fetch('/api/command', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ cmd })
      }).catch(() => {});
    }

    function setExercise(exercise) {
      fetch('/api/command', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ cmd: 'set_exercise', exercise })
      }).catch(() => {});
    }

    // ── Status indicators ──────────────────────────────────────────────
    function setServerStatus(online) {
      const dot = document.getElementById('serverDot');
      const label = document.getElementById('serverLabel');
      dot.className = 'status-dot ' + (online ? 'online' : 'offline');
      label.textContent = online ? 'Jetson Online' : 'Jetson Offline';
    }

    function pollAiStatus() {
      fetch('/health')
        .then(r => r.json())
        .then(d => {
          const dot = document.getElementById('aiDot');
          const label = document.getElementById('aiLabel');
          dot.className = 'status-dot ' + (d.ai_model ? 'online' : 'offline');
          label.textContent = d.ai_model ? 'AI Ready ✓' : 'AI Loading...';
        })
        .catch(() => {});
    }

    // ── Init ───────────────────────────────────────────────────────────
    connectSSE();
    setInterval(pollAiStatus, 5000);
    pollAiStatus();
  </script>
</body>
</html>
'''