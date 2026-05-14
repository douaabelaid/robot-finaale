#!/usr/bin/env python3
"""
FITNESS COACH - PROPERLY FIXED
- Rep counting ONLY when person detected
- Real dashboard updates
"""

import sys
import os
import time
import signal

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

sys.path.insert(0, '..')

try:
    import torch
    print(f"✅ PyTorch {torch.__version__} loaded")
except:
    pass

from rep_counter_fixed import ProperSquatCounter
from dashboard_realtime_fix import DashboardState

class ProperlyFixedFitnessCoach:
    """Fitness coach with all critical bugs fixed"""
    
    def __init__(self):
        self.running = False
        
    def initialize_components(self):
        """Initialize all components"""
        print("🔧 INITIALIZING PROPERLY FIXED FITNESS COACH")
        print("=" * 50)
        
        try:
            # Dashboard state (simple and reliable)
            self.dashboard_state = DashboardState()
            print("✅ Dashboard state manager ready")
            
            # Web interface
            from web_interface import WebInterface, get_local_ip
            self.web = WebInterface(self.dashboard_state, {'port': 8080, 'host': '0.0.0.0'})
            self.ip = get_local_ip()
            print(f"✅ Web interface: http://{self.ip}:8080")
            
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
            
            # PROPER rep counter
            self.rep_counter = ProperSquatCounter()
            print("✅ Proper squat counter ready")
            
            # Pose estimator
            self.pose = None
            self.pose_ready = False
            
            try:
                from pose_estimator import PoseEstimator
                self.pose = PoseEstimator({})
                self.pose_ready = True
                print("✅ YOLOv8 pose estimator ready")
            except Exception as e:
                print(f"⚠️ Pose estimator failed: {e}")
            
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
    
    def main_loop(self):
        """Main loop with proper logic"""
        print("\n🏃 STARTING PROPERLY FIXED MAIN LOOP")
        print("=" * 40)
        print("💡 Open web dashboard to see REAL-TIME updates!")
        print(f"🔗 http://{self.ip}:8080")
        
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
                
                # Calculate FPS
                current_fps = 0
                if frame_count % 30 == 0:
                    current_fps = 30 / (time.time() - fps_start)
                    fps_start = time.time()
                else:
                    current_fps = self.dashboard_state.get('fps', 0)
                
                # Initialize variables
                person_detected = False
                keypoints = None
                rep_count = self.rep_counter.rep_count
                state = self.rep_counter.state
                
                # Pose detection
                if self.pose_ready and self.pose:
                    try:
                        pose_result = self.pose.process(frame)
                        if pose_result and 'landmarks' in pose_result:
                            landmarks = pose_result['landmarks']
                            if landmarks and len(landmarks) > 15:
                                keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                                person_detected = len([kp for kp in keypoints if kp[0] > 0 and kp[1] > 0]) >= 8
                    except Exception as e:
                        if frame_count % 100 == 0:
                            print(f"⚠️ Pose error: {e}")
                
                # Rep counting (ONLY if person detected)
                if person_detected and keypoints:
                    rep_count, state = self.rep_counter.update(keypoints)
                else:
                    # No person = reset to ready state
                    rep_count, state = self.rep_counter.update([])
                
                # FORCE dashboard update every frame
                self.dashboard_state.update(
                    rep_count=rep_count,
                    fps=round(current_fps, 1),
                    phase=state,
                    locked=person_detected,
                    person_detected=person_detected,
                    session_secs=int(time.time() - self.session_start)
                )
                
                # Status every 100 frames
                if frame_count % 100 == 0:
                    print(f"📊 FRAME {frame_count}: Reps={rep_count}, FPS={current_fps:.1f}, Person={person_detected}, State={state}")
                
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
        try:
            self.web.start()
            print(f"🌐 Web dashboard: http://{self.ip}:8080")
        except Exception as e:
            print(f"⚠️ Web error: {e}")
        
        print(f"\n🚀 PROPERLY FIXED FITNESS COACH STARTED!")
        print(f"🌐 Dashboard: http://{self.ip}:8080")
        print(f"🎯 Stand in front of camera to start tracking!")
        print(f"✅ Rep counting ONLY when person detected")
        print(f"✅ Dashboard updates in real-time") 
        print(f"💡 Press Ctrl+C to stop")
        
        # Graceful shutdown
        def signal_handler(sig, frame):
            self.running = False
        signal.signal(signal.SIGINT, signal_handler)
        
        # Start main loop
        self.main_loop()
        self.stop()
    
    def stop(self):
        """Stop system"""
        self.running = False
        print("\n🔧 Shutting down...")
        
        try:
            self.web.stop()
            print("✅ Web stopped")
        except:
            pass
        
        try:
            self.device.close()
            print("✅ Camera stopped")
        except:
            pass
        
        print("✅ Shutdown complete")

def main():
    coach = ProperlyFixedFitnessCoach()
    coach.start()

if __name__ == "__main__":
    main()
