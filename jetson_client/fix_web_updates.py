#!/usr/bin/env python3
"""
Fix web dashboard real-time updates
"""

# This script will patch the web interface to fix update issues

import sys
import os

def fix_web_interface():
    """Fix web interface update issues"""
    
    # Read web_interface.py
    web_file = os.path.join('..', 'web_interface.py')
    
    with open(web_file, 'r') as f:
        content = f.read()
    
    print("🔧 Fixing web interface...")
    
    # Fix port 5000 references
    if "port=5000" in content:
        content = content.replace("port=5000", "port=8080")
        print("✅ Fixed port 5000 → 8080")
    
    if "127.0.0.1:5000" in content:
        content = content.replace("127.0.0.1:5000", "127.0.0.1:8080")
        print("✅ Fixed localhost port")
    
    # Write back the fixed content
    with open(web_file, 'w') as f:
        f.write(content)
    
    print("✅ Web interface updated")

if __name__ == "__main__":
    fix_web_interface()
