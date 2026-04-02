"""
run_server.py — Launch the Fitness Coach web server.
Usage: python pc_server/run_server.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from coaching_engine import app, ollama_alive
from web_interface   import start_video_proxy

if __name__ == '__main__':
    print("=" * 55)
    print("🧠 FITNESS COACH — Web Dashboard Server")
    print("=" * 55)
    print(f"  Dashboard  : http://0.0.0.0:5000/")
    print(f"  Video feed : http://0.0.0.0:5000/video_feed")
    print(f"  SSE stream : http://0.0.0.0:5000/stream")
    print("=" * 55)
    if not ollama_alive():
        print("⚠️  Ollama offline — responses will use fallback messages.")
    print("   Run: ollama serve   (to start Ollama)")
    print("   Run: ollama pull phi3:mini   (to pull model)")
    print("=" * 55)

    start_video_proxy()
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)