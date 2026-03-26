"""
PERSON_TRACKER.PY - 30-min Person Locking System
Uses face recognition + spatial tracking
Date: 2025
"""

import cv2
import numpy as np
import face_recognition
import time
from typing import Optional, Tuple, List, Dict


class PersonTracker:
    """
    Tracks a locked person for 30 minutes using:
    1. Face recognition (primary)
    2. Spatial tracking (fallback)
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        
        # Lock state
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.lock_duration = 30 * 60  # 30 minutes in seconds
        
        # Face recognition
        self.locked_face_encoding = None
        self.face_match_threshold = 0.6
        
        # Spatial tracking (fallback)
        self.locked_bbox = None
        self.bbox_iou_threshold = 0.5
        
        # Tracking confidence
        self.last_match_time = None
        self.tracking_lost_threshold = 3.0  # seconds
        
        print("✅ PersonTracker initialized (Face + Spatial)")
    
    # ── Face Recognition ──────────────────────────────────────────────────────
    
    def _extract_face_encoding(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[np.ndarray]:
        """
        Extract face encoding from a person's bounding box
        
        Args:
            frame: Full frame image
            bbox: (x1, y1, x2, y2) person bounding box
        
        Returns:
            128D face encoding or None if no face detected
        """
        try:
            x1, y1, x2, y2 = bbox
            # Expand bbox slightly to capture full face
            h, w = frame.shape[:2]
            x1 = max(0, x1 - 20)
            y1 = max(0, y1 - 20)
            x2 = min(w, x2 + 20)
            y2 = min(h, y2 + 20)
            
            person_crop = frame[y1:y2, x1:x2]
            
            # Detect faces in crop
            rgb_crop = cv2.cvtColor(person_crop, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_crop, model='hog')
            
            if not face_locations:
                return None
            
            # Get encoding for first face
            face_encodings = face_recognition.face_encodings(rgb_crop, face_locations)
            if face_encodings:
                return face_encodings[0]
            
        except Exception as e:
            print(f"⚠️  Face extraction error: {e}")
        
        return None
    
    def _match_face(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> bool:
        """Check if face in bbox matches locked face"""
        if self.locked_face_encoding is None:
            return False
        
        current_encoding = self._extract_face_encoding(frame, bbox)
        if current_encoding is None:
            return False
        
        # Compare faces
        distance = face_recognition.face_distance([self.locked_face_encoding], current_encoding)[0]
        match = distance < self.face_match_threshold
        
        if match:
            print(f"✅ Face match! (distance: {distance:.3f})")
        
        return match
    
    # ── Spatial Tracking ──────────────────────────────────────────────────────
    
    def _calculate_iou(self, bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]) -> float:
        """Calculate Intersection over Union between two bounding boxes"""
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2
        
        # Intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i < x1_i or y2_i < y1_i:
            return 0.0
        
        inter_area = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Union
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = area1 + area2 - inter_area
        
        return inter_area / union_area if union_area > 0 else 0.0
    
    def _match_spatial(self, bbox: Tuple[int, int, int, int]) -> bool:
        """Check if bbox overlaps with locked person's position"""
        if self.locked_bbox is None:
            return False
        
        iou = self._calculate_iou(self.locked_bbox, bbox)
        match = iou > self.bbox_iou_threshold
        
        if match:
            # Update locked bbox to current position (smooth tracking)
            self.locked_bbox = bbox
            print(f"✅ Spatial match! (IoU: {iou:.3f})")
        
        return match
    
    # ── Public API ────────────────────────────────────────────────────────────
    
    def lock_person(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> bool:
        """
        Lock onto a person for 30 minutes
        
        Args:
            frame: Current frame
            bbox: Person's bounding box (x1, y1, x2, y2)
        
        Returns:
            True if lock successful
        """
        if self.is_locked:
            print("⚠️  Already locked to a user")
            return False
        
        # Extract face encoding
        face_encoding = self._extract_face_encoding(frame, bbox)
        
        if face_encoding is None:
            print("⚠️  No face detected - using spatial tracking only")
        
        # Lock the person
        self.is_locked = True
        self.locked_user_id = f"user_{int(time.time())}"
        self.lock_start_time = time.time()
        self.locked_face_encoding = face_encoding
        self.locked_bbox = bbox
        self.last_match_time = time.time()
        
        print(f"🔒 LOCKED to {self.locked_user_id} for 30 minutes")
        return True
    
    def find_locked_person(self, frame: np.ndarray, detections: List[Dict]) -> Optional[Dict]:
        """
        Find the locked person among multiple detections
        
        Args:
            frame: Current frame
            detections: List of person detections from YOLOv8
                       Each detection: {'bbox': (x1,y1,x2,y2), 'confidence': float}
        
        Returns:
            The locked person's detection or None if not found
        """
        if not self.is_locked:
            return None
        
        # Check if session expired
        elapsed = time.time() - self.lock_start_time
        if elapsed >= self.lock_duration:
            print(f"⏱️  Session complete! ({elapsed/60:.1f} minutes)")
            self.unlock()
            return None
        
        # Try to match each detection
        for detection in detections:
            bbox = detection['bbox']
            
            # Try face recognition first (most reliable)
            if self.locked_face_encoding is not None:
                if self._match_face(frame, bbox):
                    self.last_match_time = time.time()
                    return detection
            
            # Fallback to spatial tracking
            if self._match_spatial(bbox):
                self.last_match_time = time.time()
                return detection
        
        # Check if tracking lost for too long
        if time.time() - self.last_match_time > self.tracking_lost_threshold:
            print("⚠️  Tracking lost for 3 seconds - person may have left")
        
        return None
    
    def unlock(self):
        """Unlock current user and reset"""
        if self.is_locked:
            print(f"🔓 UNLOCKED {self.locked_user_id}")
        
        self.is_locked = False
        self.locked_user_id = None
        self.lock_start_time = None
        self.locked_face_encoding = None
        self.locked_bbox = None
        self.last_match_time = None
    
    def get_status(self) -> Dict:
        """Get current tracking status"""
        if not self.is_locked:
            return {
                'locked': False,
                'user_id': None,
                'time_remaining': 0,
                'time_elapsed': 0
            }
        
        elapsed = time.time() - self.lock_start_time
        remaining = max(0, self.lock_duration - elapsed)
        
        return {
            'locked': True,
            'user_id': self.locked_user_id,
            'time_remaining': remaining,
            'time_elapsed': elapsed,
            'has_face': self.locked_face_encoding is not None
        }


# ── Test ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🧪 Testing PersonTracker")
    
    tracker = PersonTracker()
    
    # Simulate locking
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    dummy_bbox = (100, 100, 300, 400)
    
    tracker.lock_person(dummy_frame, dummy_bbox)
    
    status = tracker.get_status()
    print(f"Status: {status}")
    
    print("✅ PersonTracker test complete")