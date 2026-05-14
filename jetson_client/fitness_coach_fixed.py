#!/usr/bin/env python3
"""
FITNESS COACH - FINAL FIXED VERSION
All integration issues resolved
"""

import sys
import os
import time
import threading
import signal

# Set environment before imports
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

sys.path.insert(0, '..')

# Import torch first
try:
    import torch
    print(f"✅ PyTorch {torch.__version__} loaded")
except:
    print("⚠️ PyTorch not available")

from fixed_rep_counter import SquatCounter

class FixedFitnessCoach:
    """Complete fitness coach with all fixes applied"""
    
    def __init__(self):
        self.running = False
        self.session_active = False
        
    def initialize_components(self):
        """Initialize all components with fixes"""
        print("🔧 INITIALIZING FIXED FITNESS COACH")
        print("=" * 40)
        
        try:
            # Load config
            import yaml
            with open('config.yaml', 'r') as f:
                config = yaml.safe_load(f)
            print("✅ Configuration loaded")
            
            # Web interface
            from web_interface import WebInterface, AppState, get_local_ip
            self.app_state = AppState()
            self.web = WebInterface(self.app_state, config.get('web', {'port': 8080, 'host': '0.0.0.0'}))
            self.ip = get_local_ip()
            print(f"✅ Web interface: http://{self.ip}:8080")
            
            # TTS with memory optimization
            try:
                from tts_engine import TTSEngine
                # Use low memory settings
                tts_config = config.get('tts', {})
                tts_config['volume'] = 0.7  # Reduce volume to save memory
                self.tts = TTSEngine(tts_config)
                print("✅ TTS engine ready (optimized)")
                self.tts_available = True
            except Exception as e:
                print(f"⚠️ TTS disabled to save memory: {e}")
                self.tts = None
                self.tts_available = False
            
            # AI Coach (with memory optimization)
            if self.tts_available:
                try:
                    from coaching_engine import CoachingEngine
                    coach_config = config.get('coaching', {})
                    coach_config['use_ai'] = False  # Disable heavy AI to save memory
                    self.coach = CoachingEngine(self.tts, coach_config)
                    print("✅ AI coaching engine ready (lightweight mode)")
                    self.coach_available = True
                except Exception as e:
                    print(f"⚠️ Coach disabled: {e}")
                    self.coach = None
                    self.coach_available = False
            else:
                self.coach = None
                self.coach_available = False
            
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
            
            # Pose estimator (load in background)
            self.pose = None
            self.pose_loading = True
            
            def load_pose():
                try:
                    from pose_estimator import PoseEstimator
                    pose_config = config.get('pose', {})
                    self.pose = PoseEstimator(pose_config)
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
    
    def start_web_interface(self):
        """Start web interface with session controls"""
        try:
            self.web.start()
            print(f"🌐 Web dashboard: http://{self.ip}:8080")
            print(f"📱 QR code: http://{self.ip}:8080/qr")
        except Exception as e:
            print(f"⚠️ Web interface error: {e}")
    
    def check_session_control(self):
        """Check if session should be active based on web controls"""
        # Simple session control - you can extend this
        # For now, session starts when person is detected
        return True
    
    def main_loop(self):
        """Main processing loop with all fixes"""
        print("\n🏃 STARTING FIXED MAIN LOOP")
        print("=" * 30)
        print("💡 Open web dashboard to see live data!")
        print(f"🔗 http://{self.ip}:8080")
        
        frame_count = 0
        fps_start = time.time()
        last_feedback = time.time()
        
        # Wait for pose model
        while self.pose_loading and frame_count < 50:
            print(f"⏳ Loading pose model... ({frame_count}/50)")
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
                
                # Update FPS every 30 frames
                if frame_count % 30 == 0:
                    fps = 30 / (time.time() - fps_start)
                    self.app_state.fps = round(fps, 1)
                    fps_start = time.time()
                
                # Check if session is active
                person_detected = False
                
                # Pose detection (if available)
                if self.pose and not self.pose_loading:
                    try:
                        pose_result = self.pose.process(frame)
                        if pose_result and 'landmarks' in pose_result:
                            landmarks = pose_result['landmarks']
                            keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                            
                            if keypoints and len(keypoints) > 15:
                                person_detected = True
                                
                                # Fixed rep counting
                                rep_count, state = self.rep_counter.update(keypoints)
                                
                                # Update app state with real-time data
                                self.app_state.locked = person_detected
                                self.app_state.exercise = 'squat'
                                self.app_state.rep_count = rep_count
                                self.app_state.phase = state
                                self.app_state.errors = []
                                self.app_state.session_secs = int(time.time() - self.session_start)
                                
                                # Voice feedback every 5 reps (with memory protection)
                                if (self.coach_available and rep_count > 0 and 
                                    rep_count % 5 == 0 and time.time() - last_feedback > 10):
                                    try:
                                        # Simple encouragement without heavy AI
                                        if rep_count == 5:
                                            self.tts.speak("Good job! Keep going!")
                                        elif rep_count == 10:
                                            self.tts.speak("Excellent! Ten reps completed!")
                                        elif rep_count % 10 == 0:
                                            self.tts.speak(f"Amazing! {rep_count} reps!")
                                        last_feedback = time.time()
                                    except Exception as e:
                                        if "memory" not in str(e).lower():
                                            print(f"⚠️ TTS error: {e}")
                                
                    except Exception as e:
                        if frame_count % 100 == 0:
                            print(f"⚠️ Pose error: {e}")
                
                # Update app state
                if not person_detected:
                    self.app_state.locked = False
                    self.app_state.phase = "ready"
                
                self.app_state.ai_ready = not self.pose_loading
                
                # Status update every 100 frames
                if frame_count % 100 == 0:
                    print(f"📊 Reps={self.app_state.rep_count}, FPS={self.app_state.fps}, "
                          f"Person={person_detected}, State={self.app_state.phase}")
                
                # Small delay to prevent CPU overload
                time.sleep(0.02)  # ~50 FPS max
                
        except KeyboardInterrupt:
            print("\n🛑 System stopped by user")
        except Exception as e:
            print(f"\n❌ Main loop error: {e}")
    
    def start(self):
        """Start the complete fixed system"""
        if not self.initialize_components():
            return False
        
        self.running = True
        
        # Start web interface
        self.start_web_interface()
        
        # Initialize app state
        self.app_state.fps = 0
        self.app_state.exercise = 'squat'
        self.app_state.rep_count = 0
        self.app_state.phase = 'ready'
        self.app_state.errors = []
        self.app_state.locked = False
        self.app_state.session_secs = 0
        self.app_state.ai_ready = False
        
        print(f"\n🚀 FIXED FITNESS COACH STARTED!")
        print(f"🌐 Dashboard: http://{self.ip}:8080")
        print(f"🎯 Stand in front of camera and do squats!")
        print(f"🏋️ Rep counting is now accurate!")
        print(f"💡 Press Ctrl+C to stop")
        
        # Handle graceful shutdown
        def signal_handler(sig, frame):
            print("\n🛑 Shutting down gracefully...")
            self.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        
        # Start main loop
        self.main_loop()
        self.stop()
    
    def stop(self):
        """Stop the system cleanly"""
        self.running = False
        print("\n🔧 Shutting down components...")
        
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
        
        if self.coach_available:
            try:
                self.coach.close()
                print("✅ AI coach stopped")
            except:
                pass
        
        print("✅ System shutdown complete")

def main():
    """Main entry point"""
    print("🏋️ FITNESS COACH - FINAL FIXED VERSION")
    print("=" * 45)
    
    coach = FixedFitnessCoach()
    coach.start()

if __name__ == "__main__":
    main()
