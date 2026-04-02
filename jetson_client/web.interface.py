"""
WEB_INTERFACE.PY - Flask web dashboard for FitnessCoach V2
Serves a mobile-friendly UI on port 8080 accessible via QR code
Jetson Nano: phone/tablet scans QR → lock-in → exercise → live dashboard → summary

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
    """Thread-safe shared state between main loop and web interface"""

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
        self._lock = threading.Lock()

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
        """Called by main loop – returns pending command and clears it."""
        with self._lock:
            cmd = self.pending_command
            self.pending_command = None
            return cmd


# ── HTML Templates ─────────────────��───────────────────────────────────────────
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
  .btn-red:hover { background: #cc0000; }
  .btn-gray { background: #333; color: #eee; }
  .btn-gray:hover { background: #444; }
  .btn-blue { background: #0066ff; color: #fff; }
  .btn-blue:hover { background: #0044cc; }
  .btn-sm {
    display: inline-block; width: auto; padding: 10px 20px;
    font-size: 1em; margin: 6px 4px;
  }
  .card {
    background: #1e1e1e; border-radius: 14px;
    padding: 18px; margin: 10px 0;
    width: 100%; max-width: 420px;
  }
  .card-label { color: #aaa; font-size: 0.85em; text-transform: uppercase; margin-bottom: 6px; }
  .big-number { font-size: 5em; font-weight: bold; color: #00ff88; text-align: center; }
  .phase-badge {
    display: inline-block; padding: 6px 18px;
    border-radius: 20px; font-weight: bold; font-size: 1.1em;
    background: #333; color: #fff; margin: 6px 0;
  }
  .phase-asc  { background: #00ff88; color: #111; }
  .phase-desc { background: #ffaa00; color: #111; }
  .phase-top  { background: #00aaff; color: #111; }
  .phase-bot  { background: #ff4444; color: #fff; }
  .angle-row { display: flex; justify-content: space-between; padding: 4px 0; border-bottom: 1px solid #2a2a2a; }
  .error-tag {
    display: inline-block; background: #ff4444;
    color: #fff; padding: 4px 12px; border-radius: 12px;
    margin: 4px; font-size: 0.9em;
  }
  .feedback-box {
    background: #0d2a1a; border-left: 4px solid #00ff88;
    padding: 12px; border-radius: 8px; font-style: italic; color: #ccc;
  }
  .stat-row { display: flex; justify-content: space-around; margin: 10px 0; }
  .stat-item { text-align: center; }
  .stat-val  { font-size: 2em; font-weight: bold; color: #00ff88; }
  .stat-lbl  { font-size: 0.8em; color: #aaa; text-transform: uppercase; }
  .eval-box  { background: #1a1a2e; border-left: 4px solid #00aaff; padding: 14px; border-radius: 8px; color: #ccc; line-height: 1.6; }
  .timer     { font-size: 1.2em; color: #aaa; text-align: center; }
  .status-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #2a2a2a; align-items: center; }
  .badge-on  { background: #00ff88; color: #111; padding: 3px 10px; border-radius: 10px; font-size: 0.85em; font-weight: bold; }
  .badge-off { background: #555; color: #aaa; padding: 3px 10px; border-radius: 10px; font-size: 0.85em; }
  .controls-row { display: flex; flex-wrap: wrap; justify-content: center; margin: 8px 0; }
</style>
"""

_LANDING_HTML = (
    "<!DOCTYPE html><html><head><title>FitnessCoach V2</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>🏋️ FitnessCoach V2</h1>
  <h2>Stand in front of the camera, then press Lock In</h2>
  <div style="margin:16px auto;max-width:360px;border-radius:12px;overflow:hidden;border:2px solid #333;">
    <img src="/video_feed" style="width:100%;display:block;" alt="Camera feed"
         onerror="this.style.opacity='0.3';this.alt='Camera starting...'">
  </div>
  <form action="/lockin" method="POST">
    <button class="btn" type="submit">🔒 LOCK IN</button>
  </form>
  <a href="/status" class="btn btn-gray" style="margin-top:6px;font-size:1em;padding:12px;">⚙️ System Status</a>
  {% if qr_available %}
  <div style="margin-top:20px;text-align:center;">
    <div style="color:#555;font-size:0.8em;margin-bottom:8px;">Share this dashboard:</div>
    <img src="/static/qr.png" style="width:140px;height:140px;border-radius:8px;background:#fff;padding:4px;" alt="QR code">
    <div style="color:#444;font-size:0.75em;margin-top:6px;">{{ url }}</div>
  </div>
  {% endif %}
</body></html>"""
)

_EXERCISE_HTML = (
    "<!DOCTYPE html><html><head><title>Choose Exercise</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>You're Locked In!</h1>
  <h2>Choose your exercise:</h2>
  <form action="/exercise" method="POST">
    <button class="btn" name="exercise" value="squat"  type="submit">🦵 SQUAT</button>
    <button class="btn" name="exercise" value="pushup" type="submit">💪 PUSH-UP</button>
  </form>
</body></html>"""
)

_SESSION_HTML = (
    "<!DOCTYPE html><html><head><title>Session</title>"
    + _BASE_CSS
    + """
<script>
function fmt(s) {
  var m = Math.floor(s/60), sec = s%60;
  return (m<10?'0':'')+m+':'+(sec<10?'0':'')+sec;
}
function phaseClass(p) {
  p = (p||'').toLowerCase();
  if (p.includes('asc'))  return 'phase-asc';
  if (p.includes('desc')) return 'phase-desc';
  if (p === 'top')        return 'phase-top';
  if (p === 'bottom' || p === 'bot') return 'phase-bot';
  return '';
}
async function fetchState() {
  try {
    var r = await fetch('/api/state');
    var d = await r.json();
    document.getElementById('reps').textContent = d.reps;
    var pb = document.getElementById('phase-badge');
    pb.textContent = (d.phase||'idle').toUpperCase();
    pb.className   = 'phase-badge ' + phaseClass(d.phase);
    document.getElementById('timer').textContent = fmt(d.session_elapsed);
    document.getElementById('fps-val').textContent = d.fps + ' FPS';
    // angles
    var al = document.getElementById('angles-list');
    al.innerHTML = '';
    var names = {avg_knee:'Knee avg',avg_elbow:'Elbow avg',left_hip:'Hip L',right_hip:'Hip R',back:'Back'};
    for (var k in d.angles) {
      var row = document.createElement('div');
      row.className = 'angle-row';
      row.innerHTML = '<span>'+(names[k]||k)+'</span><span><b>'+d.angles[k]+'°</b></span>';
      al.appendChild(row);
    }
    if (d.last_feedback) document.getElementById('feedback').textContent = d.last_feedback;
    // errors
    var el = document.getElementById('errors-list');
    el.innerHTML = '';
    (d.errors||[]).forEach(function(e) {
      var t = document.createElement('span');
      t.className = 'error-tag';
      t.textContent = e.replace(/_/g,' ').toUpperCase();
      el.appendChild(t);
    });
    document.getElementById('ex-label').textContent = (d.exercise||'squat').toUpperCase();
  } catch(e) {}
}
setInterval(fetchState, 500);
window.onload = fetchState;

async function sendCommand(cmd) {
  try {
    var r = await fetch('/api/command', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({command: cmd})
    });
    var d = await r.json();
    console.log('Command result:', d);
  } catch(e) { console.error(e); }
}

async function endSession() {
  document.getElementById('end-btn').disabled  = true;
  document.getElementById('end-btn').textContent = 'Ending...';
  var r = await fetch('/api/end_session', {method:'POST'});
  window.location = '/summary';
}
</script>
</head><body>
  <div style="display:flex;justify-content:space-between;align-items:center;width:100%;max-width:420px;margin-bottom:10px;">
    <h1 id="ex-label" style="margin:0;font-size:1.6em;">SQUAT</h1>
    <div>
      <span class="timer" id="timer" style="font-size:1.2em;">00:00</span>
      <div style="font-size:0.75em;color:#555;text-align:right;" id="fps-val">0 FPS</div>
    </div>
  </div>
  <div class="card" style="text-align:center;">
    <div class="card-label">REPS</div>
    <div class="big-number" id="reps">0</div>
    <span class="phase-badge" id="phase-badge">IDLE</span>
  </div>
  <div class="card" id="angles-card">
    <div class="card-label">Joint Angles</div>
    <div id="angles-list"><span style="color:#555">Waiting for pose...</span></div>
  </div>
  <div class="card">
    <div class="card-label">Coach Says</div>
    <div class="feedback-box" id="feedback">Ready — start your exercise!</div>
  </div>
  <div class="card">
    <div class="card-label">Active Errors</div>
    <div id="errors-list"><span style="color:#555">None detected</span></div>
  </div>
  <!-- Controls -->
  <div class="card">
    <div class="card-label">Controls</div>
    <div class="controls-row">
      <button class="btn btn-gray btn-sm" onclick="sendCommand('reset')">↺ Reset Reps</button>
      <button class="btn btn-blue btn-sm" onclick="sendCommand('switch_exercise')">⇄ Switch Exercise</button>
      <button class="btn btn-gray btn-sm" onclick="sendCommand('unlock')">🔓 Unlock</button>
    </div>
  </div>
  <button class="btn btn-red" id="end-btn" onclick="endSession()" style="margin-top:16px;">⏹ End Session</button>
</body></html>"""
)

_SUMMARY_HTML = (
    "<!DOCTYPE html><html><head><title>Session Summary</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>Session Complete! 🎉</h1>
  <div class="stat-row">
    <div class="stat-item"><div class="stat-val">{{ reps }}</div><div class="stat-lbl">Reps</div></div>
    <div class="stat-item"><div class="stat-val">{{ duration }}</div><div class="stat-lbl">Duration</div></div>
  </div>
  {% if errors %}
  <div class="card">
    <div class="card-label">Errors Detected</div>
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

_STATUS_HTML = (
    "<!DOCTYPE html><html><head><title>System Status</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>⚙️ System Status</h1>
  <div class="card">
    <div class="card-label">Hardware</div>
    <div class="status-row"><span>TTS Backend</span><span class="badge-on">{{ tts }}</span></div>
    <div class="status-row"><span>Bluetooth Audio</span>
      {% if bt %}<span class="badge-on">Connected</span>{% else %}<span class="badge-off">Off</span>{% endif %}
    </div>
    <div class="status-row"><span>LCD Display</span>
      {% if lcd %}<span class="badge-on">On</span>{% else %}<span class="badge-off">Off</span>{% endif %}
    </div>
  </div>
  <div class="card">
    <div class="card-label">Session</div>
    <div class="status-row"><span>Active</span>
      {% if active %}<span class="badge-on">Yes</span>{% else %}<span class="badge-off">No</span>{% endif %}
    </div>
    <div class="status-row"><span>Exercise</span><span>{{ exercise.upper() }}</span></div>
    <div class="status-row"><span>Reps</span><span>{{ reps }}</span></div>
  </div>
  <a href="/" class="btn btn-gray" style="margin-top:20px;">← Back</a>
</body></html>"""
)


# ── WebInterface ───────────────────────────────────────────────────────────────
class WebInterface:
    """Runs Flask web server in a background daemon thread"""

    def __init__(self, app_state: AppState, person_tracker=None,
                 biomechanics=None, pc_server_url: str = None):
        global PC_SERVER_URL
        self.app_state      = app_state
        self.person_tracker = person_tracker
        self.biomechanics   = biomechanics
        self._url           = ""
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

        @app.route('/')
        def landing():
            return render_template_string(
                _LANDING_HTML,
                qr_available=_QRCODE_AVAILABLE,
                url=self._url
            )

        @app.route('/lockin', methods=['POST'])
        def lockin():
            state.update(locked=True, session_start=time.time())
            state.reset_session()
            return redirect(url_for('exercise'))

        @app.route('/exercise', methods=['GET', 'POST'])
        def exercise():
            if request.method == 'POST':
                ex = request.form.get('exercise', 'squat')
                state.update(exercise=ex, reps=0, phase='idle',
                             session_start=time.time(), session_active=True)
                return redirect(url_for('session'))
            return _EXERCISE_HTML

        @app.route('/session')
        def session():
            return _SESSION_HTML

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

            evaluation = f"Great session! {reps} reps completed. Keep it up!"
            try:
                r = _requests.post(
                    f"{PC_SERVER_URL}/evaluate",
                    json={
                        'exercise':         exercise,
                        'total_reps':       reps,
                        'errors':           errors,
                        'duration_minutes': round(elapsed / 60, 1),
                    },
                    timeout=10
                )
                if r.status_code == 200:
                    evaluation = r.json().get('evaluation', evaluation)
            except Exception as e:
                print(f"[WEB] PC evaluate error: {e}")

            state.update(final_evaluation=evaluation, session_active=False, locked=False)
            if self.person_tracker and hasattr(self.person_tracker, 'unlock'):
                self.person_tracker.unlock()
            if self.biomechanics and hasattr(self.biomechanics, 'reset'):
                self.biomechanics.reset()
            return jsonify({'ok': True, 'evaluation': evaluation})

        @app.route('/summary')
        def summary():
            d       = state.to_dict()
            elapsed = d['session_elapsed']
            mins    = elapsed // 60
            secs    = elapsed % 60
            return render_template_string(
                _SUMMARY_HTML,
                reps=d['reps'],
                duration=f"{mins:02d}:{secs:02d}",
                errors=list(state.session_errors_seen),
                evaluation=state.final_evaluation or "Great effort! Keep pushing yourself!",
            )

        @app.route('/video_feed')
        def video_feed():
            return Response(
                self._gen_frames(),
                mimetype='multipart/x-mixed-replace; boundary=frame'
            )

        @app.route('/static/qr.png')
        def qr_png():
            if _QRCODE_AVAILABLE and self._url:
                img = qrcode.make(self._url)
                buf = io.BytesIO()
                img.save(buf, format='PNG')
                buf.seek(0)
                return Response(buf.read(), mimetype='image/png')
            return Response(b'', status=404)

    # ── MJPEG generator ────────────────────────────────────────────────────────
    def _gen_frames(self):
        while True:
            frame = self.app_state.current_frame
            if frame is None or not _CV2_AVAILABLE:
                time.sleep(0.05)
                continue
            try:
                ret, buf = cv2.imencode(
                    '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 60]
                )
                if ret:
                    yield (
                        b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
                        + buf.tobytes()
                        + b'\r\n'
                    )
            except Exception:
                pass
            time.sleep(0.05)

    # ── Start ──────────────────────────────────────────────────────────────────
    def start(self, port: int = 8080) -> str:
        ip        = get_local_ip()
        self._url = f"http://{ip}:{port}"
        print(f"🌐 Web dashboard : {self._url}")

        import logging
        logging.getLogger('werkzeug').setLevel(logging.ERROR)

        t = threading.Thread(
            target=self.flask_app.run,
            kwargs={
                'host': '0.0.0.0', 'port': port,
                'debug': False, 'use_reloader': False, 'threaded': True,
            },
            daemon=True
        )
        t.start()
        return self._url

    def stop(self):
        print("🛑 WebInterface stopped")