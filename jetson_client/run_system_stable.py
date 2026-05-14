#!/usr/bin/env python3
"""
Complete Fitness Coach System - STABLE VERSION
Fixes PyTorch deadlock by controlling import order
"""

import sys
import os
import time
import threading

# Set environment variables before any imports
os.environ['TORCH_SHOW_CPP_STACKTRACES'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

sys.path.insert(0, '..')

# Import PyTorch first to avoid deadlock
print("🔧 Pre-loading PyTorch to avoid deadlock...")
try:
    import torch
    print(f"✅ PyTorch {torch.__version__} loaded")
except Exception as e:
    print(f"⚠️ PyTorch warning: {e}")

class FitnessCoachSystemStable:
    def __init__(self):
        self.running = False
        
    def initialize_components(self):
        """Initialize components in safe order"""
        print("🔧 INITIALIZING FITNESS COACH SYSTEM (STABLE)")
        print("=" * 50)
        
        try:
            # Load config first
            import yaml
            with open('config.yaml', 'r') as f:
                config = yaml.safe_load(f)
            print("✅ Configuration loaded")
            
            # 1. Web interface (no ML dependencies)
            from web_interface import WebInterface, AppState, get_local_ip
            self.app_state = AppState()
            self.web = WebInterface(self.app_state, config.get('web', {}))
            self.ip = get_local_ip()
            print(f"✅ Web interface: http://{self.ip}:8080")
            
            # 2. TTS (minimal dependencies)
            from tts_engine import TTSEngine
            self.tts = TTSEngine(config.get('tts', {}))
            print("✅ TTS engine ready")
            
            # 3. AI Coach (handles its own AI loading)
            from coaching_engine import CoachingEngine
            self.coach = CoachingEngine(self.tts, config.get('coaching', {}))
            print("✅ AI coaching engine ready")
            
            # 4. Camera first (before ML models)
            print("🔧 Initializing camera first...")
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
            
            # 5. Simple person tracking (no ML)
            print("🔧 Creating simple person tracker...")
            self.tracker = SimplePersonTracker()
            print("✅ Simple person tracker ready")
            
            # 6. Biomechanics (if available)
            try:
                from biomechanics import BiomechanicsAnalyzer, ExerciseType
                self.bio = BiomechanicsAnalyzer(config.get('biomechanics', {}))
                self.exercise_type = ExerciseType.SQUAT
                print("✅ Biomechanics analyzer ready")
                self.has_biomechanics = True
            except Exception as e:
                print(f"⚠️ Biomechanics not available: {e}")
                self.exercise_type = "squat"
                self.has_biomechanics = False
            
            # 7. Pose estimator last (heavy ML model)
            print("🔧 Loading YOLOv8 pose model...")
            try:
                # Import in separate thread to avoid deadlock
                self.pose = None
                self.pose_loading = True
                
                def load_pose():
                    try:
                        from pose_estimator import PoseEstimator
                        pose_config = config.get('pose', {})
                        pose_config['device'] = 0  # Force GPU
                        self.pose = PoseEstimator(pose_config)
                        print("✅ YOLOv8 pose estimator ready")
                    except Exception as e:
                        print(f"⚠️ YOLOv8 failed: {e}")
                        print("🔄 Using fallback pose detection")
                        self.pose = FallbackPoseDetector()
                    finally:
                        self.pose_loading = False
                
                # Load pose model in background
                pose_thread = threading.Thread(target=load_pose)
                pose_thread.daemon = True
                pose_thread.start()
                
                # Wait a bit for pose model
                time.sleep(5)
                
            except Exception as e:
                print(f"⚠️ Pose estimator error: {e}")
                self.pose = FallbackPoseDetector()
                self.pose_loading = False
            
            self.session_start = time.time()
            
            print("\n🎉 CORE COMPONENTS READY!")
            return True
            
        except Exception as e:
            print(f"❌ Initialization failed: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_frame(self):
        """Get frame from camera"""
        try:
            frame_data = self.preview_queue.get()
            return frame_data.getCvFrame()
        except:
            return None
    
    def start_web_interface(self):
        """Start web interface"""
        try:
            self.web.start()
            print(f"🌐 Web dashboard: http://{self.ip}:8080")
            print(f"📱 QR code: http://{self.ip}:8080/qr")
        except Exception as e:
            print(f"⚠️ Web interface error: {e}")
    
    def main_loop(self):
        """Main processing loop"""
        print("\n🏃 STARTING MAIN PROCESSING LOOP")
        print("=" * 35)
        print("💡 Open web dashboard to see live data!")
        print(f"🔗 http://{self.ip}:8080")
        
        frame_count = 0
        fps_start = time.time()
        
        # Wait for pose model to load
        while self.pose_loading and frame_count < 100:
            print(f"⏳ Waiting for YOLOv8 to load... ({frame_count}/100)")
            time.sleep(1)
            frame_count += 1
        
        frame_count = 0
        fps_start = time.time()
        
        try:
            while self.running:
                # Get camera frame
                frame = self.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                frame_count += 1
                
                # Update FPS
                if frame_count % 30 == 0:
                    current_fps = 30 / (time.time() - fps_start)
                    self.app_state.fps = round(current_fps, 1)
                    fps_start = time.time()
                
                # Pose detection (if available)
                keypoints = None
                if self.pose and not self.pose_loading:
                    try:
                        pose_result = self.pose.process(frame)
                        if pose_result and 'landmarks' in pose_result:
                            landmarks = pose_result['landmarks']
                            keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                    except Exception as e:
                        if frame_count % 100 == 0:  # Log every 100 frames
                            print(f"⚠️ Pose detection error: {e}")
                
                # Person tracking
                locked = False
                if keypoints:
                    locked = self.tracker.update(keypoints, frame)
                
                self.app_state.locked = locked
                
                if locked and keypoints:
                    # Basic exercise tracking
                    rep_count = self.tracker.get_rep_count()
                    
                    # Update app state
                    self.app_state.exercise = str(self.exercise_type)
                    self.app_state.rep_count = rep_count
                    self.app_state.phase = "exercising" if rep_count > 0 else "ready"
                    self.app_state.errors = []
                    
                    # Simple coaching
                    if rep_count > 0 and rep_count % 5 == 0:  # Every 5 reps
                        try:
                            self.coach.announce_rep(rep_count, str(self.exercise_type))
                        except:
                            pass
                    
                    # Update session time
                    self.app_state.session_secs = int(time.time() - self.session_start)
                    
                    # Status update
                    if frame_count % 100 == 0:
                        print(f"📊 Reps={rep_count}, FPS={self.app_state.fps}, Locked={locked}")
                
                time.sleep(0.01)  # Prevent CPU overload
                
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
        
        # Initialize app state
        self.app_state.fps = 0
        self.app_state.exercise = 'squat'
        self.app_state.rep_count = 0
        self.app_state.phase = 'ready'
        self.app_state.errors = []
        self.app_state.locked = False
        self.app_state.session_secs = 0
        self.app_state.ai_ready = True
        
        print(f"\n🚀 FITNESS COACH SYSTEM STARTED!")
        print(f"🌐 Dashboard: http://{self.ip}:8080")
        print(f"🎯 Stand in front of camera to start tracking!")
        print(f"💡 Press Ctrl+C to stop")
        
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
        
        try:
            self.coach.close()
            print("✅ AI coach stopped")
        except:
            pass
        
        print("✅ System shutdown complete")


class SimplePersonTracker:
    """Simple person tracker without ML dependencies"""
    
    def __init__(self):
        self.locked = False
        self.rep_count = 0
        self.last_y_pos = None
        self.direction = None
        
    def update(self, keypoints, frame):
        """Update tracking with keypoints"""
        if not keypoints or len(keypoints) < 5:
            return False
        
        # Get center position
        valid_keypoints = [kp for kp in keypoints if kp[0] > 0 and kp[1] > 0]
        if not valid_keypoints:
            return False
        
        center_y = sum(kp[1] for kp in valid_keypoints) / len(valid_keypoints)
        
        # Simple rep counting based on vertical movement
        if self.last_y_pos is not None:
            movement = center_y - self.last_y_pos
            
            if abs(movement) > 10:  # Significant movement
                if movement > 0 and self.direction != "down":
                    self.direction = "down"
                elif movement < 0 and self.direction != "up":
                    if self.direction == "down":
                        self.rep_count += 1
                        print(f"🏋️ Rep completed: {self.rep_count}")
                    self.direction = "up"
        
        self.last_y_pos = center_y
        self.locked = True
        return True
    
    def get_rep_count(self):
        return self.rep_count


class FallbackPoseDetector:
    """Fallback pose detector"""
    
    def process(self, frame):
        """Return None - no pose detection"""
        return None


def main():
    """Main entry point"""
    print("🏋️ FITNESS COACH V2 - STABLE VERSION")
    print("=" * 45)
    
    system = FitnessCoachSystemStable()
    system.start()

if __name__ == "__main__":
    main()
