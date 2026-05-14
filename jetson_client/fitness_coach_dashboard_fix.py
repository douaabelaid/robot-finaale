#!/usr/bin/env python3
"""
FITNESS COACH - DASHBOARD UPDATE FIX
Forces real-time updates to web dashboard
"""

import sys
import os
import time
import threading
import signal

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

sys.path.insert(0, '..')

try:
    import torch
    print(f"✅ PyTorch {torch.__version__} loaded")
except:
    print("⚠️ PyTorch not available")

from fixed_rep_counter import SquatCounter

class FitnessCoachDashboardFix:
    """Fitness coach with forced dashboard updates"""
    
    def __init__(self):
        self.running = False
        
    def initialize_components(self):
        """Initialize components"""
        print("🔧 INITIALIZING FITNESS COACH (DASHBOARD FIX)")
        print("=" * 50)
        
        try:
            # Load config
            import yaml
            with open('config.yaml', 'r') as f:
                config = yaml.safe_load(f)
            print("✅ Configuration loaded")
            
            # Web interface
            from web_interface import WebInterface, AppState, get_local_ip
            self.app_state = AppState()
            
            # Force update function
            def force_update():
                """Force update app state values"""
                # Ensure all attributes exist
                if not hasattr(self.app_state, 'rep_count'):
                    self.app_state.rep_count = 0
                if not hasattr(self.app_state, 'fps'):
                    self.app_state.fps = 0
                if not hasattr(self.app_state, 'phase'):
                    self.app_state.phase = 'ready'
                if not hasattr(self.app_state, 'locked'):
                    self.app_state.locked = False
                if not hasattr(self.app_state, 'exercise'):
                    self.app_state.exercise = 'squat'
                if not hasattr(self.app_state, 'session_secs'):
                    self.app_state.session_secs = 0
                if not hasattr(self.app_state, 'errors'):
                    self.app_state.errors = []
                if not hasattr(self.app_state, 'ai_ready'):
                    self.app_state.ai_ready = True
            
            self.force_update = force_update
            self.force_update()  # Initialize
            
            self.web = WebInterface(self.app_state, config.get('web', {'port': 8080, 'host': '0.0.0.0'}))
            self.ip = get_local_ip()
            print(f"✅ Web interface: http://{self.ip}:8080")
            
            # TTS (disabled to save memory and avoid errors)
            self.tts_available = False
            print("⚠️ TTS disabled to prevent memory errors")
            
            # Camera
            import depthai as dai
            self.pipeline = dai.Pipeline()
            cam_rgb = self.pipeline.create(dai.node.ColorCamera)
            cam_rgb.setPreviewSize(640, 480)
            cam_rgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
            cam_rgb.setFps(30)
            
            preview_out = self.pipeline.create(dai.node.XLinkOut)
            preview_out.setStreamName('preview')
            cam_rgb.preview.link(preview_out.input)
            
            self.device = dai.Device(self.pipeline)
            self.preview_queue = self.device.getOutputQueue('preview')
            print("✅ OAK-D camera ready")
            
            # Fixed rep counter
            self.rep_counter = SquatCounter()
            print("✅ Fixed squat counter ready")
            
            # Pose estimator
            self.pose = None
            self.pose_loading = True
            
            def load_pose():
                try:
                    from pose_estimator import PoseEstimator
                    self.pose = PoseEstimator(config.get('pose', {}))
                    print("✅ YOLOv8 pose estimator loaded")
                except Exception as e:
                    print(f"⚠️ Pose estimator failed: {e}")
                finally:
                    self.pose_loading = False
            
            pose_thread = threading.Thread(target=load_pose)
            pose_thread.daemon = True
            pose_thread.start()
            
            self.session_start = time.time()
            print("\n🎉 ALL COMPONENTS READY!")
            return True
            
        except Exception as e:
            print(f"❌ Initialization failed: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_frame(self):
        """Get camera frame"""
        try:
            frame_data = self.preview_queue.get()
            return frame_data.getCvFrame()
        except:
            return None
    
    def update_dashboard(self, rep_count, fps, phase, person_detected):
        """Force update dashboard with current values"""
        try:
            # Force update all values
            self.app_state.rep_count = int(rep_count)
            self.app_state.fps = float(fps)
            self.app_state.phase = str(phase)
            self.app_state.locked = bool(person_detected)
            self.app_state.exercise = 'squat'
            self.app_state.session_secs = int(time.time() - self.session_start)
            self.app_state.errors = []
            self.app_state.ai_ready = not self.pose_loading
            
            # Force attribute refresh
            self.force_update()
            
        except Exception as e:
            print(f"⚠️ Dashboard update error: {e}")
    
    def start_web_interface(self):
        """Start web interface"""
        try:
            self.web.start()
            print(f"🌐 Web dashboard: http://{self.ip}:8080")
            print(f"📱 QR code: http://{self.ip}:8080/qr")
        except Exception as e:
            print(f"⚠️ Web interface error: {e}")
    
    def main_loop(self):
        """Main loop with forced dashboard updates"""
        print("\n🏃 STARTING MAIN LOOP (DASHBOARD FIX)")
        print("=" * 40)
        print("💡 Open web dashboard to see live data!")
        print(f"🔗 http://{self.ip}:8080")
        
        frame_count = 0
        fps_start = time.time()
        
        # Wait for pose model
        while self.pose_loading and frame_count < 30:
            print(f"⏳ Loading pose model... ({frame_count}/30)")
            time.sleep(1)
            frame_count += 1
        
        frame_count = 0
        fps_start = time.time()
        
        try:
            while self.running:
                # Get frame
                frame = self.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                frame_count += 1
                
                # Calculate FPS every 30 frames
                current_fps = 0
                if frame_count % 30 == 0:
                    current_fps = 30 / (time.time() - fps_start)
                    fps_start = time.time()
                else:
                    current_fps = self.app_state.fps
                
                # Pose detection
                person_detected = False
                rep_count = self.rep_counter.rep_count
                state = self.rep_counter.state
                
                if self.pose and not self.pose_loading:
                    try:
                        pose_result = self.pose.process(frame)
                        if pose_result and 'landmarks' in pose_result:
                            landmarks = pose_result['landmarks']
                            keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                            
                            if keypoints and len(keypoints) > 15:
                                person_detected = True
                                rep_count, state = self.rep_counter.update(keypoints)
                    except Exception as e:
                        if frame_count % 100 == 0:
                            print(f"⚠️ Pose error: {e}")
                
                # FORCE UPDATE DASHBOARD EVERY FRAME
                self.update_dashboard(rep_count, current_fps, state, person_detected)
                
                # Print status every 100 frames
                if frame_count % 100 == 0:
                    print(f"📊 Reps={rep_count}, FPS={current_fps:.1f}, Person={person_detected}, State={state}")
                    print(f"   Dashboard: reps={self.app_state.rep_count}, fps={self.app_state.fps}")
                
                time.sleep(0.03)  # ~30 FPS
                
        except KeyboardInterrupt:
            print("\n🛑 System stopped by user")
        except Exception as e:
            print(f"\n❌ Main loop error: {e}")
    
    def start(self):
        """Start the system"""
        if not self.initialize_components():
            return False
        
        self.running = True
        
        # Start web interface
        self.start_web_interface()
        
        # Initialize dashboard
        self.update_dashboard(0, 0, 'ready', False)
        
        print(f"\n🚀 FITNESS COACH STARTED (DASHBOARD FIX)!")
        print(f"🌐 Dashboard: http://{self.ip}:8080")
        print(f"🔄 Dashboard updates: FORCED ON EVERY FRAME")
        print(f"🎯 Stand in front of camera and do squats!")
        print(f"💡 Press Ctrl+C to stop")
        
        # Handle graceful shutdown
        def signal_handler(sig, frame):
            print("\n🛑 Shutting down...")
            self.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        
        # Start main loop
        self.main_loop()
        self.stop()
    
    def stop(self):
        """Stop the system"""
        self.running = False
        print("\n🔧 Shutting down...")
        
        try:
            self.web.stop()
            print("✅ Web interface stopped")
        except:
            pass
        
        try:
            self.device.close()
            print("✅ Camera stopped")
        except:
            pass
        
        print("✅ System shutdown complete")

def main():
    coach = FitnessCoachDashboardFix()
    coach.start()

if __name__ == "__main__":
    main()
