"""
WEB_INTERFACE.PY - Flask web dashboard for FitnessCoach V2
Serves a mobile-friendly UI on port 8080 accessible via QR code.
Flow: phone scans QR → lock-in → pick exercise → live dashboard → summary

pip install flask qrcode[pil] pillow requests pyyaml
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
####new
import yaml
_cfg = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), 'config.yaml')))
PC_SERVER_URL = "http://{}:{}".format(
    _cfg.get('server', {}).get('pc_url', '127.0.0.1'),
    _cfg.get('server', {}).get('port', 5000)
)
###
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


def print_qr_square(url: str):
    """Print a square QR code in the terminal using Unicode block characters."""
    if not _QRCODE_AVAILABLE:
        print(f"   📱 Open: {url}")
        return

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()   # list of lists of bool

    # Print two rows per terminal line using upper/lower half-block characters
    # ▀ = upper half filled, ▄ = lower half filled, █ = full, ' ' = empty
    print()
    for row_idx in range(0, len(matrix), 2):
        top_row = matrix[row_idx]
        bot_row = matrix[row_idx + 1] if row_idx + 1 < len(matrix) else [False] * len(top_row)
        line = ""
        for top, bot in zip(top_row, bot_row):
            if top and bot:
                line += "█"
            elif top and not bot:
                line += "▀"
            elif not top and bot:
                line += "▄"
            else:
                line += " "
        print(f"  {line}")
    print()
    print(f"  📱 Scan above QR or open: {url}")
    print()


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

    def reset_session(self):
        with self._lock:
            self.session_errors_seen = []
            self.final_evaluation    = ''
            self.reps                = 0
            self.phase               = 'idle'
            self.errors              = []
            self.last_feedback       = ''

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


# ── HTML templates (unchanged) ─────────────────────────────────────────────────
_BASE_CSS = """<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Segoe UI',sans-serif;background:#0f0f0f;color:#f0f0f0;padding:16px;max-width:480px;margin:0 auto}
h1{font-size:1.4rem;margin-bottom:16px;color:#4ade80}
.card{background:#1a1a1a;border-radius:12px;padding:16px;margin-bottom:12px}
.card-label{font-size:.75rem;color:#888;text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px}
.big-number{font-size:5rem;font-weight:700;color:#4ade80;text-align:center;line-height:1}
.phase-badge{display:inline-block;padding:4px 14px;border-radius:20px;background:#1e3a2f;color:#4ade80;font-size:.8rem;font-weight:600;margin-top:8px}
.btn{display:block;width:100%;padding:14px;border:none;border-radius:10px;font-size:1rem;font-weight:600;cursor:pointer;text-align:center;text-decoration:none;margin-bottom:8px}
.btn-green{background:#4ade80;color:#0f0f0f}
.btn-blue{background:#3b82f6;color:#fff}
.btn-gray{background:#2a2a2a;color:#f0f0f0}
.btn-red{background:#ef4444;color:#fff}
.btn-sm{padding:10px;font-size:.85rem}
.controls-row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}
.stat-row{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px}
.stat-item{background:#1a1a1a;border-radius:12px;padding:14px;text-align:center}
.stat-val{font-size:2rem;font-weight:700;color:#4ade80}
.stat-lbl{font-size:.75rem;color:#888;margin-top:4px}
.feedback-box{background:#111;border-left:3px solid #4ade80;padding:10px 12px;border-radius:4px;font-size:.9rem;line-height:1.5}
.error-tag{display:inline-block;background:#3f1111;color:#f87171;border-radius:6px;padding:3px 10px;margin:3px;font-size:.8rem}
.eval-box{background:#111;padding:12px;border-radius:8px;font-size:.9rem;line-height:1.6;white-space:pre-wrap}
.status-row{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #222}
.badge-on{background:#1e3a2f;color:#4ade80;padding:2px 10px;border-radius:10px;font-size:.8rem}
.badge-off{background:#2a1a1a;color:#888;padding:2px 10px;border-radius:10px;font-size:.8rem}
.qr-img{display:block;margin:0 auto 16px;border:8px solid #fff;border-radius:4px}
</style>"""

_LANDING_HTML = (
    "<!DOCTYPE html><html><head><title>FitnessCoach</title>"
    + _BASE_CSS
    + """</head><body>
  <h1>🏋️ FitnessCoach</h1>
  <div class="card" style="text-align:center">
    {% if qr_available %}
    <img src="/qr.png" class="qr-img" width="200" height="200" alt="QR Code">
    {% endif %}
    <div style="font-size:.85rem;color:#888;margin-bottom:16px">{{ url }}</div>
  </div>
  <form action="/lockin" method="post">
    <button class="btn btn-green" type="submit">🚀 Start Session</button>
  </form>
  <a href="/status" class="btn btn-gray" style="margin-top:8px">⚙️ System Status</a>
</body></html>"""
)

_EXERCISE_HTML = """<!DOCTYPE html><html><head><title>Choose Exercise</title>""" + _BASE_CSS + """</head><body>
  <h1>Choose Exercise</h1>
  <form action="/exercise" method="post">
    <button class="btn btn-green" name="exercise" value="squat" type="submit">🏋️ Squat</button>
    <button class="btn btn-blue"  name="exercise" value="pushup" type="submit">💪 Push-up</button>
  </form>
</body></html>"""

_SESSION_HTML = """<!DOCTYPE html><html><head><title>Live Session</title>""" + _BASE_CSS + """
<script>
async function fetchState(){
  try{
    const r=await fetch('/api/state');
    const d=await r.json();
    document.getElementById('reps').textContent=d.reps??0;
    document.getElementById('phase-badge').textContent=(d.phase||'idle').toUpperCase();
    document.getElementById('feedback').textContent=d.last_feedback||'Ready — start your exercise!';
    const al=document.getElementById('angles-list');
    if(d.angles&&Object.keys(d.angles).length){
      al.innerHTML=Object.entries(d.angles).map(([k,v])=>`<div style="display:flex;justify-content:space-between;padding:3px 0;border-bottom:1px solid #222"><span style="color:#aaa">${k.replace('_',' ')}</span><span style="color:#4ade80;font-weight:600">${v}°</span></div>`).join('');
    }
    const el=document.getElementById('errors-list');
    if(d.errors&&d.errors.length){
      el.innerHTML=d.errors.map(e=>`<span class="error-tag">${e.replace(/_/g,' ').toUpperCase()}</span>`).join('');
    }else{el.innerHTML='<span style="color:#555">None</span>';}
  }catch(e){}
}
async function sendCommand(cmd){
  await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command:cmd})});
}
async function endSession(){
  const r=await fetch('/api/end_session',{method:'POST'});
  const d=await r.json();
  window.location.href='/summary?reps='+d.reps+'&duration='+d.duration+'&eval='+encodeURIComponent(d.evaluation||'');
}
setInterval(fetchState,800);
fetchState();
</script>
</head><body>
  <h1>Live Session 🔴</h1>
  <div class="card" style="text-align:center">
    <div class="card-label">Reps</div>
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
      {% if lcd %}<span class="badge-on">Enabled</span>{% else %}<span class="badge-off">Off</span>{% endif %}
    </div>
  </div>
  <div class="card">
    <div class="card-label">Session</div>
    <div class="status-row"><span>Active</span>
      {% if active %}<span class="badge-on">Yes</span>{% else %}<span class="badge-off">No</span>{% endif %}
    </div>
    <div class="status-row"><span>Exercise</span><span>{{ exercise }}</span></div>
    <div class="status-row"><span>Reps</span><span>{{ reps }}</span></div>
  </div>
  <a href="/" class="btn btn-gray" style="margin-top:16px;">← Back</a>
</body></html>"""
)


# ── WebInterface ───────────────────────────────────────────────────────────────
class WebInterface:
    """Runs Flask web server in a background daemon thread."""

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

        @app.route('/qr.png')
        def qr_png():
            """Serve the QR code as a PNG image for the web landing page."""
            if not _QRCODE_AVAILABLE:
                return Response(status=404)
            img_io = io.BytesIO()
            qr = qrcode.make(self._url)
            qr.save(img_io, 'PNG')
            img_io.seek(0)
            return Response(img_io, mimetype='image/png')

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

        @app.route('/summary')
        def summary():
            reps     = request.args.get('reps', '0')
            duration = request.args.get('duration', '0s')
            evaluation = request.args.get('eval', 'Great session!')
            errors   = list(state.session_errors_seen)
            return render_template_string(
                _SUMMARY_HTML,
                reps=reps,
                duration=duration,
                errors=errors,
                evaluation=evaluation,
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
            duration_str = f"{mins}m {secs}s"

            evaluation = f"Great session! {reps} reps of {exercise} completed in {duration_str}. Keep it up!"
            try:
                r = _requests.post(
                    f"{PC_SERVER_URL}/evaluate",
                    json={
                        'exercise': exercise,
                        'reps':     reps,
                        'duration': elapsed,
                        'errors':   errors,
                    },
                    timeout=5,
                )
                if r.ok:
                    evaluation = r.json().get('evaluation', evaluation)
            except Exception:
                pass

            state.update(session_active=False, final_evaluation=evaluation)
            return jsonify({
                'ok':         True,
                'reps':       reps,
                'duration':   duration_str,
                'evaluation': evaluation,
            })

    # ── Start ──────────────────────────────────────────────────────────────────
    def start(self, port: int = 8080):
        ip         = get_local_ip()
        self._url  = f"http://{ip}:{port}"

        # ── Print square QR code in terminal ──────────────────────────────────
        print("=" * 50)
        print("  📱 SCAN QR CODE TO OPEN DASHBOARD")
        print("=" * 50)
        print_qr_square(self._url)
        print("=" * 50)

        t = threading.Thread(
            target=lambda: self.flask_app.run(
                host='0.0.0.0', port=port, debug=False, use_reloader=False
            ),
            daemon=True,
        )
        t.start()
        print(f"✅ Web dashboard running at {self._url}")

    def get_url(self) -> str:
        return self._url