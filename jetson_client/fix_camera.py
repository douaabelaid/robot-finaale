# Fix for camera_capture.py
import sys
import os

# Read the current file
camera_file = os.path.join('..', 'camera_capture.py')
with open(camera_file, 'r') as f:
    content = f.read()

print("🔧 Fixing camera configuration...")

# Fix the setPreviewSize call
if 'cam.setPreviewSize(self.width, self.height)' in content:
    print("✅ Found correct setPreviewSize call")
else:
    # If it's wrong, fix it
    content = content.replace(
        'cam.setPreviewSize(config, self.height)',
        'cam.setPreviewSize(self.width, self.height)'
    )
    content = content.replace(
        'cam.setPreviewSize(self.config, self.height)',
        'cam.setPreviewSize(self.width, self.height)'
    )
    
    # Write fixed version
    with open(camera_file, 'w') as f:
        f.write(content)
    print("✅ Fixed camera configuration")

# Also check config parsing
lines = content.split('\n')
for i, line in enumerate(lines[:20]):
    if 'self.width' in line and 'config' in line:
        print(f"Line {i+1}: {line.strip()}")
