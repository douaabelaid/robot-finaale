"""
QR Code Generator - Save QR code as image file
Run this separately to generate QR code image
"""

import qrcode
import socket

def get_local_ip():
    """Get local IP address"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"

def generate_qr_code():
    """Generate and save QR code"""
    local_ip = get_local_ip()
    url = f"http://{local_ip}:8080"
    
    # Create QR code
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(url)
    qr.make(fit=True)
    
    # Generate image
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Save to file
    img.save("/home/pfe/fitness_coach_qr.png")
    
    print(f"✅ QR Code saved to: /home/pfe/fitness_coach_qr.png")
    print(f"📱 URL: {url}")
    print(f"💡 Open the image file to see QR code")

if __name__ == "__main__":
    generate_qr_code()
