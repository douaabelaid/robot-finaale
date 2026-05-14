#!/usr/bin/env python3
"""
PROPERLY FIXED Rep Counter - Only counts when person is detected
"""

import numpy as np
import time

class ProperSquatCounter:
    """Rep counter that only works when person is detected"""
    
    def __init__(self):
        self.rep_count = 0
        self.state = "ready"
        self.last_knee_angle = None
        self.min_angle_threshold = 110  # Relaxed threshold
        self.max_angle_threshold = 150
        self.movement_threshold = 20
        self.last_update = time.time()
        self.person_detected = False
        
    def calculate_knee_angle(self, keypoints):
        """Calculate knee angle from VALID keypoints"""
        try:
            if not keypoints or len(keypoints) < 16:
                return None
                
            # COCO keypoints: hip=11, knee=13, ankle=15
            hip = keypoints[11]
            knee = keypoints[13] 
            ankle = keypoints[15]
            
            # Strict validation - all points must be valid and reasonable
            if (hip[0] <= 0 or hip[1] <= 0 or 
                knee[0] <= 0 or knee[1] <= 0 or 
                ankle[0] <= 0 or ankle[1] <= 0):
                return None
            
            # Additional validation - points should be in reasonable positions
            if (hip[0] > 1000 or hip[1] > 1000 or
                knee[0] > 1000 or knee[1] > 1000 or
                ankle[0] > 1000 or ankle[1] > 1000):
                return None
            
            # Calculate vectors
            hip_to_knee = np.array([knee[0] - hip[0], knee[1] - hip[1]])
            knee_to_ankle = np.array([ankle[0] - knee[0], ankle[1] - knee[1]])
            
            # Check if vectors are reasonable
            if np.linalg.norm(hip_to_knee) < 10 or np.linalg.norm(knee_to_ankle) < 10:
                return None
            
            # Calculate angle
            cos_angle = np.dot(hip_to_knee, knee_to_ankle) / (
                np.linalg.norm(hip_to_knee) * np.linalg.norm(knee_to_ankle)
            )
            cos_angle = np.clip(cos_angle, -1.0, 1.0)
            angle = np.arccos(cos_angle) * 180 / np.pi
            
            return angle
            
        except Exception as e:
            return None
    
    def validate_person(self, keypoints):
        """Strict validation that a person is actually detected"""
        if not keypoints or len(keypoints) < 16:
            return False
        
        # Count valid keypoints
        valid_count = 0
        for kp in keypoints:
            if len(kp) >= 2 and kp[0] > 0 and kp[1] > 0 and kp[0] < 1000 and kp[1] < 1000:
                valid_count += 1
        
        # Need at least 8 valid keypoints for a person
        return valid_count >= 8
    
    def update(self, keypoints):
        """Update counter - ONLY when person is detected"""
        current_time = time.time()
        
        # Rate limiting
        if current_time - self.last_update < 0.2:
            return self.rep_count, self.state
        
        self.last_update = current_time
        
        # FIRST: Validate person detection
        self.person_detected = self.validate_person(keypoints)
        
        if not self.person_detected:
            # NO PERSON = NO COUNTING
            # Reset state when person leaves
            if self.state != "ready":
                print("👤 Person left - resetting counter state")
                self.state = "ready"
                self.last_knee_angle = None
            return self.rep_count, self.state
        
        # SECOND: Calculate knee angle (only if person detected)
        knee_angle = self.calculate_knee_angle(keypoints)
        
        if knee_angle is None:
            return self.rep_count, self.state
        
        # THIRD: Process movement (only with valid angle)
        if self.last_knee_angle is not None:
            angle_change = abs(knee_angle - self.last_knee_angle)
            
            # Require significant movement
            if angle_change > 10:
                if self.state == "ready":
                    # Starting to squat
                    if knee_angle < self.max_angle_threshold:
                        self.state = "going_down"
                        print(f"🔽 Starting squat - angle: {knee_angle:.1f}°")
                        
                elif self.state == "going_down":
                    # Reached bottom and coming back up
                    if knee_angle < self.min_angle_threshold and knee_angle > self.last_knee_angle + self.movement_threshold:
                        self.state = "going_up"
                        self.rep_count += 1
                        print(f"🔼 Squat completed! Rep #{self.rep_count} - angle: {knee_angle:.1f}°")
                        
                elif self.state == "going_up":
                    # Return to standing
                    if knee_angle > self.max_angle_threshold:
                        self.state = "ready"
                        print(f"✅ Ready for next squat - angle: {knee_angle:.1f}°")
        
        self.last_knee_angle = knee_angle
        return self.rep_count, self.state
    
    def reset(self):
        """Reset counter"""
        self.rep_count = 0
        self.state = "ready"
        self.last_knee_angle = None
        self.person_detected = False
        print("🔄 Counter reset")

# Test the fixed counter
if __name__ == "__main__":
    print("🧪 Testing ProperSquatCounter...")
    counter = ProperSquatCounter()
    
    # Test 1: No keypoints
    print("\n1. No keypoints:")
    result = counter.update([])
    print(f"   Person detected: {counter.person_detected}")
    print(f"   Result: {result}")
    
    # Test 2: Invalid keypoints
    print("\n2. Invalid keypoints:")
    result = counter.update([[0, 0]] * 20)
    print(f"   Person detected: {counter.person_detected}")
    print(f"   Result: {result}")
    
    # Test 3: Valid keypoints
    print("\n3. Valid keypoints:")
    valid_keypoints = [
        [100, 50],   # nose
        [95, 55], [105, 55],   # eyes
        [90, 60], [110, 60],   # ears
        [85, 80], [115, 80],   # shoulders
        [80, 120], [120, 120], # elbows
        [75, 160], [125, 160], # wrists
        [90, 200], [110, 200], # hips  <- index 11, 12
        [85, 280], [115, 280], # knees <- index 13, 14
        [80, 360], [120, 360]  # ankles <- index 15, 16
    ]
    result = counter.update(valid_keypoints)
    print(f"   Person detected: {counter.person_detected}")
    print(f"   Result: {result}")
    
    print("\n✅ Test completed")
