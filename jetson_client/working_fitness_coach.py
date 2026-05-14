#!/usr/bin/env python3
import sys
import os
import time
import signal
import cv2
import threading

# Optimize for Jetson Nano
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'

sys.path.insert(0, '..')

from rep_counter_fixed import ProperSquatCounter

class WorkingFitnessCoach:
    def __init__(self):
        self.running = False
        
    def initialize_components(self):
        print("🔧 INITIALIZING FITNESS COACH")
        try:
            from web_interface import WebInterface, AppState, get_local_ip
            self.app_state = AppState()
            
            # BYPASS update() method to avoid "positional argument" error
            with self.app_state.lock:
                self.app_state.data.update({
                    'rep_count': 0,
                    'fps': 0.0,
                    'phase': 'ready',
                    'locked': False,
                    'exercise': 'squat',
                    'session_secs': 0,
                    'errors': [],
                    'ai_ready': True,
                    'angles': {'avg_knee': 0, 'left_hip': 0, 'right_hip': 0, 'back': 0}
                })
            
            self.web = WebInterface(self.app_state, {'port': 8080, 'host': '0.0.0.0'})
            self.ip = get_local_ip()
            
            print("📷 Starting OAK-D Camera...")
            import depthai as dai
            self.pipeline = dai.Pipeline()
            cam_rgb = self.pipeline.create(dai.node.ColorCamera)
            cam_rgb.setPreviewSize(640, 480)
            cam_rgb.setInterleaved(False)
            cam_rgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
            cam_rgb.setFps(15) # Reduced to 15 for better stability
            
            preview_out = self.pipeline.create(dai.node.XLinkOut)
            preview_out.setStreamName('preview')
            cam_rgb.preview.link(preview_out.input)
            
            self.device = dai.Device(self.pipeline)
            self.preview_queue = self.device.getOutputQueue('preview', maxSize=4, blocking=False)
            
            self.rep_counter = ProperSquatCounter()
            
            print("🧠 Loading Pose Estimator...")
            from pose_estimator import PoseEstimator
            self.pose = PoseEstimator({})
            self.pose_ready = True
            
            self.session_start = time.time()
            return True
        except Exception as e:
            print(f"❌ Init failed: {e}")
            import traceback
            traceback.print_exc()
            return False

    def main_loop(self):
        print(f"\n✅ SYSTEM ONLINE!")
        print(f"🌐 Dashboard: http://{self.ip}:8080")
        print(f"💡 Press Ctrl+C to exit\n")
        
        frame_count = 0
        
        while self.running:
            try:
                frame_data = self.preview_queue.get()
                frame = frame_data.getCvFrame()
                if frame is None: continue

                frame_count += 1
                
                # 1. Pose Detection
                person_detected = False
                keypoints = []
                
                pose_result = self.pose.process(frame)
                if pose_result and 'landmarks' in pose_result:
                    landmarks = pose_result['landmarks']
                    if len(landmarks) > 15:
                        keypoints = [[lm['x'], lm['y']] for lm in landmarks]
                        person_detected = True

                # 2. Rep Counting
                rep_count, state = self.rep_counter.update(keypoints if person_detected else [])

                # 3. Update Web Dashboard (Every 2 frames)
                if frame_count % 2 == 0:
                    now = time.time()
                    fps = frame_count / (now - self.session_start)
                    
                    # DIRECT DICTIONARY UPDATE with Thread Lock
                    with self.app_state.lock:
                        self.app_state.data['rep_count'] = rep_count
                        self.app_state.data['phase'] = state
                        self.app_state.data['fps'] = round(fps, 1)
                        self.app_state.data['locked'] = person_detected
                        self.app_state.data['session_secs'] = int(now - self.session_start)
                    
                    # Video streaming
                    _, jpeg = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
                    self.web.push_frame(jpeg.tobytes())

            except Exception as e:
                continue

    def start(self):
        if not self.initialize_components(): return
        self.running = True
        self.web.start()
        
        def signal_handler(sig, frame):
            self.running = False
            
        signal.signal(signal.SIGINT, signal_handler)
        
        try:
            self.main_loop()
        finally:
            self.web.stop()
            self.device.close()

if __name__ == "__main__":
    WorkingFitnessCoach().start()
