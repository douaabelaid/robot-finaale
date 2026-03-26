"""
PERSON_TRACKER.PY - 30-min Person Locking System
Uses Color Histogram (HSV) + Spatial IoU tracking
NO face_recognition / NO dlib — compatible Jetson Nano ARM
Date: 2025
"""

import cv2
import numpy as np
import time
from typing import Optional, Tuple, List, Dict


class PersonTracker:
    """
    Tracks a locked person for 30 minutes using:
    1. Color histogram matching (HSV torso region) — primary
    2. Spatial IoU tracking — fallback
    No external libs required beyond OpenCV + numpy.
    """

    def __init__(self, config: dict = None):
        self.config = config or {}

        # Lock state
        self.is_locked        = False
        self.locked_user_id   = None
        self.lock_start_time  = None
        self.lock_duration    = 30 * 60  # 30 minutes

        # Color histogram signature
        self.locked_histogram      = None
        self.hist_match_threshold  = 0.70   # cv2.HISTCMP_CORREL >= 0.70

        # Spatial tracking (fallback)
        self.locked_bbox           = None
        self.bbox_iou_threshold    = 0.35   # relaxed for movement

        # Lost tracking
        self.last_match_time           = None
        self.tracking_lost_threshold   = 5.0  # seconds

        print("✅ PersonTracker initialized (Color Histogram + Spatial IoU)")

    # ── Histogram ─────────────────────────────────────────────────────────────

    def _extract_torso_histogram(
        self,
        frame: np.ndarray,
        bbox:  Tuple[int, int, int, int]
    ) -> Optional[np.ndarray]:
        """
        Extract HSV histogram from the torso region (middle 50% of bbox height).
        This is the color signature used to re-identify the person.
        """
        try:
            x1, y1, x2, y2 = bbox
            h_box = y2 - y1
            # Torso = middle 50% of bounding box height
            torso_y1 = y1 + int(h_box * 0.25)
            torso_y2 = y1 + int(h_box * 0.75)
            torso_x1 = max(0, x1 + int((x2 - x1) * 0.1))
            torso_x2 = min(frame.shape[1], x2 - int((x2 - x1) * 0.1))

            torso = frame[torso_y1:torso_y2, torso_x1:torso_x2]
            if torso.size == 0:
                return None

            hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist(
                [hsv], [0, 1], None,
                [16, 16],
                [0, 180, 0, 256]
            )
            cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
            return hist

        except Exception as e:
            print(f"⚠️  Histogram extraction error: {e}")
            return None

    def _match_histogram(
        self,
        frame: np.ndarray,
        bbox:  Tuple[int, int, int, int]
    ) -> bool:
        """Compare current histogram with locked person's histogram."""
        if self.locked_histogram is None:
            return False

        current_hist = self._extract_torso_histogram(frame, bbox)
        if current_hist is None:
            return False

        score = cv2.compareHist(
            self.locked_histogram,
            current_hist,
            cv2.HISTCMP_CORREL
        )
        return score >= self.hist_match_threshold

    # ── Spatial IoU ───────────────────────────────────────────────────────────

    def _calculate_iou(
        self,
        bbox1: Tuple[int, int, int, int],
        bbox2: Tuple[int, int, int, int]
    ) -> float:
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2

        x1_i = max(x1_1, x1_2);  y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2);  y2_i = min(y2_1, y2_2)

        if x2_i < x1_i or y2_i < y1_i:
            return 0.0

        inter  = (x2_i - x1_i) * (y2_i - y1_i)
        area1  = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2  = (x2_2 - x1_2) * (y2_2 - y1_2)
        union  = area1 + area2 - inter
        return inter / union if union > 0 else 0.0

    def _match_spatial(self, bbox: Tuple[int, int, int, int]) -> bool:
        if self.locked_bbox is None:
            return False
        iou = self._calculate_iou(self.locked_bbox, bbox)
        if iou > self.bbox_iou_threshold:
            self.locked_bbox = bbox   # update position
            return True
        return False

    # ── Public API ────────────────────────────────────────────────────────────

    def lock_person(
        self,
        frame: np.ndarray,
        bbox:  Tuple[int, int, int, int]
    ) -> bool:
        if self.is_locked:
            print("⚠️  Already locked to a user")
            return False

        hist = self._extract_torso_histogram(frame, bbox)
        if hist is None:
            print("⚠️  Histogram extraction failed — spatial-only tracking")

        self.is_locked        = True
        self.locked_user_id   = f"user_{int(time.time())}"
        self.lock_start_time  = time.time()
        self.locked_histogram = hist
        self.locked_bbox      = bbox
        self.last_match_time  = time.time()

        print(f"🔒 LOCKED to {self.locked_user_id} for 30 minutes")
        return True

    def find_locked_person(
        self,
        frame:      np.ndarray,
        detections: List[Dict]
    ) -> Optional[Dict]:
        if not self.is_locked:
            return None

        elapsed = time.time() - self.lock_start_time
        if elapsed >= self.lock_duration:
            print(f"⏱️  Session complete! ({elapsed/60:.1f} min)")
            self.unlock()
            return None

        for detection in detections:
            bbox = detection['bbox']

            # 1 — Color histogram (primary)
            if self.locked_histogram is not None:
                if self._match_histogram(frame, bbox):
                    self.last_match_time = time.time()
                    self.locked_bbox     = bbox
                    return detection

            # 2 — Spatial IoU (fallback)
            if self._match_spatial(bbox):
                self.last_match_time = time.time()
                # Refresh histogram from new position
                new_hist = self._extract_torso_histogram(frame, bbox)
                if new_hist is not None:
                    self.locked_histogram = new_hist
                return detection

        if time.time() - self.last_match_time > self.tracking_lost_threshold:
            print("⚠️  Tracking lost — person may have left frame")

        return None

    def unlock(self):
        if self.is_locked:
            print(f"🔓 UNLOCKED {self.locked_user_id}")
        self.is_locked        = False
        self.locked_user_id   = None
        self.lock_start_time  = None
        self.locked_histogram = None
        self.locked_bbox      = None
        self.last_match_time  = None

    def get_status(self) -> Dict:
        if not self.is_locked:
            return {
                'locked':         False,
                'user_id':        None,
                'time_remaining': 0,
                'time_elapsed':   0
            }
        elapsed   = time.time() - self.lock_start_time
        remaining = max(0, self.lock_duration - elapsed)
        return {
            'locked':         True,
            'user_id':        self.locked_user_id,
            'time_remaining': remaining,
            'time_elapsed':   elapsed,
            'has_histogram':  self.locked_histogram is not None
        }


# ── Test ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🧪 Testing PersonTracker (no face_recognition)")
    tracker     = PersonTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    dummy_bbox  = (100, 100, 300, 400)
    tracker.lock_person(dummy_frame, dummy_bbox)
    status = tracker.get_status()
    print(f"Status: {status}")
    print("✅ PersonTracker test complete")