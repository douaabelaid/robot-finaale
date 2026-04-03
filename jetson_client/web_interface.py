"""
WEB_INTERFACE.PY - Flask web dashboard for FitnessCoach V2
Serves a mobile-friendly UI on port 8080 accessible via QR code.
Flow: phone scans QR → lock-in → pick exercise → live dashboard → summary

pip install flask qrcode[pil] pillow requests
"""

import threading
import time
import socket
import os
import io
import requests as _requests
from flask import Flask, Response, redirect, url_for, request, jsonify, render_template_string

try:
    import qrcode
    _QRCODE_AVAILABLE = True
except ImportError:
    _QRCODE_AVAILABLE = False

try:
    import cv2
    _CV2_AVAILABLE = True
except ImportError:
    _CV2_AVAILABLE = False


PC_SERVER_URL = "http://127.0.0.1:5000"


def get_local_ip() -> str:
    """Return the LAN IP of the Jetson (used to build the QR code URL)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ── AppState ───────────────────────────────────────────────────────────────────
class AppState:
    """Thread-safe shared state between main loop and web interface."""

    def __init__(self):
        self.locked               = False
        self.exercise             = 'squat'
        self.reps                 = 0
        self.phase                = 'idle'
        self.angles               = {}
        self.errors               = []
        self.last_feedback        = ''
        self.session_start        = None
        self.session_active       = False
        self.session_errors_seen  = []
        self.final_evaluation     = ''
        self.current_frame        = None
        # Extended fields
        self.fps                  = 0.0
        self.num_detections       = 0
        self.streaming            = False
        self.pending_command      = None   # set by web, consumed by main loop
        self.tts_backend          = 'none'
        self.bt_connected         = False
        self.lcd_enabled          = False
        self._lock                = threading.Lock()

    def update(self, **kwargs):
        with self._lock:
            for k, v in kwargs.items():
                if k == 'errors' and isinstance(v, list):
                    for e in v:
                        if e not in self.session_errors_seen:
                            self.session_errors_seen.append(e)
                if hasattr(self, k):
                    setattr(self, k, v)

    def to_dict(self) -> dict:
        with self._lock:
            elapsed = int(time.time() - self.session_start) if self.session_start else 0
            phase = self.phase
            if hasattr(phase, 'value'):
                phase = phase.value
            return {
                'locked':          self.locked,
                'exercise':        self.exercise,
                'reps':            self.reps,
                'phase':           str(phase) if phase else 'idle',
                'angles':          {k: round(v, 1) for k, v in self.angles.items()
                                    if isinstance(v, (int, float))},
                'errors':          list(self.errors),
                'last_feedback':   self.last_feedback,
                'session_elapsed': elapsed,
                'session_active':  self.session_active,
                'fps':             round(self.fps, 1),
                'num_detections':  self.num_detections,
                'streaming':       self.streaming,
            }

    def reset_session(self):
        with self._lock:
            self.reps                = 0
            self.phase               = 'idle'
            self.angles              = {}
            self.errors              = []
            self.last_feedback       = ''
            self.session_start       = time.time()
            self.session_active      = True
            self.session_errors_seen = []
            self.final_evaluation    = ''

    def consume_command(self):
        """Called by main loop – returns pending command then clears it."""
        with self._lock:
            cmd = self.pending_command
            self.pending_command = None
            return cmd


# ── Shared CSS injected into every page ───────────────────────────────────────
_BASE_CSS = """
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #111; color: #eee;
    font-family: 'Segoe UI', Arial, sans-serif;
    display: flex; flex-direction: column;
    align-items: center; min-height: 100vh; padding: 20px;
  }
  h1 { color: #00ff88; font-size: 2em; margin-bottom: 10px; text-align: center; }
  h2 { color: #aaa; font-size: 1.2em; margin-bottom: 20px; text-align: center; }
  .btn {
    display: block; width: 100%; max-width: 360px;
    padding: 18px; margin: 10px auto;
    background: #00ff88; color: #111;
    border: none; border-radius: 14px;
    font-size: 1.3em; font-weight: bold;
    cursor: pointer; text-decoration: none; text-align: center;
  }
  .btn:hover { background: #00cc70; }
  .btn-red  { background: #ff4444; color: #fff; }
  .btn-red:hover  { background: #cc0000; }
  .btn-gray { background: #333; color: #eee; }
  .btn-gray:hover { background: #444; }
  .btn-blue { background: #0066ff; color: #fff; }
  .btn-blue:hover { background: #0044cc; }
  .btn-sm   { font-size: 1em; padding: 12px; }
  .card {
    background: #1c1c1c; border-radius: 16px;
    padding: 18px; margin: 10px 0;
    width: 100%; max-width: 420px;
  }
  .card-label { color: #888; font-size: 0.8em; text-transform: uppercase;
                letter-spacing: 1px; margin-bottom: 8px; }
  .big-number { font-size: 4em; font-weight: bold; color: #00ff88;
                text-align: center; line-height: 1; }
  .phase-badge {
    display: inline-block; padding: 4px 14px;
    border-radius: 20px; font-size: 0.85em; font-weight: bold;
    background: #333; color: #ffaa00; margin-top: 6px;
  }
  .error-tag {
    display: inline-block; background: #ff4444; color: #fff;
    border-radius: 8px; padding: 3px 10px;
    font-size: 0.8em; margin: 3px 2px;
  }
  .feedback-box {
    background: #222; border-left: 4px solid #00ff88;
    padding: 10px 14px; border-radius: 8px;
    font-size: 1em; color: #ccc; min-height: 40px;
  }
  .eval-box {
    background: #1a2a1a; border-left: 4px solid #00ff88;
    padding: 12px 16px; border-radius: 10px;
    color: #ddd; font-size: 1em; line-height: 1.5;
  }
  .stat-row   { display: flex; gap: 16px; justify-content: center; flex-wrap: wrap; }
  .stat-item  { background: #1c1c1c; border-radius: 14px; padding: 18px 28px;
                text-align: center; min-width: 110px; }
  .stat-val   { font-size: 2.2em; font-weight: bold; color: #00ff88; }
  .stat-lbl   { color: #888; font-size: 0.8em; margin-top: 4px; }
  .controls-row { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; }
  .status-row { display: flex; justify-content: space-between; padding: 8px 0;
                border-bottom: 1px solid #2a2a2a; }
  .status-row:last-child { border-bottom: none; }
  .badge-on  { color: #00ff88; font-weight: bold; }
  .badge-off { color: #666; }
  .live-dot  { display: inline-block; width: 10px; height: 10px;
               border-radius: 50%; background: #ff4444; margin-right: 6px; }
  .live-dot.on { background: #00ff88; animation: pulse 1.2s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
  .qr-img { max-width: 220px; border-radius: 12px; background: #fff;
            padding: 10px; margin: 16px auto; display: block; }
  .url-box { background: #1c1c1c; border-radius: 10px; padding: 10px 16px;
             color: #00ff88; font-size: 0.95em; text-align: center;
             word-break: break-all; margin: 8px auto; max-width: 360px; }
  .angle-row { display: flex; justify-content: space-between;
               padding: 6px 0; border-bottom: 1px solid #222; }
  .angle-row:last-child { border-bottom: none; }
  .angle-val { font-size: 1.1em; font-weight: bold; color: #00aaff; }
</style>
"""

# ── Landing page ───────────────────────────────────────────────────────────────
_LANDING_HTML = (
    "<!DOCTYPE html><html><head><title>🏋️ Fitness Coach</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>🏋️ Fitness Coach</h1>
  <h2>AI-powered exercise tracking</h2>
  {% if url %}
  <div class="url-box">{{ url }}</div>
  {% endif %}
  {% if qr_available and url %}
  <img class="qr-img" src="/qr" alt="QR Code">
  <p style="color:#555;font-size:0.8em;text-align:center;margin-bottom:16px;">
    Scan with another device
  </p>
  {% endif %}
  <form action="/lockin" method="post">
    <button class="btn" type="submit">🚀 Start Session</button>
  </form>
  <a href="/status" class="btn btn-gray">⚙️ System Status</a>
</body></html>"""
)

# ── Exercise picker ────────────────────────────────────────────────────────────
_EXERCISE_HTML = (
    "<!DOCTYPE html><html><head><title>Choose Exercise</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>Choose Exercise</h1>
  <h2>What are you training today?</h2>
  <form action="/exercise" method="post">
    <button class="btn" name="exercise" value="squat" type="submit">🦵 Squat</button>
    <button class="btn btn-blue" name="exercise" value="pushup" type="submit">💪 Push-up</button>
  </form>
  <a href="/" class="btn btn-gray" style="margin-top:20px;">← Back</a>
</body></html>"""
)

# ── Live session dashboard ─────────────────────────────────────────────────────
_SESSION_HTML = (
    "<!DOCTYPE html><html><head><title>Live Session</title>"
    + _BASE_CSS
    + """</head><body>
  <!-- Header bar -->
  <div style="display:flex;align-items:center;justify-content:space-between;
              width:100%;max-width:420px;margin-bottom:8px;">
    <h1 style="margin:0;font-size:1.4em;" id="exercise-title">SQUAT</h1>
    <span style="font-size:0.85em;">
      <span class="live-dot" id="live-dot"></span>
      <span id="live-label" style="color:#888;">Connecting…</span>
    </span>
  </div>

  <!-- Rep counter + phase -->
  <div class="card" style="text-align:center;">
    <div class="card-label">Repetitions</div>
    <div class="big-number" id="reps">0</div>
    <span class="phase-badge" id="phase-badge">IDLE</span>
  </div>

  <!-- Angles -->
  <div class="card" id="angles-card">
    <div class="card-label">Joint Angles</div>
    <div id="angles-list"><span style="color:#555">Waiting for pose…</span></div>
  </div>

  <!-- Coach feedback -->
  <div class="card">
    <div class="card-label">Coach Says</div>
    <div class="feedback-box" id="feedback">Ready — start your exercise!</div>
  </div>

  <!-- Active errors -->
  <div class="card">
    <div class="card-label">Active Errors</div>
    <div id="errors-list"><span style="color:#555">None detected</span></div>
  </div>

  <!-- Session timer + FPS -->
  <div class="card">
    <div class="card-label">Session Info</div>
    <div class="status-row"><span>Elapsed</span><span id="elapsed">0:00</span></div>
    <div class="status-row"><span>FPS</span><span id="fps">—</span></div>
    <div class="status-row"><span>People in frame</span><span id="detections">—</span></div>
  </div>

  <!-- Controls -->
  <div class="card">
    <div class="card-label">Controls</div>
    <div class="controls-row">
      <button class="btn btn-gray btn-sm" onclick="sendCommand('reset')">↺ Reset</button>
      <button class="btn btn-blue btn-sm" onclick="sendCommand('switch_exercise')">⇄ Switch</button>
      <button class="btn btn-gray btn-sm" onclick="sendCommand('unlock')">🔓 Unlock</button>
    </div>
  </div>

  <button class="btn btn-red" id="end-btn" onclick="endSession()" style="margin-top:16px;">
    ⏹ End Session
  </button>

<script>
  const ANGLE_LABELS = {
    avg_knee:  'Knee avg',
    avg_elbow: 'Elbow avg',
    left_hip:  'Hip L',
    right_hip: 'Hip R',
    back:      'Back',
  };

  function fmtTime(s) {
    const m = Math.floor(s / 60);
    return m + ':' + String(Math.floor(s % 60)).padStart(2, '0');
  }

  function sendCommand(cmd) {
    fetch('/api/command', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({command: cmd})
    });
  }

  function endSession() {
    document.getElementById('end-btn').disabled = true;
    fetch('/api/end_session', {method: 'POST'})
      .then(r => r.json())
      .then(d => { window.location.href = '/summary'; })
      .catch(() => { window.location.href = '/summary'; });
  }

  function poll() {
    fetch('/api/state')
      .then(r => r.json())
      .then(d => {
        // Rep counter
        document.getElementById('reps').textContent = d.reps;

        // Exercise title
        document.getElementById('exercise-title').textContent =
          (d.exercise || 'squat').toUpperCase();

        // Phase badge
        const badge = document.getElementById('phase-badge');
        badge.textContent = (d.phase || 'idle').toUpperCase();
        badge.style.color = ['top','ascending'].includes(d.phase) ? '#00ff88' : '#ffaa00';

        // Live indicator
        const dot   = document.getElementById('live-dot');
        const label = document.getElementById('live-label');
        if (d.streaming) {
          dot.classList.add('on');
          label.textContent = 'LIVE';
          label.style.color = '#00ff88';
        } else {
          dot.classList.remove('on');
          label.textContent = 'No stream';
          label.style.color = '#888';
        }

        // Angles
        const angleDiv = document.getElementById('angles-list');
        const entries  = Object.entries(d.angles || {});
        if (entries.length) {
          angleDiv.innerHTML = entries.map(([k, v]) =>
            `<div class="angle-row">
               <span>${ANGLE_LABELS[k] || k}</span>
               <span class="angle-val">${v.toFixed(0)}°</span>
             </div>`
          ).join('');
        } else {
          angleDiv.innerHTML = '<span style="color:#555">Waiting for pose…</span>';
        }

        // Feedback
        if (d.last_feedback)
          document.getElementById('feedback').textContent = d.last_feedback;

        // Errors
        const errDiv = document.getElementById('errors-list');
        if (d.errors && d.errors.length) {
          errDiv.innerHTML = d.errors.map(e =>
            `<span class="error-tag">${e.replace(/_/g,' ').toUpperCase()}</span>`
          ).join('');
        } else {
          errDiv.innerHTML = '<span style="color:#555">None detected</span>';
        }

        // Session info
        document.getElementById('elapsed').textContent    = fmtTime(d.session_elapsed || 0);
        document.getElementById('fps').textContent        = d.fps || '—';
        document.getElementById('detections').textContent = d.num_detections ?? '—';
      })
      .catch(() => {});
  }

  // Poll every 800 ms
  poll();
  setInterval(poll, 800);
</script>
</body></html>"""
)

# ── Session summary ────────────────────────────────────────────────────────────
_SUMMARY_HTML = (
    "<!DOCTYPE html><html><head><title>Session Summary</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>Session Complete! 🎉</h1>
  <div class="stat-row" style="margin:20px 0;">
    <div class="stat-item">
      <div class="stat-val">{{ reps }}</div>
      <div class="stat-lbl">Reps</div>
    </div>
    <div class="stat-item">
      <div class="stat-val">{{ duration }}</div>
      <div class="stat-lbl">Duration</div>
    </div>
    <div class="stat-item">
      <div class="stat-val">{{ exercise.upper() }}</div>
      <div class="stat-lbl">Exercise</div>
    </div>
  </div>
  {% if errors %}
  <div class="card">
    <div class="card-label">Errors Detected During Session</div>
    {% for e in errors %}
    <span class="error-tag">{{ e.replace('_',' ').upper() }}</span>
    {% endfor %}
  </div>
  {% endif %}
  <div class="card">
    <div class="card-label">AI Coach Evaluation</div>
    <div class="eval-box">{{ evaluation }}</div>
  </div>
  <a href="/" class="btn btn-gray" style="margin-top:20px;">🔁 New Session</a>
</body></html>"""
)

# ── System status page ─────────────────────────────────────────────────────────
_STATUS_HTML = (
    "<!DOCTYPE html><html><head><title>System Status</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>⚙️ System Status</h1>
  <div class="card">
    <div class="card-label">Hardware</div>
    <div class="status-row">
      <span>TTS Backend</span>
      <span class="badge-on">{{ tts }}</span>
    </div>
    <div class="status-row">
      <span>Bluetooth Audio</span>
      {% if bt %}<span class="badge-on">Connected</span>
      {% else %}<span class="badge-off">Off</span>{% endif %}
    </div>
    <div class="status-row">
      <span>LCD Display</span>
      {% if lcd %}<span class="badge-on">Enabled</span>
      {% else %}<span class="badge-off">Off</span>{% endif %}
    </div>
  </div>
  <div class="card">
    <div class="card-label">Session</div>
    <div class="status-row">
      <span>Active</span>
      {% if active %}<span class="badge-on">Yes</span>
      {% else %}<span class="badge-off">No</span>{% endif %}
    </div>
    <div class="status-row"><span>Exercise</span><span>{{ exercise.upper() }}</span></div>
    <div class="status-row"><span>Reps</span><span>{{ reps }}</span></div>
  </div>
  <a href="/" class="btn btn-gray" style="margin-top:20px;">← Back</a>
</body></html>"""
)


# ── WebInterface ───────────────────────────────────────────────────────────────
class WebInterface:
    """Runs a Flask web server in a background daemon thread on port 8080."""

    def __init__(self, app_state: AppState, person_tracker=None,
                 biomechanics=None, pc_server_url: str = None, port: int = 8080):
        global PC_SERVER_URL
        self.app_state      = app_state
        self.person_tracker = person_tracker
        self.biomechanics   = biomechanics
        self.port           = port
        self._url           = ""
        self._summary_data  = {}   # populated by /api/end_session
        if pc_server_url:
            PC_SERVER_URL = pc_server_url

        self.flask_app = Flask(__name__)
        self.flask_app.secret_key = 'fitnesscoach_secret'
        self._register_routes()

        @self.flask_app.after_request
        def add_cors(response):
            response.headers['Access-Control-Allow-Origin'] = '*'
            return response

    # ── Route registration ─────────────────────────────────────────────────────
    def _register_routes(self):
        app   = self.flask_app
        state = self.app_state

        # ── Pages ──────────────────────────────────────────────────────────────

        @app.route('/')
        def landing():
            return render_template_string(
                _LANDING_HTML,
                qr_available=_QRCODE_AVAILABLE,
                url=self._url,
            )

        @app.route('/lockin', methods=['POST'])
        def lockin():
            state.update(locked=True)
            state.reset_session()
            state.update(pending_command='lock')
            return redirect(url_for('exercise'))

        @app.route('/exercise', methods=['GET', 'POST'])
        def exercise():
            if request.method == 'POST':
                ex = request.form.get('exercise', 'squat')
                state.update(
                    exercise=ex,
                    reps=0,
                    phase='idle',
                    session_start=time.time(),
                    session_active=True,
                    pending_command=ex,       # tells main loop to switch exercise
                )
                return redirect(url_for('session'))
            return _EXERCISE_HTML

        @app.route('/session')
        def session():
            return _SESSION_HTML

        @app.route('/summary')
        def summary():
            d = self._summary_data
            return render_template_string(
                _SUMMARY_HTML,
                reps=d.get('reps', 0),
                duration=d.get('duration', '—'),
                exercise=d.get('exercise', 'squat'),
                errors=d.get('errors', []),
                evaluation=d.get('evaluation', 'Great work!'),
            )

        @app.route('/status')
        def status_page():
            d = state.to_dict()
            return render_template_string(
                _STATUS_HTML,
                tts=state.tts_backend or 'none',
                bt=state.bt_connected,
                lcd=state.lcd_enabled,
                active=d['session_active'],
                exercise=d['exercise'],
                reps=d['reps'],
            )

        # ── QR code image ──────────────────────────────────────────────────────

        @app.route('/qr')
        def qr_code():
            if not _QRCODE_AVAILABLE or not self._url:
                return Response(status=204)
            img     = qrcode.make(self._url)
            buf     = io.BytesIO()
            img.save(buf, format='PNG')
            buf.seek(0)
            return Response(buf.read(), mimetype='image/png')

        # ── REST API ───────────────────────────────────────────────────────────

        @app.route('/api/state')
        def api_state():
            return jsonify(state.to_dict())

        @app.route('/api/command', methods=['POST'])
        def api_command():
            data = request.get_json(force=True) or {}
            cmd  = data.get('command', '')
            allowed = {'lock', 'unlock', 'reset', 'squat', 'pushup', 'switch_exercise'}
            if cmd not in allowed:
                return jsonify({'ok': False, 'message': f'Unknown command: {cmd}'}), 400
            state.update(pending_command=cmd)
            return jsonify({'ok': True, 'command': cmd})

        @app.route('/api/frame_info')
        def api_frame_info():
            return jsonify({
                'fps':            state.fps,
                'num_detections': state.num_detections,
                'streaming':      state.streaming,
            })

        @app.route('/api/end_session', methods=['POST'])
        def api_end_session():
            d        = state.to_dict()
            reps     = d['reps']
            exercise = d['exercise']
            elapsed  = d['session_elapsed']
            errors   = list(state.session_errors_seen)

            mins = elapsed // 60
            secs = elapsed % 60
            duration_str = f"{mins}:{secs:02d}"

            # Try to get an AI evaluation from the PC coaching server
            evaluation = f"Great session! {reps} reps of {exercise} completed."
            try:
                resp = _requests.post(
                    f"{PC_SERVER_URL}/evaluate",
                    json={'exercise': exercise, 'reps': reps,
                          'errors': errors, 'duration_sec': elapsed},
                    timeout=5,
                )
                if resp.ok:
                    evaluation = resp.json().get('evaluation', evaluation)
            except Exception:
                pass  # fallback to default message

            state.update(
                session_active=False,
                final_evaluation=evaluation,
                pending_command='unlock',
            )

            self._summary_data = {
                'reps':       reps,
                'duration':   duration_str,
                'exercise':   exercise,
                'errors':     errors,
                'evaluation': evaluation,
            }
            return jsonify({'ok': True, 'summary': self._summary_data})

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def start(self, port: int = None) -> str:
        """Start Flask in a background daemon thread. Returns the dashboard URL."""
        if port:
            self.port = port
        ip        = get_local_ip()
        self._url = f"http://{ip}:{self.port}"

        t = threading.Thread(
            target=lambda: self.flask_app.run(
                host='0.0.0.0',
                port=self.port,
                debug=False,
                use_reloader=False,
                threaded=True,
            ),
            daemon=True,
        )
        t.start()

        print(f"🌐 Web dashboard → {self._url}")
        if _QRCODE_AVAILABLE:
            print(f"   Scan QR at {self._url}/qr  (or open URL on phone)")
        else:
            print(f"   Install qrcode for QR: pip install qrcode[pil]")
        return self._url

    def stop(self):
        """No-op – daemon thread dies with the process."""
        pass