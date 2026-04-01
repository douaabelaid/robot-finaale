"""
PC_VIEWER.PY - Receives and displays video stream from Jetson
Run this on your PC AFTER starting main.py on Jetson
Date: 2025
"""

import cv2
import socket
import struct
import numpy as np

JETSON_IP   = "192.168.1.16"
STREAM_PORT = 5001


def main():
    print("=" * 50)
    print("ðŸ–¥ï¸  FITNESS COACH â€” PC Viewer")
    print(f"   Connecting to Jetson: {JETSON_IP}:{STREAM_PORT}")
    print("=" * 50)
    print("Press Q in the video window to quit\n")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)

    try:
        print(f"ðŸ”Œ Connecting to Jetson...")
        sock.connect((JETSON_IP, STREAM_PORT))
        sock.settimeout(5)
        print("âœ… Connected! Receiving video stream...\n")

        data   = b""
        header = 4  # 4 bytes for frame size

        while True:
            # Read frame size (4 bytes)
            while len(data) < header:
                packet = sock.recv(4096)
                if not packet:
                    print("âš ï¸  Connection closed by Jetson")
                    return
                data += packet

            # Parse frame size
            frame_size = struct.unpack('>I', data[:header])[0]
            data = data[header:]

            # Read full frame
            while len(data) < frame_size:
                packet = sock.recv(65536)
                if not packet:
                    print("âš ï¸  Connection lost")
                    return
                data += packet

            # Decode JPEG frame
            frame_data = data[:frame_size]
            data       = data[frame_size:]

            frame = cv2.imdecode(
                np.frombuffer(frame_data, dtype=np.uint8),
                cv2.IMREAD_COLOR
            )

            if frame is not None:
                cv2.imshow("FITNESS COACH V2 â€” Live from Jetson", frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except ConnectionRefusedError:
        print("âŒ Could not connect to Jetson!")
        print(f"   Make sure main.py is running on Jetson ({JETSON_IP})")
    except socket.timeout:
        print("âŒ Connection timed out!")
        print(f"   Is Jetson reachable? Try: ping {JETSON_IP}")
    except Exception as e:
        print(f"âŒ Error: {e}")
    finally:
        sock.close()
        cv2.destroyAllWindows()
        print("âœ… Viewer closed")


if __name__ == "__main__":
    main()