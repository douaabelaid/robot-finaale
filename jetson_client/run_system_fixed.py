#!/usr/bin/env python3
"""
Complete Fitness Coach System - With All Fixes Applied
"""

import sys
import os
import time
import threading
sys.path.insert(0, '..')

# Import the fixed PersonTracker
from person_tracker_fix import PersonTrackerFixed

class FitnessCoachSystem:
    def __init__(self):
        self.running = False
        
    def initialize_components(self):
        """Initialize all system components with fixes"""
        print("🔧 INITIALIZING FITNESS COACH SYSTEM (FIXED)")
        print("=" * 45)
        
        try:
            # Load config
            import yaml
            with open('config.yaml', 'r') as f:
                config = yaml.safe_load(f)
            print("✅ Configuration loaded")
            
            # Web interface
            from web_interface import WebInterface, AppState, get_local_ip
            self.app_state = AppState()
            self.web = WebInterface(self.app_state, config.get('web', {}))
            self.ip = get_local_ip()
            print(f"✅ Web interface: http://{self.ip}:8080")
            
            # TTS
            from tts_engine import TTSEngine
            self.tts = TTSEngine(config.get('tts', {}))
            print("✅ TTS engine ready")
            
            # AI Coach
            from coaching_engine import CoachingEngine
            self.coach = CoachingEngine(self.tts, config.get('coaching', {}))
            print("✅ AI coaching engine ready")
            
            # Pose estimator
            from pose_estimator import PoseEstimator
            self.pose = PoseEstimator(config.get('pose', {}))
            print("✅ YOLOv8 pose estimator ready")
            
            # Biomechanics
            from biomechanics import BiomechanicsAnalyzer, ExerciseType
            self.bio = BiomechanicsAnalyzer(config.get('biomechanics', {}))
            print("✅ Biomechanics analyzer ready")
            
            # Fixed Person tracker
            self.tracker = PersonTrackerFixed()
            print("✅ Fixed person tracker ready")
            
            # Camera with manual initialization to avoid config issues
            print("🔧 Initializing camera manually...")
            import depthai as dai
            
            # Create pipeline manually
            self.pipeline = dai.Pipeline()
            cam_rgb = self.pipeline.create(dai.node.ColorCamera)
            
            # Set parameters correctly
            cam_rgb.setPreviewSize(640, 480)  # Direct values, not config
            cam_rgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
            cam_rgb.setFps(30)
            
            # Create output
            preview_out = self.pipeline.create(dai.node.XLinkOut)
            preview_out.setStreamName('preview')
            cam_rgb.preview.link(preview_out.input)
            
            # Connect to device
            self.device = dai.Device(self.pipeline)
            self.preview_queue = self.device.getOutputQueue('preview')
            print("✅ OAK-D camera ready (manual setup)")
            
            self.exercise_type = ExerciseType.SQUAT
            self.session_start = time.time()
            
            print("\n🎉 ALL COMPONENTS READY!")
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
            frame = frame_data.getCvFrame()
            return frame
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
        
        try:
            while self.running:
                # Get camera frame
                frame = self.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                
                frame_count += 1
                
                # Update FPS calculation
                if frame_count % 30 == 0:
                    current_fps = 30 / (time.time() - fps_start)
                    self.app_state.fps = round(current_fps, 1)
                    fps_start = time.time()
                
                # Pose detection
                pose_result = self.pose.process(frame)
                
                if pose_result and 'landmarks' in pose_result:
                    landmarks = pose_result['landmarks']
                    keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                    
                    # Person tracking with fixed tracker
                    locked = self.tracker.update(keypoints, frame)
                    self.app_state.locked = locked
                    
                    if locked:
                        # Biomechanics analysis
                        frame_dims = (frame.shape[0], frame.shape[1])
                        phase, errors, angles = self.bio.analyze_frame(
                            keypoints, self.exercise_type, frame_dims
                        )
                        
                        # Update app state
                        self.app_state.exercise = self.exercise_type.value
                        self.app_state.rep_count = self.bio.rep_count
                        self.app_state.phase = phase
                        self.app_state.errors = errors
                        self.app_state.angles = angles
                        
                        # AI coaching
                        self.coach.process(
                            exercise=self.exercise_type.value,
                            errors=errors,
                            angles=angles,
                            rep_count=self.bio.rep_count
                        )
                        
                        # Update session time
                        self.app_state.session_secs = int(time.time() - self.session_start)
                        
                        # Print status every 100 frames
                        if frame_count % 100 == 0:
                            print(f"📊 Reps={self.bio.rep_count}, Phase={phase}, Errors={len(errors)}, FPS={self.app_state.fps}, Locked={locked}")
                
                time.sleep(0.01)  # Small delay
                
        except KeyboardInterrupt:
            print("\n🛑 Stopping system...")
        except Exception as e:
            print(f"\n❌ Main loop error: {e}")
            import traceback
            traceback.print_exc()
    
    def start(self):
        """Start the complete system"""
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
        
        # Cleanup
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

def main():
    """Main entry point"""
    print("🏋️ FITNESS COACH V2 - COMPLETE SYSTEM (FIXED)")
    print("=" * 55)
    
    system = FitnessCoachSystem()
    system.start()

if __name__ == "__main__":
    main()
