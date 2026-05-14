"""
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

        if not self.is_locked:
            return False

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
