"""
CAMERA_CAPTURE.PY - Video Capture for Jetson Nano
Supports USB, CSI, and OAK-D Lite (DepthAI) cameras
Date: 2025
"""

import cv2
import threading
import time


class CameraCapture:
    """
    Video capture handler with support for USB and CSI cameras
    Optimized for Jetson Nano
    """

    def __init__(self, width=640, height=480, device=0, use_csi=False, fps=30):
        """
        Initialize camera capture

        Args:
            width: Frame width
            height: Frame height
            device: Camera device ID (for USB cameras)
            use_csi: Use CSI camera interface (Jetson only)
            fps: Target frame rate
        """
        self.width = width
        self.height = height
        self.device = device
        self.use_csi = use_csi
        self.fps = fps
        self.cap = None

        # Threading for async capture
        self.frame = None
        self.ret = False
        self.stopped = False
        self.thread = None
        self.lock = threading.Lock()

    def start(self):
        """
        Start video capture

        Returns:
            bool: True if successful
        """
        if self.use_csi:
            # GStreamer pipeline for CSI camera on Jetson
            gst_str = (
                "nvarguscamerasrc ! "
                f"video/x-raw(memory:NVMM), width={{self.width}}, height={{self.height}}, "
                f"framerate={{self.fps}}/1, format=NV12 ! "
                "nvvidconv flip-method=0 ! "
                f"video/x-raw, width={{self.width}}, height={{self.height}}, format=BGRx ! "
                "videoconvert ! "
                "video/x-raw, format=BGR ! "
                "appsink"
            )
            self.cap = cv2.VideoCapture(gst_str, cv2.CAP_GSTREAMER)
            print(f"📷 Attempting CSI camera with GStreamer...")
        else:
            # Standard USB camera
            self.cap = cv2.VideoCapture(self.device)
            print(f"📷 Attempting USB camera (device {{self.device}})...")

        if self.cap.isOpened():
            if not self.use_csi:
                # Set properties for USB cameras
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                self.cap.set(cv2.CAP_PROP_FPS, self.fps)

            # Read test frame
            ret, frame = self.cap.read()
            if ret:
                print(f"✅ Camera started ({{'CSI' if self.use_csi else 'USB'}})")
                print(f"   Resolution: {{frame.shape[1]}}x{{frame.shape[0]}}")

                # Start background capture thread
                self.stopped = False
                self.thread = threading.Thread(target=self._update, daemon=True)
                self.thread.start()
                return True
            else:
                print("❌ Camera opened but failed to read frame")
                self.cap.release()
                return False
        else:
            print("❌ Camera failed to open")
            return False

    def _update(self):
        """Background thread to continuously read frames"""
        while not self.stopped:
            if self.cap.isOpened():
                ret, frame = self.cap.read()
                with self.lock:
                    self.ret = ret
                    self.frame = frame
            time.sleep(0.001)  # Small delay to prevent CPU overload

    def read(self):
        """
        Read latest frame

        Returns:
            tuple: (success, frame)
        """
        with self.lock:
            return self.ret, self.frame.copy() if self.frame is not None else None

    def stop(self):
        """Stop capture and release resources"""
        self.stopped = True

        if self.thread is not None:
            self.thread.join(timeout=1.0)

        if self.cap is not None:
            self.cap.release()

        print("🛑 Camera stopped")

    def __del__(self):
        """Cleanup on deletion"""
        self.stop()


class OakDCapture:
    """
    DepthAI-based capture for OAK-D Lite camera.
    Drop-in replacement for CameraCapture when using OAK-D.
    Same API: start() / read() / stop()
    Requires: pip install depthai
    """
    
    def __init__(self, width: int = 640, height: int = 480, fps: int = 15):
        self.width     = width
        self.height    = height
        self.fps       = fps
        self._device   = None
        self._queue    = None
        self._pipeline = None

    def start(self) -> bool:
        try:
            import depthai as dai
        except ImportError:
            print("❌ depthai not installed. Run: pip install depthai")
            return False

        try:
            self._pipeline = dai.Pipeline()

            cam_rgb = self._pipeline.create(dai.node.ColorCamera)
            cam_rgb.setPreviewSize(self.width, self.height)
            cam_rgb.setInterleaved(False)
            cam_rgb.setFps(self.fps)

            xout = self._pipeline.create(dai.node.XLinkOut)
            xout.setStreamName("rgb")
            cam_rgb.preview.link(xout.input)

            self._device = dai.Device(self._pipeline)
            self._queue  = self._device.getOutputQueue(
                name="rgb", maxSize=4, blocking=False
            )
            print(f"✅ OAK-D Lite connectée ! ({{self.width}}x{{self.height}} @ {{self.fps}}fps)")
            return True

        except Exception as e:
            print(f"❌ OAK-D Lite error: {{e}}")
            return False

    def read(self) -> tuple:
        """Returns (True, frame) or (False, None)"""
        if self._queue is None:
            return False, None
        try:
            in_rgb = self._queue.tryGet()
            if in_rgb is None:
                return False, None
            return True, in_rgb.getCvFrame()
        except Exception as e:
            print(f"⚠️  OAK-D read error: {{e}}")
            return False, None

    def stop(self):
        """Stop capture and release OAK-D device"""
        if self._device:
            try:
                self._device.close()
            except Exception:
                pass
            self._device = None
        print("🛑 OAK-D Lite déconnectée")

    def __del__(self):
        """Cleanup on deletion"""
        self.stop()


if __name__ == "__main__":
    print("🧪 Testing Camera Capture")
    print("Press 'q' to quit, 'c' to switch camera type")

    import sys

    # Try USB first
    use_csi = False
    camera = CameraCapture(width=640, height=480, device=0, use_csi=use_csi)

    if not camera.start():
        print("\n⚠️  USB camera failed, trying CSI...")
        use_csi = True
        camera = CameraCapture(width=640, height=480, use_csi=use_csi)
        if not camera.start():
            print("❌ No camera found!")
            sys.exit(1)

    frame_count = 0
    start_time = time.time()

    try:
        while True:
            ret, frame = camera.read()

            if ret and frame is not None:
                frame_count += 1

                # Calculate FPS
                elapsed = time.time() - start_time
                if elapsed > 0:
                    fps = frame_count / elapsed

                # Draw info
                cv2.putText(frame, f"FPS: {{fps:.1f}}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                cv2.putText(frame, f"Camera: {{'CSI' if use_csi else 'USB'}}", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                # Show frame
                cv2.imshow("Camera Test", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('c'):
                # Switch camera type
                camera.stop()
                use_csi = not use_csi
                camera = CameraCapture(use_csi=use_csi)
                if not camera.start():
                    print("❌ Camera switch failed!")
                    break
                frame_count = 0
                start_time = time.time()

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user")

    finally:
        camera.stop()
        cv2.destroyAllWindows()
        print(f"✅ Test complete - Processed {{frame_count}} frames")
