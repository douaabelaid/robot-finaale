"""
web_interface.py — Fitness Coach Web Dashboard
Runs on the Jetson Nano; mobile phones connect via QR code on LAN.

Architecture:
  Jetson (this file) ←→ Phone browser (Wi-Fi)
  - Flask serves the HTML dashboard
  - /video_feed streams MJPEG from the Jetson camera directly
  - /stream pushes live session stats via Server-Sent Events (SSE)
  - /api/command lets the phone control the session (lock, unlock, reset)

Usage: imported and started from jetson_client/main.py
"""

import io
import json
import os
import queue
import socket
import threading
import time

import qrcode
from flask import Flask, Response, jsonify, render_template_string, request, stream_with_context

# ── App State (shared with main.py) ──────────────────────────────────────────

class AppState:
    """Thread-safe container for the live session state."""

    def __init__(self):
        self._lock = threading.Lock()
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
        self._feedback_log = []          # max 100 entries
        self._frame_queue  = queue.Queue(maxsize=2)   # latest JPEG bytes

    # ── State helpers ──────────────────────────────────────────────────────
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

    # ── Frame helpers ──────────────────────────────────────────────────────
    def push_frame(self, jpeg_bytes: bytes):
        """Called by main.py every frame with the latest annotated JPEG."""
        if self._frame_queue.full():
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                pass
        self._frame_queue.put(jpeg_bytes)

    def next_frame(self, timeout: float = 1.0):
        try:
            return self._frame_queue.get(timeout=timeout)
        except queue.Empty:
            return None


# ── Flask app factory ─────────────────────────────────────────────────────────

_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
  <title>🏋️ Fitness Coach</title>
  <style>
    :root {
      --bg:    #0d0d0d;
      --card:  #1a1a2e;
      --green: #00e676;
      --red:   #ff1744;
      --orange:#ff9100;
      --cyan:  #00e5ff;
      --text:  #e0e0e0;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--bg); color: var(--text);
      font-family: 'Segoe UI', sans-serif;
      min-height: 100vh; padding: 8px;
    }
    h1 { text-align:center; color: var(--cyan); font-size:1.3rem; padding:8px 0; }

    /* ── Live video ── */
    #video-wrap {
      width:100%; border-radius:10px; overflow:hidden;
      border:2px solid var(--cyan); margin-bottom:10px;
      background:#000; aspect-ratio:4/3;
    }
    #video-wrap img { width:100%; height:100%; object-fit:cover; display:block; }

    /* ── Status bar ── */
    #status-bar {
      display:flex; gap:8px; justify-content:space-around;
      margin-bottom:10px; flex-wrap:wrap;
    }
    .stat {
      background:var(--card); border-radius:8px;
      padding:8px 14px; text-align:center; flex:1; min-width:70px;
    }
    .stat .val { font-size:2rem; font-weight:700; color:var(--green); }
    .stat .lbl { font-size:0.7rem; color:#888; text-transform:uppercase; }

    /* ── Phase / Exercise ── */
    #phase-box {
      background:var(--card); border-radius:8px; padding:10px;
      text-align:center; margin-bottom:10px;
    }
    #phase-box .phase-val { font-size:1.6rem; font-weight:700; color:var(--orange); }
    #phase-box .ex-val    { font-size:1rem; color:var(--cyan); }

    /* ── Errors ── */
    #error-box {
      background:#200; border:1px solid var(--red);
      border-radius:8px; padding:8px 12px; margin-bottom:10px;
      min-height:36px; font-size:0.85rem; color:var(--red);
      display:none;
    }
    #error-box.visible { display:block; }

    /* ── Angles ── */
    #angles-box {
      background:var(--card); border-radius:8px; padding:10px;
      margin-bottom:10px; font-size:0.8rem;
    }
    #angles-box h3 { color:var(--cyan); margin-bottom:6px; font-size:0.85rem; }
    .angle-row { display:flex; justify-content:space-between; padding:2px 0; }

    /* ── Feedback log ── */
    #log-box {
      background:var(--card); border-radius:8px; padding:10px;
      margin-bottom:10px; max-height:160px; overflow-y:auto;
    }
    #log-box h3 { color:var(--cyan); margin-bottom:6px; font-size:0.85rem; }
    .log-entry { font-size:0.75rem; padding:3px 0; border-bottom:1px solid #222; }
    .log-entry .ts   { color:#555; margin-right:6px; }
    .log-entry.correction   { color:var(--orange); }
    .log-entry.encouragement{ color:var(--green); }
    .log-entry.evaluation   { color:var(--cyan); }

    /* ── Controls ── */
    #controls {
      display:grid; grid-template-columns:1fr 1fr; gap:8px;
      margin-bottom:10px;
    }
    button {
      background:var(--card); color:var(--text);
      border:1px solid #444; border-radius:8px;
      padding:10px; font-size:0.85rem; cursor:pointer;
      transition:background 0.15s;
    }
    button:active { background:#333; }
    button.danger { border-color:var(--red);   color:var(--red); }
    button.primary{ border-color:var(--green); color:var(--green); }

    /* ── Exercise selector ── */
    #ex-select { display:flex; gap:8px; margin-bottom:10px; }
    #ex-select button { flex:1; }
    #ex-select button.active { background:#003322; border-color:var(--green); color:var(--green); }

    #connection-dot {
      display:inline-block; width:10px; height:10px;
      border-radius:50%; background:var(--red); margin-right:6px;
    }
    #connection-dot.online { background:var(--green); }
  </style>
</head>
<body>
  <h1>🏋️ Fitness Coach
    <span style="font-size:0.75rem; color:#666; margin-left:8px;">
      <span id="connection-dot"></span><span id="conn-label">connecting…</span>
    </span>
  </h1>

  <!-- Live video -->
  <div id="video-wrap">
    <img id="live-feed" src="/video_feed" alt="live feed">
  </div>

  <!-- Stats bar -->
  <div id="status-bar">
    <div class="stat"><div class="val" id="s-reps">0</div><div class="lbl">Reps</div></div>
    <div class="stat"><div class="val" id="s-fps">0</div><div class="lbl">FPS</div></div>
    <div class="stat"><div class="val" id="s-time">0:00</div><div class="lbl">Time</div></div>
  </div>

  <!-- Phase & exercise -->
  <div id="phase-box">
    <div class="phase-val" id="p-phase">IDLE</div>
    <div class="ex-val"    id="p-exercise">squat</div>
  </div>

  <!-- Errors -->
  <div id="error-box"></div>

  <!-- Angles -->
  <div id="angles-box">
    <h3>Joint Angles</h3>
    <div id="angles-rows"></div>
  </div>

  <!-- Exercise selector -->
  <div id="ex-select">
    <button id="btn-squat"  class="active" onclick="setExercise('squat')">🦵 Squat</button>
    <button id="btn-pushup"               onclick="setExercise('pushup')">💪 Push-up</button>
  </div>

  <!-- Controls -->
  <div id="controls">
    <button class="primary" onclick="sendCmd('lock')">🔒 Lock Person</button>
    <button class="danger"  onclick="sendCmd('unlock')">🔓 Unlock</button>
    <button onclick="sendCmd('reset_reps')">🔄 Reset Reps</button>
    <button onclick="fetchLog()">📋 Refresh Log</button>
  </div>

  <!-- Feedback log -->
  <div id="log-box">
    <h3>Feedback Log</h3>
    <div id="log-entries"></div>
  </div>

<script>
const dot   = document.getElementById('connection-dot');
const label = document.getElementById('conn-label');

// ── Server-Sent Events ────────────────────────────────────────────────────────
function connect() {
  const es = new EventSource('/stream');

  es.onopen = () => {
    dot.classList.add('online');
    label.textContent = 'live';
  };
  es.onerror = () => {
    dot.classList.remove('online');
    label.textContent = 'reconnecting…';
    es.close();
    setTimeout(connect, 3000);
  };
  es.onmessage = (e) => {
    const d = JSON.parse(e.data);

    document.getElementById('s-reps').textContent    = d.rep_count;
    document.getElementById('s-fps').textContent     = d.fps.toFixed(0);
    document.getElementById('p-phase').textContent   = (d.phase || 'IDLE').toUpperCase();
    document.getElementById('p-exercise').textContent= d.exercise;

    // Session timer
    const m = Math.floor(d.session_secs / 60);
    const s = String(d.session_secs % 60).padStart(2, '0');
    document.getElementById('s-time').textContent = `${m}:${s}`;

    // Errors
    const eb = document.getElementById('error-box');
    if (d.errors && d.errors.length) {
      eb.textContent = '⚠ ' + d.errors.map(e => e.replace(/_/g,' ').toUpperCase()).join(' | ');
      eb.classList.add('visible');
    } else {
      eb.classList.remove('visible');
    }

    // Angles
    const ar = document.getElementById('angles-rows');
    const labels = {
      avg_knee:'Knee avg', avg_elbow:'Elbow avg',
      left_hip:'Hip L', right_hip:'Hip R', back:'Back'
    };
    ar.innerHTML = Object.entries(d.angles || {})
      .filter(([,v]) => typeof v === 'number')
      .map(([k,v]) =>
        `<div class="angle-row"><span>${labels[k]||k}</span><span>${v.toFixed(0)}°</span></div>`
      ).join('');
  };
}
connect();

// ── Feedback log ──────────────────────────────────────────────────────────────
function fetchLog() {
  fetch('/api/feedback_log').then(r=>r.json()).then(entries => {
    const el = document.getElementById('log-entries');
    el.innerHTML = [...entries].reverse().map(e =>
      `<div class="log-entry ${e.type}">
         <span class="ts">${e.timestamp}</span>${e.message}
       </div>`
    ).join('');
  });
}
fetchLog();
setInterval(fetchLog, 10000);

// ── Commands ──────────────────────────────────────────────────────────────────
function sendCmd(cmd) {
  fetch('/api/command', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({cmd})
  }).then(r=>r.json()).then(d => {
    if (d.status !== 'ok') alert('Command failed: ' + d.status);
  });
}

function setExercise(ex) {
  document.getElementById('btn-squat').classList.toggle('active',  ex==='squat');
  document.getElementById('btn-pushup').classList.toggle('active', ex==='pushup');
  fetch('/api/command', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({cmd:'set_exercise', exercise: ex})
  });
}
</script>
</body>
</html>"""


def create_app(state: AppState) -> Flask:
    """Create and return the Flask app, bound to the given AppState."""

    app = Flask(__name__)
    app.config['state'] = state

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
        """Server-Sent Events: push state every 500 ms."""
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
        return jsonify(state.get())

    @app.route('/api/feedback_log')
    def api_feedback_log():
        return jsonify(state.get_feedback_log(20))

    @app.route('/api/command', methods=['POST'])
    def api_command():
        data = request.json or {}
        cmd  = data.get('cmd', '')
        s    = state.get()
        if cmd == 'reset_reps':
            state.update(rep_count=0)
        elif cmd == 'set_exercise':
            state.update(exercise=data.get('exercise', s['exercise']))
        elif cmd == 'lock':
            state.update(locked=True)
        elif cmd == 'unlock':
            state.update(locked=False, rep_count=0)
        else:
            return jsonify({'status': 'unknown command'}), 400
        return jsonify({'status': 'ok', 'cmd': cmd})

    return app


# ── WebInterface (started from main.py) ───────────────────────────────────────

class WebInterface:
    """
    Wraps Flask + QR code display.
    Usage in main.py:
        web = WebInterface(state, port=8080)
        web.start()
        # then in the frame loop:
        web.push_frame(jpeg_bytes)
    """

    def __init__(self, state: AppState, port: int = 8080):
        self.state  = state
        self.port   = port
        self._app   = create_app(state)
        self._thread = None

    def start(self):
        """Launch Flask in a background daemon thread and print the QR code."""
        self._thread = threading.Thread(
            target=self._run, daemon=True, name='WebInterface'
        )
        self._thread.start()
        time.sleep(0.5)          # give Flask a moment to bind
        self._print_qr()

    def _run(self):
        # Use werkzeug directly so we can silence the banner in production
        from werkzeug.serving import make_server
        srv = make_server('0.0.0.0', self.port, self._app)
        srv.serve_forever()

    def push_frame(self, jpeg_bytes: bytes):
        """Feed a new annotated frame (as JPEG bytes) to the live stream."""
        self.state.push_frame(jpeg_bytes)

    def _get_local_ip(self) -> str:
        """Best-effort local LAN IP detection."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return '127.0.0.1'

    def _print_qr(self):
        ip  = self._get_local_ip()
        url = f"http://{ip}:{self.port}"
        print("\n" + "═" * 50)
        print(f"  📱  Web Dashboard: {url}")
        print("  Scan QR code with your phone:\n")
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
        print("═" * 50 + "\n")