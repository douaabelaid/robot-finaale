#!/usr/bin/env python3
"""
MAIN_LIGHTWEIGHT.PY - Lightweight Main Coordinator

Main robot-gym system using microservices architecture.
Heavy libraries (PyTorch, OpenCV) run in separate processes.
This main process only handles coordination and web interface.
"""

import os
import sys
import time
import threading
import subprocess
from pathlib import Path

# Clean environment first (before any imports)
def clean_jetson_environment():
    """Clean environment variables that cause TLS memory issues."""
    problematic_vars = [
        'LD_PRELOAD', 'CONDA_DEFAULT_ENV', 'CONDA_PREFIX', 
        'CONDA_PREFIX_1', 'CONDA_SHLVL', '_CE_CONDA'
    ]
    
    for var in problematic_vars:
        if var in os.environ:
            del os.environ[var]
    
    # Explicitly set to empty
    os.environ['LD_PRELOAD'] = ''
    
    # Memory optimizations for main coordinator
    os.environ.update({
        'OPENBLAS_NUM_THREADS': '1',
        'OMP_NUM_THREADS': '1',
        'MALLOC_ARENA_MAX': '1'
    })

# Clean environment immediately
clean_jetson_environment()

# Add current directory to path for local imports
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

# Now import other modules
try:
    from tts_client import get_tts_client
    from pose_client import get_pose_client  
    from camera_client import get_camera_client
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("💡 Make sure you're running from the jetson_client directory")
    sys.exit(1)

# Import only lightweight modules
import json
from flask import Flask, render_template, jsonify, request, Response
from collections import deque
import base64

class RobotGymCoordinator:
    """Lightweight main coordinator using microservices."""
    
    def __init__(self):
        self.running = False
        
        # Service clients
        self.tts_client = get_tts_client()
        self.pose_client = get_pose_client()
        self.camera_client = get_camera_client()
        
        # Session tracking
        self.current_exercise = None
        self.rep_count = 0
        self.session_start_time = None
        self.exercise_stats = deque(maxlen=50)
        
        # Web app
        self.app = Flask(__name__)
        self.setup_routes()
        
        print("🚀 ROBOT GYM COORDINATOR - Microservice Architecture")
        print("=" * 50)
        
    def setup_routes(self):
        """Setup Flask routes for web interface."""
        
        @self.app.route('/')
        def dashboard():
            return render_template('dashboard.html')
            
        @self.app.route('/api/status')
        def api_status():
            return jsonify({
                'services': {
                    'tts': self.tts_client.is_server_available(),
                    'pose': self.pose_client.is_service_available(),
                    'camera': self.camera_client.is_service_available()
                },
                'session': {
                    'exercise': self.current_exercise,
                    'reps': self.rep_count,
                    'active': self.session_start_time is not None
                },
                'frame_age': self.camera_client.get_frame_age()
            })
            
        @self.app.route('/api/start_exercise', methods=['POST'])
        def api_start_exercise():
            data = request.get_json()
            exercise = data.get('exercise', 'squats')
            
            self.start_exercise(exercise)
            
            return jsonify({
                'success': True,
                'exercise': self.current_exercise,
                'message': f'Started {exercise} session'
            })
            
        @self.app.route('/api/stop_exercise', methods=['POST'])
        def api_stop_exercise():
            self.stop_exercise()
            
            return jsonify({
                'success': True,
                'message': 'Exercise session stopped'
            })
            
        @self.app.route('/api/speak', methods=['POST'])
        def api_speak():
            data = request.get_json()
            text = data.get('text', '')
            
            success = self.tts_client.speak(text, force=True)
            
            return jsonify({
                'success': success,
                'message': f'TTS: {text}'
            })
            
        def generate_video_feed():
            """Generate video feed for streaming."""
            while True:
                success, frame = self.camera_client.read_frame()
                
                if success and frame is not None:
                    # Get pose estimation
                    keypoints, annotated_frame = self.pose_client.process_frame(frame)
                    
                    # Use annotated frame if available, otherwise original
                    display_frame = annotated_frame if annotated_frame is not None else frame
                    
                    # Convert to JPEG for streaming
                    try:
                        # Use minimal image processing
                        import cv2
                        ret, jpeg = cv2.imencode('.jpg', display_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                        if ret:
                            frame_bytes = jpeg.tobytes()
                            yield (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                        else:
                            time.sleep(0.1)
                    except Exception as e:
                        print(f"⚠️  Video encoding error: {e}")
                        time.sleep(0.1)
                else:
                    time.sleep(0.1)
                    
        @self.app.route('/video_feed')
        def video_feed():
            return Response(
                generate_video_feed(),
                mimetype='multipart/x-mixed-replace; boundary=frame'
            )
            
    def start_exercise(self, exercise_type):
        """Start exercise session."""
        self.current_exercise = exercise_type
        self.rep_count = 0
        self.session_start_time = time.time()
        
        self.tts_client.speak(f"Starting {exercise_type} session. Get ready!")
        print(f"💪 Started {exercise_type} session")
        
    def stop_exercise(self):
        """Stop current exercise session."""
        if self.current_exercise:
            duration = int(time.time() - self.session_start_time) if self.session_start_time else 0
            
            # Save session stats
            session_data = {
                'exercise': self.current_exercise,
                'reps': self.rep_count,
                'duration': duration,
                'timestamp': time.time()
            }
            self.exercise_stats.append(session_data)
            
            self.tts_client.speak(f"Session complete! {self.rep_count} reps in {duration} seconds")
            print(f"✅ Session complete: {self.rep_count} reps in {duration}s")
            
        self.current_exercise = None
        self.rep_count = 0
        self.session_start_time = None
        
    def check_services(self):
        """Check if all required services are available."""
        services = {
            'TTS': self.tts_client.is_server_available(),
            'Camera': self.camera_client.is_service_available(), 
            'Pose': self.pose_client.is_service_available()
        }
        
        print("\n🔍 SERVICE CHECK")
        print("-" * 20)
        
        essential_services = ['TTS', 'Pose']  # Camera is optional
        essential_ready = True
        
        for service_name, available in services.items():
            if available:
                status = "✅ Ready"
            elif service_name in essential_services:
                status = "❌ Not Available (REQUIRED)"
                essential_ready = False
            else:
                status = "⚠️  Not Available (Optional)"
            
            print(f"{service_name}: {status}")
                
        if not essential_ready:
            print("\n❌ Essential services are not available!")
            print("   Make sure to start services first:")
            print("   python service_manager.py")
            return False
            
        if not services['Camera']:
            print("\n⚠️  Camera service not available - video features disabled")
            print("   System will run without camera feed")
        else:
            print("\n✅ All services ready!")
            
        return True
        
    def run_web_interface(self):
        """Run the Flask web interface."""
        print("\n🌐 Starting web interface on http://0.0.0.0:8080")
        
        try:
            self.app.run(
                host='0.0.0.0',
                port=8080,
                debug=False,
                threaded=True
            )
        except Exception as e:
            print(f"❌ Web interface error: {e}")
            
    def run_main_loop(self):
        """Run main coordination loop."""
        print("🔄 Starting main coordination loop...")
        
        try:
            # Start web interface in background thread
            web_thread = threading.Thread(target=self.run_web_interface)
            web_thread.daemon = True
            web_thread.start()
            
            # Main loop for coordination
            last_status_time = 0
            
            while self.running:
                current_time = time.time()
                
                # Periodic status check
                if current_time - last_status_time > 30:  # Every 30 seconds
                    print(f"💓 Coordinator heartbeat - Active sessions: {len(self.exercise_stats)}")
                    last_status_time = current_time
                
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n🛑 Coordinator stopping...")
        finally:
            self.running = False
            
    def run(self):
        """Main run method."""
        self.running = True
        
        # Check services first
        if not self.check_services():
            print("\n❌ Cannot start - services not available")
            return
            
        # Start main loop
        self.run_main_loop()

def main():
    """Main entry point."""
    print("🤖 ROBOT GYM - Lightweight Microservice Architecture")
    print("=" * 60)
    print("This version uses separate services for heavy operations:")
    print("- 🔊 TTS Service: Audio processing")
    print("- 📷 Camera Service: Video capture") 
    print("- 🤖 Pose Service: AI/PyTorch processing")
    print("=" * 60)
    
    coordinator = RobotGymCoordinator()
    coordinator.run()

if __name__ == "__main__":
    main()
