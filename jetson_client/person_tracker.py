"""
<<<<<<< HEAD
person_tracker.py - Wrapper around root PersonTracker
Adds update() / lock_person() / unlock() interface
expected by jetson_client/main.py
"""

import sys
import os
import importlib.util

# Load root person_tracker.py directly to avoid circular import
_root_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'person_tracker.py'
)
_spec   = importlib.util.spec_from_file_location("person_tracker_root", _root_path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
_RootPersonTracker = _module.PersonTracker


class PersonTracker(_RootPersonTracker):
    """
    Extends root PersonTracker with the update() interface
    expected by jetson_client/main.py.
    """

    def __init__(self, config: dict = None):
        super().__init__(config)
        self._locked = False
        self._last_frame = None

    def update(self, keypoints: list, frame) -> bool:
        """
        Called every frame.
        Returns True if a person is currently locked and visible.
        keypoints : list of landmark dicts from PoseEstimator
        frame     : current annotated frame (used for histogram matching)
        """
        self._last_frame = frame
=======
person_tracker.py - Enhanced Person Tracking for Jetson Client  
Standalone implementation with proper servo integration
"""

import time
import numpy as np
from typing import List, Dict, Optional, Tuple


class PersonTracker:
    """
    Enhanced person tracking for fitness coaching.
    Handles person detection, locking, and position tracking for servo control.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.last_match_time = None
        self.tracking_lost_threshold = self.config.get('lost_threshold', 3.0)
        
        # Tracking state
        self._last_frame = None
        self._last_keypoints = []
        self._center_position = {'x': 0.5, 'y': 0.5}  # Normalized coordinates
        
        print("PersonTracker initialized (Enhanced with servo integration)")

    def update(self, keypoints: list, frame) -> bool:
        """
        Update tracking with current frame and keypoints.
        Returns True if person is tracked and locked.
        """
        self._last_frame = frame
        self._last_keypoints = keypoints

        # Auto-lock if person detected with full body landmarks
        if not self.is_locked and keypoints and self._has_full_body(keypoints):
            print("🎯 Person detected with 17 landmarks - auto-locking for tracking...")
            self.lock_person(frame)
            return True
>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58

        if not self.is_locked:
            return False

<<<<<<< HEAD
        # If locked, check if person is still visible via keypoints
        if keypoints and len(keypoints) > 0:
            self.last_match_time = __import__('time').time()
            return True

        # Lost — check timeout
        import time
        if self.last_match_time and (time.time() - self.last_match_time) > self.tracking_lost_threshold:
            print("Tracking lost — unlocking")
            self.unlock()
            return False

        return False

    def lock_person(self, frame=None, bbox=None):
        """
        Lock onto the current person.
        Called from keyboard 'l' or web command 'lock'.
        """
        import time
        import numpy as np

        # Use last known frame if none provided
        if frame is None:
            frame = self._last_frame

        # Use a dummy full-frame bbox if none provided
        if bbox is None and frame is not None:
            h, w = frame.shape[:2]
            bbox = (0, 0, w, h)

        if bbox is None:
            # Fallback: just set locked manually
            self.is_locked       = True
            self.locked_user_id  = f"user_{int(time.time())}"
            self.lock_start_time = time.time()
            self.last_match_time = time.time()
            print(f"Person locked (no frame): {self.locked_user_id}")
            return True

        return super().lock_person(frame, bbox)

    def unlock(self):
        """Unlock and reset state."""
        super().unlock()
        self._locked = False
=======
        # Update center position if person is visible
        if keypoints and len(keypoints) > 0:
            self._update_center_position(keypoints)
            self.last_match_time = time.time()
            return True

        # Check if tracking is lost
        if self.last_match_time and (time.time() - self.last_match_time) > self.tracking_lost_threshold:
            print("⚠️ Tracking lost - unlocking")
            self.unlock()
            return False

        return self.is_locked

    def _update_center_position(self, keypoints: list):
        """Update the center position based on keypoints."""
        if not keypoints or len(keypoints) < 17:
            return
        
        try:
            # Use shoulder keypoints for center calculation (COCO format)
            left_shoulder = keypoints[5]   # Left shoulder
            right_shoulder = keypoints[6]  # Right shoulder
            
            # Handle different keypoint formats
            if isinstance(left_shoulder, dict) and 'x' in left_shoulder:
                left_vis = left_shoulder.get('visibility', 1.0)
                right_vis = right_shoulder.get('visibility', 1.0)
                
                if left_vis > 0.5 and right_vis > 0.5:
                    center_x = (left_shoulder['x'] + right_shoulder['x']) / 2.0
                    center_y = (left_shoulder['y'] + right_shoulder['y']) / 2.0
                    
                    # Normalize to frame coordinates if needed
                    if center_x > 1.0:  # Pixel coordinates
                        # Assume 320x240 frame size from config
                        frame_width = 320
                        frame_height = 240
                        center_x /= frame_width
                        center_y /= frame_height
                    
                    self._center_position = {'x': center_x, 'y': center_y}
                    
        except (IndexError, KeyError, TypeError) as e:
            # Silently handle format errors
            pass

    def get_target_position(self) -> Optional[Dict]:
        """Get the current target position for servo tracking."""
        if not self.is_locked:
            return None
        
        return self._center_position.copy()

    def lock_person(self, frame=None, bbox=None) -> bool:
        """
        Lock onto the current person for tracking.
        """
        try:
            import time
            
            self.is_locked = True
            self.locked_user_id = f"user_{int(time.time())}"
            self.lock_start_time = time.time()
            self.last_match_time = time.time()
            
            if frame is not None:
                self._last_frame = frame
            
            print(f"🔒 Person locked for tracking: {self.locked_user_id}")
            return True
            
        except Exception as e:
            print(f"⚠️ Lock person failed: {e}")
            return False

    def unlock(self):
        """Unlock the current person and reset tracking."""
        if self.is_locked:
            print(f"🔓 Person unlocked: {self.locked_user_id}")
        
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.last_match_time = None
        self._center_position = {'x': 0.5, 'y': 0.5}

    def get_status(self) -> Dict:
        """Get current tracking status."""
        return {
            'is_locked': self.is_locked,
            'user_id': self.locked_user_id,
            'lock_duration': time.time() - self.lock_start_time if self.lock_start_time else 0,
            'center_position': self._center_position.copy(),
            'has_keypoints': len(self._last_keypoints) > 0 if self._last_keypoints else False
        }

    def _has_full_body(self, keypoints: list) -> bool:
        """
        Check if keypoints contain full body landmarks with good visibility.
        Requires at least 17 keypoints with key joints visible.
        """
        if not keypoints or len(keypoints) < 17:
            return False
        
        # Check essential landmarks for squat detection
        essential_indices = [5, 6, 11, 12, 13, 14, 15, 16]  # shoulders, hips, knees, ankles
        
        try:
            visible_count = 0
            for idx in essential_indices:
                if idx < len(keypoints):
                    kp = keypoints[idx]
                    if isinstance(kp, dict):
                        visibility = kp.get('visibility', 1.0)
                        if visibility > 0.5:
                            visible_count += 1
                    else:
                        # Assume other formats are visible
                        visible_count += 1
            
            return visible_count >= 6  # At least 6 of 8 essential joints
        except Exception:
            return False
    
    # Alias methods for compatibility
    def update_target(self, keypoints: list):
        """Alias for update() method for backward compatibility."""
        return self.update(keypoints, self._last_frame)
        
    @property 
    def locked_id(self):
        """Alias for locked_user_id."""
        return self.locked_user_id

>>>>>>> e51caa3235f3b42600f41ca5d6fa3d021b33de58
