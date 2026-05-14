# servo_controller.py
# Servo controller for PCA9685 + SG5010 on Jetson Nano
# Requires: sudo pip install adafruit-circuitpython-pca9685


import time
try:
    from adafruit_servokit import ServoKit
except ImportError:
    ServoKit = None

class ServoController:
    def __init__(self, config=None):
        self.enabled = False
        self.config = config or {}
        self.channel = self.config.get('channel', 0)  # Default to channel 0
        self._last_angle = 90
        self._last_update_time = 0
        try:
            if ServoKit:
                self.kit = ServoKit(channels=16)
                self.enabled = True
                print(f"[ServoController] ServoKit initialized, channel={self.channel}")
            else:
                print("[ServoController] ServoKit library not found!")
        except Exception as e:
            print(f"[ServoController] Init failed: {e}")
            self.enabled = False


    # angle_to_pwm is no longer needed with ServoKit

    def set_angle(self, angle):
        if not self.enabled:
            print(f"[ServoController] set_angle called but controller not enabled!")
            return
        # Restrict to ±30° from center (60–120°)
        angle = max(60, min(120, angle))
        # Only update if angle changes by more than 10 degrees and at least 0.5s since last update
        now = time.time()
        if abs(angle - self._last_angle) < 10:
            print(f"[ServoController] set_angle: change <10°, skipping update (last={self._last_angle}, new={angle})")
            return
        if now - self._last_update_time < 0.5:
            print(f"[ServoController] set_angle: debounce <0.5s, skipping update")
            return
        print(f"[ServoController] set_angle called with: {angle}")
        try:
            self.kit.servo[self.channel].angle = angle
            self._last_angle = angle
            self._last_update_time = now
        except Exception as e:
            print(f"[ServoController] set_angle error: {e}")

    def track_person(self, keypoints, frame_shape):
        # keypoints: list of (x, y, conf) tuples or dicts for 17 landmarks
        # frame_shape: (height, width, ...)
        print(f"[ServoController] track_person called, enabled={self.enabled}, keypoints={keypoints}, frame_shape={frame_shape}")
        if not self.enabled or not keypoints:
            print(f"[ServoController] track_person: not enabled or no keypoints")
            return
        width = frame_shape[1]
        # Use nose (keypoint 0) as target
        nose = keypoints[0]
        # Support both tuple/list and dict
        if isinstance(nose, dict):
            conf = nose.get('confidence', nose.get('conf', 1.0))
            x = nose.get('x', 0)
        else:
            conf = nose[2] if len(nose) > 2 else 1.0
            x = nose[0]
        print(f"[ServoController] nose x={x}, conf={conf}, width={width}")
        if conf < 0.2:
            print(f"[ServoController] track_person: low confidence {conf}")
            return  # Low confidence
        
        # DEAD ZONE: If person is already centered (within 35% of frame center), don't move
        center_x = width / 2
        x_from_center = abs(x - center_x)
        dead_zone_radius = width * 0.35  # 35% of frame width
        
        if x_from_center < dead_zone_radius:
            print(f"[ServoController] Person centered (x={x}, center={center_x}, offset={x_from_center:.1f}px) - no adjustment needed")
            return
        
        # Map x position to angle (left=60, right=120)
        angle = int(60 + (x / width) * (120 - 60))
        print(f"[ServoController] Calculated angle: {angle}")
        self.set_angle(angle)

    def close(self):
        # ServoKit does not require explicit deinit
        self.enabled = False

