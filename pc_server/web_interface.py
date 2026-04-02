"""
PC SERVER - web_interface.py
Flask web dashboard for Fitness Coach system.
Provides: MJPEG video proxy, SSE real-time data, REST API, command endpoint.
"""

import socket
import struct
import threading
import time
import queue
import yaml
import os

from flask import Response, render_template, jsonify, request, stream_with_context
from coaching_engine import app, session_state, feedback_log, state_lock

# ── Config ──────────────────────────────────────────────────────────────────
_cfg_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
with open(_cfg_path) as f:
    _cfg = yaml.safe_load(f)

JETSON_IP    = _cfg.get('server', {}).get('pc_url', '127.0.0.1')
STREAM_PORT  = 5001
STREAM_HOST  = '0.0.0.0'   # Jetson listens on this; we connect as client

# ── Video proxy (TCP → MJPEG) ────────────────────────────────────────────────
_frame_queue  = queue.Queue(maxsize=2)
_video_thread = None

def _video_reader():
    """Background thread: connect to Jetson TCP stream and push JPEG frames."""
    while True:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((JETSON_IP, STREAM_PORT))
            print(f"📡 Video proxy connected to Jetson {JETSON_IP}:{STREAM_PORT}")
            while True:
                raw_len = _recv_exact(sock, 4)
                if raw_len is None:
                    break
                length = struct.unpack('>I', raw_len)[0]
                data   = _recv_exact(sock, length)
                if data is None:
                    break
                # Drop old frames if queue full
                if _frame_queue.full():
                    try:
                        _frame_queue.get_nowait()
                    except queue.Empty:
                        pass
                _frame_queue.put(data)
        except Exception as e:
            print(f"⚠️  Video proxy error: {e} — retrying in 3s")
            time.sleep(3)


def _recv_exact(sock, n):
    buf = b''
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except Exception:
            return None
        if not chunk:
            return None
        buf += chunk
    return buf


def start_video_proxy():
    global _video_thread
    _video_thread = threading.Thread(target=_video_reader, daemon=True)
    _video_thread.start()


def _mjpeg_generator():
    while True:
        try:
            frame = _frame_queue.get(timeout=5)
        except queue.Empty:
            # Send a blank boundary to keep connection alive
            continue
        yield (
            b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n'
        )


# ── Flask Routes ─────────────────────────────────────────────────────────────

@app.route('/')
def dashboard():
    return render_template('index.html')


@app.route('/video_feed')
def video_feed():
    return Response(
        stream_with_context(_mjpeg_generator()),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@app.route('/stream')
def sse_stream():
    """Server-Sent Events: push session state every 500ms."""
    def _event_generator():
        while True:
            with state_lock:
                data = {
                    'rep_count':    session_state.get('rep_count', 0),
                    'exercise':     session_state.get('exercise', 'squat'),
                    'phase':        session_state.get('phase', 'idle'),
                    'errors':       session_state.get('errors', []),
                    'angles':       session_state.get('angles', {}),
                    'fps':          session_state.get('fps', 0),
                    'locked':       session_state.get('locked', False),
                    'session_secs': int(time.time() - session_state.get('session_start', time.time())),
                    'last_feedback': feedback_log[-1]['message'] if feedback_log else '',
                    'total_feedbacks': len(feedback_log),
                }
            import json
            yield f"data: {json.dumps(data)}\n\n"
            time.sleep(0.5)

    return Response(
        stream_with_context(_event_generator()),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
    )


@app.route('/api/status')
def api_status():
    with state_lock:
        return jsonify(dict(session_state))


@app.route('/api/stats')
def api_stats():
    with state_lock:
        elapsed = time.time() - session_state.get('session_start', time.time())
        return jsonify({
            'rep_count':       session_state.get('rep_count', 0),
            'total_feedbacks': len(feedback_log),
            'session_minutes': round(elapsed / 60, 1),
            'exercise':        session_state.get('exercise', 'squat'),
        })


@app.route('/api/feedback_log')
def api_feedback_log():
    with state_lock:
        return jsonify(feedback_log[-20:])


@app.route('/api/command', methods=['POST'])
def api_command():
    data = request.json or {}
    cmd  = data.get('cmd', '')
    with state_lock:
        if cmd == 'reset_reps':
            session_state['rep_count'] = 0
        elif cmd == 'set_exercise':
            session_state['exercise'] = data.get('exercise', 'squat')
        elif cmd == 'lock':
            session_state['locked'] = True
        elif cmd == 'unlock':
            session_state['locked'] = False
            session_state['rep_count'] = 0
        else:
            return jsonify({'status': 'unknown command'}), 400
    return jsonify({'status': 'ok', 'cmd': cmd})