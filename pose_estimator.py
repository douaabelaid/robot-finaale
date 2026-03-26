"""
POSE_ESTIMATOR.PY - YOLOv8 Pose Estimation
Updated with multi-person detection support
Date: 2025
"""

import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional


class PoseEstimator:
    """
    YOLOv8-pose for human pose estimation
    Supports both single and multi-person detection
    """

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.model = None
        self.initialize_model()

    def initialize_model(self):
        """Load YOLOv8-pose model"""
        try:
            from ultralytics import YOLO
            model_path = self.config.get('model_path', 'yolov8n-pose.pt')
            self.model = YOLO(model_path)
            print(f"✅ YOLOv8-pose model loaded: {model_path}")
        except Exception as e:
            print(f"❌ Error loading model: {e}")
            raise

    def detect_people(self, frame: np.ndarray) -> List[Dict]:
        """
        Detect all people in frame (bounding boxes only, no pose)
        
        Args:
            frame: Input image
        
        Returns:
            List of detections: [{'bbox': (x1,y1,x2,y2), 'confidence': float}, ...]
        """
        try:
            # Run detection only (faster than full pose)
            results = self.model(frame, verbose=False, classes=[0])  # class 0 = person
            
            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue
                
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    confidence = float(box.conf[0])
                    
                    detections.append({
                        'bbox': (int(x1), int(y1), int(x2), int(y2)),
                        'confidence': confidence
                    })
            
            return detections
            
        except Exception as e:
            print(f"⚠️  Detection error: {e}")
            return []

    def process(self, frame: np.ndarray, person_bbox: Optional[Tuple[int, int, int, int]] = None) -> Optional[Dict]:
        """
        Process frame and extract pose keypoints
        
        Args:
            frame: Input image
            person_bbox: Optional bounding box to focus on specific person
                        If None, processes first detected person
        
        Returns:
            Pose result dict or None if no person detected
        """
        try:
            results = self.model(frame, verbose=False)

            for result in results:
                boxes = result.boxes
                keypoints = result.keypoints

                if boxes is None or keypoints is None:
                    continue

                # If specific bbox provided, find matching detection
                if person_bbox is not None:
                    matched_idx = self._find_matching_detection(boxes, person_bbox)
                    if matched_idx is None:
                        continue
                    box_idx = matched_idx
                else:
                    # Use first detection
                    if len(boxes) == 0:
                        continue
                    box_idx = 0

                # Extract keypoints for matched person
                kp = keypoints[box_idx].xy[0].cpu().numpy()  # Shape: (17, 2)
                conf = keypoints[box_idx].conf[0].cpu().numpy()  # Shape: (17,)

                # Get bounding box
                x1, y1, x2, y2 = boxes[box_idx].xyxy[0].cpu().numpy()

                # Convert to landmark format
                landmarks = []
                for i in range(len(kp)):
                    landmarks.append({
                        'x': float(kp[i][0]),
                        'y': float(kp[i][1]),
                        'visibility': float(conf[i])
                    })

                return {
                    'landmarks': landmarks,
                    'bbox': (int(x1), int(y1), int(x2), int(y2)),
                    'num_people': len(boxes)
                }

        except Exception as e:
            print(f"⚠️  Pose estimation error: {e}")

        return None

    def _find_matching_detection(self, boxes, target_bbox: Tuple[int, int, int, int]) -> Optional[int]:
        """
        Find which detection matches the target bounding box
        
        Args:
            boxes: YOLOv8 boxes object
            target_bbox: Target bounding box (x1, y1, x2, y2)
        
        Returns:
            Index of matching detection or None
        """
        best_iou = 0.3  # Minimum IoU threshold
        best_idx = None
        
        for idx, box in enumerate(boxes):
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            current_bbox = (int(x1), int(y1), int(x2), int(y2))
            
            iou = self._calculate_iou(current_bbox, target_bbox)
            if iou > best_iou:
                best_iou = iou
                best_idx = idx
        
        return best_idx
    
    def _calculate_iou(self, bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]) -> float:
        """Calculate Intersection over Union"""
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2
        
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i < x1_i or y2_i < y1_i:
            return 0.0
        
        inter_area = (x2_i - x1_i) * (y2_i - y1_i)
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = area1 + area2 - inter_area
        
        return inter_area / union_area if union_area > 0 else 0.0

    def draw_landmarks(
        self,
        frame: np.ndarray,
        pose_result: Dict,
        color: Tuple[int, int, int] = (0, 255, 0)
    ) -> np.ndarray:
        """
        Draw pose skeleton on frame
        
        Args:
            frame: Input image
            pose_result: Result from process()
            color: Color for skeleton (BGR)
        
        Returns:
            Frame with skeleton drawn
        """
        if pose_result is None:
            return frame

        landmarks = pose_result['landmarks']
        h, w = frame.shape[:2]

        # COCO skeleton connections
        connections = [
            (0, 1), (0, 2), (1, 3), (2, 4),  # Head
            (5, 6),  # Shoulders
            (5, 7), (7, 9),  # Left arm
            (6, 8), (8, 10),  # Right arm
            (5, 11), (6, 12),  # Torso
            (11, 12),  # Hips
            (11, 13), (13, 15),  # Left leg
            (12, 14), (14, 16),  # Right leg
        ]

        # Draw connections
        for start_idx, end_idx in connections:
            if start_idx >= len(landmarks) or end_idx >= len(landmarks):
                continue

            start = landmarks[start_idx]
            end = landmarks[end_idx]

            if start['visibility'] > 0.5 and end['visibility'] > 0.5:
                pt1 = (int(start['x']), int(start['y']))
                pt2 = (int(end['x']), int(end['y']))
                cv2.line(frame, pt1, pt2, color, 2)

        # Draw keypoints
        for lm in landmarks:
            if lm['visibility'] > 0.5:
                x = int(lm['x'])
                y = int(lm['y'])
                cv2.circle(frame, (x, y), 4, color, -1)
                cv2.circle(frame, (x, y), 5, (255, 255, 255), 1)

        # Draw bounding box
        x1, y1, x2, y2 = pose_result['bbox']
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        return frame

    def close(self):
        """Cleanup resources"""
        print("🛑 PoseEstimator closed")


# ── Test ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🧪 Testing multi-person PoseEstimator")

    estimator = PoseEstimator()

    cap = cv2.VideoCapture(0)

    print("Press 'q' to quit")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        # Detect all people
        detections = estimator.detect_people(frame)
        print(f"Detected {len(detections)} people")

        # Process first person
        if detections:
            pose = estimator.process(frame, detections[0]['bbox'])
            if pose:
                frame = estimator.draw_landmarks(frame, pose)

        cv2.imshow("Multi-Person Test", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("✅ Test complete")