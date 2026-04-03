"""
web_interface.py — Fitness Coach Web Dashboard
Runs on the Jetson Nano; mobile phones connect via QR code on LAN.

Architecture:
  Jetson (this file) ←→ Phone browser (Wi-Fi)
  - Flask serves the HTML dashboard (port 8080 by default)
  - /video_feed   → MJPEG stream of the annotated camera frame
  - /stream       → Server-Sent Events (SSE) with live session stats
  - /api/status   → JSON snapshot of current state
  - /api/feedback_log → last N coaching messages
  - /api/command  → POST to control session (lock, unlock, reset, set_exercise)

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


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_local_ip() -> str:
    """Best-effort LAN IP detection (used by main.py too)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


# ── App State (shared with main.py) ──────────────────────────────────────────

class AppState:
    """Thread-safe container for the live session state."""

    def __init__(self):
        self._lock  = threading.Lock()
        self._state = {
            'rep_count':     0,
            'exercise':      'squat',
            'phase':         'idle',
            'errors':        [],
            'angles':        {},
            'fps':           0.0,
            'locked':        False,
            'session_start': time.time(),
        }
        self._feedback_log  = []                        # max 100 entries
        self._frame_queue   = queue.Queue(maxsize=2)    # latest JPEG bytes
        # Commands queued by the web UI for main.py to consume
        self._cmd_queue     = queue.Queue(maxsize=16)

    # ── State helpers ─────────────────────────────────────────────────────────

    def update(self, **kwargs):
        with self._lock:
            self._state.update(kwargs)

    def get(self) -> dict:
        with self._lock:
            return dict(self._state)

    def log_feedback(self, msg_type: str, message: str):
        with self._lock:
            self._feedback_log.append({
                'timestamp': time.strftime('%H:%M:%S'),
                'type':      msg_type,
                'message':   message,
            })
            if len(self._feedback_log) > 100:
                self._feedback_log.pop(0)

    def get_feedback_log(self, n: int = 20) -> list:
        with self._lock:
            return list(self._feedback_log[-n:])

    # ── Frame helpers ─────────────────────────────────────────────────────────

    def push_frame(self, jpeg_bytes: bytes):
        """Called by main.py every frame with the latest annotated JPEG."""
        # Drop oldest frame if queue is full (always keep latest)
        if self._frame_queue.full():
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                pass
        try:
            self._frame_queue.put_nowait(jpeg_bytes)
        except queue.Full:
            pass

    def next_frame(self, timeout: float = 1.0):
        """Block until a new frame arrives (or timeout). Returns bytes or None."""
        try:
            return self._frame_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    # ── Command helpers ───────────────────────────────────────────────────────

    def push_command(self, cmd: dict):
        """Web UI → main.py command (lock, unlock, reset, set_exercise)."""
        try:
            self._cmd_queue.put_nowait(cmd)
        except queue.Full:
            pass

    def pop_command(self):
        """main.py calls this in its loop to drain web-UI commands. Non-blocking."""
        try:
            return self._cmd_queue.get_nowait()
        except queue.Empty:
            return None


# ── Dashboard HTML (inline – no template files needed) ───────────────────────

_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>🏋️ Fitness Coach</title>
<style>
  :root {
    --bg:     #0d0d0d;
    --card:   #1a1a2e;
    --accent: #e94560;
    --green:  #00d4aa;
    --yellow: #f5a623;
    --text:   #e0e0e0;
    --muted:  #888;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Segoe UI', system-ui, sans-serif;
    min-height: 100vh;
    padding-bottom: env(safe-area-inset-bottom);
  }

  /* ── Header ── */
  header {
    background: var(--card);
    padding: 12px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 2px solid var(--accent);
    position: sticky;
    top: 0;
    z-index: 100;
  }
  header h1 { font-size: 1.1rem; font-weight: 700; letter-spacing: 0.05em; }
  #status-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: #555; display: inline-block; margin-right: 6px;
    transition: background 0.4s;
  }
  #status-dot.live { background: var(--green); box-shadow: 0 0 8px var(--green); }

  /* ── Video ── */
  #video-wrap {
    width: 100%; max-width: 640px; margin: 12px auto;
    border-radius: 10px; overflow: hidden;
    border: 2px solid #333;
    background: #000;
    aspect-ratio: 4/3;
    display: flex; align-items: center; justify-content: center;
  }
  #video-wrap img { width: 100%; height: 100%; object-fit: cover; }

  /* ── Stats row ── */
  .stats-row {
    display: flex; gap: 10px; padding: 0 12px 12px;
    max-width: 640px; margin: 0 auto;
    flex-wrap: wrap;
  }
  .stat-card {
    flex: 1; min-width: 80px;
    background: var(--card); border-radius: 10px;
    padding: 10px 8px; text-align: center;
    border: 1px solid #2a2a4a;
  }
  .stat-card .val {
    font-size: 2rem; font-weight: 800;
    color: var(--green); line-height: 1;
  }
  .stat-card .lbl { font-size: 0.65rem; color: var(--muted); margin-top: 3px; letter-spacing: 0.08em; text-transform: uppercase; }

  /* ── Phase / Exercise ── */
  .info-row {
    display: flex; gap: 10px; padding: 0 12px 12px;
    max-width: 640px; margin: 0 auto;
  }
  .info-pill {
    flex: 1; background: var(--card); border-radius: 8px;
    padding: 8px 10px; font-size: 0.8rem; text-align: center;
    border: 1px solid #2a2a4a;
  }
  .info-pill span { display: block; color: var(--muted); font-size: 0.6rem; text-transform: uppercase; margin-bottom: 2px; }
  #p-phase    { color: var(--yellow); font-weight: 700; }
  #p-exercise { color: var(--accent); font-weight: 700; text-transform: capitalize; }

  /* ── Error box ── */
  #error-box {
    display: none; max-width: 640px; margin: 0 auto 10px;
    background: rgba(233,69,96,0.15); border: 1px solid var(--accent);
    border-radius: 8px; padding: 10px 14px; font-size: 0.85rem;
    color: var(--accent); text-align: center; font-weight: 600;
  }
  #error-box.visible { display: block; }

  /* ── Angles table ── */
  #angles-section {
    max-width: 640px; margin: 0 auto 12px; padding: 0 12px;
  }
  #angles-section h3 { font-size: 0.7rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 6px; }
  #angles-table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  #angles-table td { padding: 4px 6px; }
  #angles-table td:first-child { color: var(--muted); }
  #angles-table td:last-child  { color: var(--green); font-weight: 700; text-align: right; }

  /* ── Controls ── */
  .controls {
    max-width: 640px; margin: 0 auto 16px; padding: 0 12px;
  }
  .controls h3 { font-size: 0.7rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 8px; }
  .btn-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
  .btn {
    flex: 1; min-width: 80px;
    background: var(--card); color: var(--text);
    border: 1px solid #3a3a5a; border-radius: 8px;
    padding: 12px 8px; font-size: 0.85rem; font-weight: 600;
    cursor: pointer; text-align: center; transition: all 0.2s;
    -webkit-tap-highlight-color: transparent;
  }
  .btn:active, .btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .btn-lock   { border-color: var(--green);  }
  .btn-unlock { border-color: var(--yellow); }
  .btn-reset  { border-color: #555; }

  /* ── Feedback log ── */
  #feedback-section {
    max-width: 640px; margin: 0 auto 24px; padding: 0 12px;
  }
  #feedback-section h3 { font-size: 0.7rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 6px; }
  #feedback-list { list-style: none; }
  #feedback-list li {
    background: var(--card); border-radius: 6px;
    padding: 7px 10px; margin-bottom: 5px;
    font-size: 0.78rem; display: flex; gap: 8px; align-items: baseline;
    border-left: 3px solid #333;
  }
  #feedback-list li.correction   { border-color: var(--accent); }
  #feedback-list li.encouragement{ border-color: var(--green); }
  #feedback-list li.evaluation   { border-color: var(--yellow); }
  .fb-time { color: var(--muted); font-size: 0.68rem; white-space: nowrap; }
  .fb-msg  { flex: 1; }
</style>
</head>
<body>

<header>
  <h1>🏋️ Fitness Coach</h1>
  <div>
    <span id="status-dot"></span>
    <span id="status-txt" style="font-size:0.75rem;color:var(--muted)">Connecting…</span>
  </div>
</header>

<!-- Live video -->
<div id="video-wrap">
  <img id="video" src="/video_feed" alt="Live feed" onerror="this.src='/static/no_signal.svg'" />
</div>

<!-- Stats -->
<div class="stats-row">
  <div class="stat-card"><div class="val" id="s-reps">0</div><div class="lbl">Reps</div></div>
  <div class="stat-card"><div class="val" id="s-fps">0</div><div class="lbl">FPS</div></div>
  <div class="stat-card"><div class="val" id="s-time">0:00</div><div class="lbl">Time</div></div>
</div>

<!-- Phase / Exercise -->
<div class="info-row">
  <div class="info-pill"><span>Phase</span><div id="p-phase">IDLE</div></div>
  <div class="info-pill"><span>Exercise</span><div id="p-exercise">squat</div></div>
</div>

<!-- Error -->
<div id="error-box"></div>

<!-- Angles -->
<div id="angles-section">
  <h3>📐 Joint Angles</h3>
  <table id="angles-table"><tbody id="angles-rows"></tbody></table>
</div>

<!-- Controls -->
<div class="controls">
  <h3>🎮 Controls</h3>
  <div class="btn-row">
    <button class="btn btn-lock"   onclick="sendCmd('lock')">🔒 Lock</button>
    <button class="btn btn-unlock" onclick="sendCmd('unlock')">🔓 Unlock</button>
    <button class="btn btn-reset"  onclick="sendCmd('reset_reps')">🔄 Reset</button>
  </div>
  <div class="btn-row">
    <button class="btn active" id="btn-squat"  onclick="setExercise('squat')">🦵 Squat</button>
    <button class="btn"        id="btn-pushup" onclick="setExercise('pushup')">💪 Push-up</button>
  </div>
</div>

<!-- Feedback log -->
<div id="feedback-section">
  <h3>💬 Coaching Log</h3>
  <ul id="feedback-list"></ul>
</div>

<script>
// ── SSE live state ─────────────────────────────────────────────────────────
const dot = document.getElementById('status-dot');
const txt = document.getElementById('status-txt');

const es = new EventSource('/stream');
es.onopen = () => {
  dot.classList.add('live');
  txt.textContent = 'Live';
};
es.onerror = () => {
  dot.classList.remove('live');
  txt.textContent = 'Reconnecting…';
};

const ANGLE_LABELS = {
  left_knee:  'Left Knee',
  right_knee: 'Right Knee',
  left_hip:   'Left Hip',
  right_hip:  'Right Hip',
  left_elbow: 'Left Elbow',
  right_elbow:'Right Elbow',
  left_shoulder: 'Left Shoulder',
  right_shoulder:'Right Shoulder',
};

es.onmessage = (e) => {
  const d = JSON.parse(e.data);

  document.getElementById('s-reps').textContent     = d.rep_count;
  document.getElementById('s-fps').textContent      = (d.fps || 0).toFixed(0);
  document.getElementById('p-phase').textContent    = (d.phase   || 'IDLE').toUpperCase();
  document.getElementById('p-exercise').textContent = d.exercise || 'squat';

  // Session timer
  const m = Math.floor(d.session_secs / 60);
  const s = String(d.session_secs % 60).padStart(2, '0');
  document.getElementById('s-time').textContent = `${m}:${s}`;

  // Errors
  const eb = document.getElementById('error-box');
  if (d.errors && d.errors.length) {
    eb.textContent = '⚠ ' + d.errors.map(e => e.replace(/_/g, ' ').toUpperCase()).join(' | ');
    eb.classList.add('visible');
  } else {
    eb.classList.remove('visible');
  }

  // Angles
  const tbody = document.getElementById('angles-rows');
  tbody.innerHTML = '';
  for (const [k, v] of Object.entries(d.angles || {})) {
    if (typeof v !== 'number') continue;
    const label = ANGLE_LABELS[k] || k.replace(/_/g, ' ');
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${label}</td><td>${v.toFixed(1)}°</td>`;
    tbody.appendChild(tr);
  }

  // Exercise buttons
  document.getElementById('btn-squat').classList.toggle('active',  d.exercise === 'squat');
  document.getElementById('btn-pushup').classList.toggle('active', d.exercise === 'pushup');
};

// ── Polling feedback log ───────────────────────────────────────────────────
let _lastFbCount = 0;
function pollFeedback() {
  fetch('/api/feedback_log')
    .then(r => r.json())
    .then(data => {
      const log  = data.log || [];
      if (log.length === _lastFbCount) return;
      _lastFbCount = log.length;
      const ul = document.getElementById('feedback-list');
      ul.innerHTML = '';
      // newest first
      [...log].reverse().forEach(item => {
        const li = document.createElement('li');
        li.className = item.type || '';
        li.innerHTML = `<span class="fb-time">${item.timestamp}</span><span class="fb-msg">${item.message}</span>`;
        ul.appendChild(li);
      });
    })
    .catch(() => {});
}
setInterval(pollFeedback, 3000);
pollFeedback();

// ── Commands ──────────────────────────────────────────────────────────────
function sendCmd(cmd) {
  fetch('/api/command', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({cmd})
  }).then(r => r.json())
    .then(d => { if (d.status !== 'ok') console.warn('cmd failed', d); })
    .catch(() => {});
}

function setExercise(ex) {
  fetch('/api/command', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({cmd: 'set_exercise', exercise: ex})
  });
}
</script>
</body>
</html>"""


# ── Flask app factory ─────────────────────────────────────────────────────────

def create_app(state: AppState) -> Flask:
    """Create and return the Flask app, bound to the given AppState."""

    app = Flask(__name__)

    # ── Routes ────────────────────────────────────────────────────────────────

    @app.route('/')
    def dashboard():
        return render_template_string(_DASHBOARD_HTML)

    @app.route('/video_feed')
    def video_feed():
        def _gen():
            while True:
                frame = state.next_frame(timeout=1.0)
                if frame is None:
                    continue
                yield (
                    b'--frame\r\n'
                    b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n'
                )
        return Response(
            stream_with_context(_gen()),
            mimetype='multipart/x-mixed-replace; boundary=frame'
        )

    @app.route('/stream')
    def sse_stream():
        """Server-Sent Events: push live session state every 500 ms."""
        def _gen():
            while True:
                s = state.get()
                data = {
                    'rep_count':    s['rep_count'],
                    'exercise':     s['exercise'],
                    'phase':        s['phase'],
                    'errors':       s['errors'],
                    'angles':       s['angles'],
                    'fps':          s['fps'],
                    'locked':       s['locked'],
                    'session_secs': int(time.time() - s['session_start']),
                }
                yield f"data: {json.dumps(data)}\n\n"
                time.sleep(0.5)
        return Response(
            stream_with_context(_gen()),
            mimetype='text/event-stream',
            headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
        )

    @app.route('/api/status')
    def api_status():
        s = state.get()
        return jsonify({
            **s,
            'session_secs': int(time.time() - s['session_start']),
        })

    @app.route('/api/feedback_log')
    def api_feedback_log():
        n = request.args.get('n', 20, type=int)
        return jsonify({'log': state.get_feedback_log(n)})

    @app.route('/api/command', methods=['POST'])
    def api_command():
        data = request.get_json(silent=True) or {}
        cmd  = data.get('cmd', '')
        if cmd not in ('lock', 'unlock', 'reset_reps', 'set_exercise'):
            return jsonify({'status': 'unknown_command', 'cmd': cmd}), 400
        state.push_command(data)
        return jsonify({'status': 'ok', 'cmd': cmd})

    return app


# ── WebInterface (started from main.py) ──────────────────────────────────────

class WebInterface:
    """
    Wraps Flask + QR code display.

    Usage in main.py:
        web = WebInterface(app_state, port=8080)
        web.start()
        # in the frame loop:
        web.push_frame(jpeg_bytes)
        # to read commands from the phone:
        cmd = app_state.pop_command()
    """

    def __init__(self, state: AppState, port: int = 8080, **_ignored):
        self.state   = state
        self.port    = port
        self._app    = create_app(state)
        self._thread = None

    def start(self, port: int = None) -> str:
        """Launch Flask in a background daemon thread, print QR, return URL."""
        if port:
            self.port = port
        self._thread = threading.Thread(
            target=self._run, daemon=True, name='WebInterface'
        )
        self._thread.start()
        time.sleep(0.5)   # give Flask a moment to bind
        return self._print_qr()

    def _run(self):
        from werkzeug.serving import make_server
        import logging
        log = logging.getLogger('werkzeug')
        log.setLevel(logging.ERROR)   # suppress request logs
        srv = make_server('0.0.0.0', self.port, self._app)
        srv.serve_forever()

    def push_frame(self, jpeg_bytes: bytes):
        """Feed a new annotated frame (as JPEG bytes) to the live stream."""
        self.state.push_frame(jpeg_bytes)

    def _print_qr(self) -> str:
        ip  = get_local_ip()
        url = f"http://{ip}:{self.port}"
        print("\n" + "═" * 50)
        print(f"  📱  Web Dashboard → {url}")
        print("  Scan QR code with your phone:\n")
        if _QRCODE_AVAILABLE:
            qr = qrcode.QRCode(border=1)
            qr.add_data(url)
            qr.make(fit=True)
            qr.print_ascii(invert=True)
        else:
            print("  (install qrcode[pil] to show QR in terminal)")
        print("═" * 50 + "\n")
        return url