"""
pose_estimator.py - Wrapper around root PoseEstimator
Adds process_frame() interface expected by jetson_client/main.py
"""

import sys
import os
import cv2
import importlib.util

# Load the ROOT pose_estimator.py directly by file path (avoids circular import)
_root_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pose_estimator.py')
_spec = importlib.util.spec_from_file_location("pose_estimator_root", _root_path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
_RootPoseEstimator = _module.PoseEstimator


class PoseEstimator(_RootPoseEstimator):
    """
    Extends root PoseEstimator with process_frame() interface.
    process_frame(frame) -> (keypoints_list, annotated_frame)
    """

    def process_frame(self, frame):
        """
        Run pose estimation on a full frame.
        Returns:
            keypoints : list of 17 landmark dicts (or empty list if no person)
            annotated : frame with skeleton drawn on it
        """
        annotated = frame.copy()

        try:
            result = self.process(frame)

            if result is None:
                return [], annotated

            landmarks = result['landmarks']
            annotated = self.draw_landmarks(annotated, result, color=(0, 255, 0))

            return landmarks, annotated

        except Exception as e:
            print(f"process_frame error: {e}")
            return [], annotated
