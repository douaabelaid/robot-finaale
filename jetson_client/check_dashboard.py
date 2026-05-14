#!/usr/bin/env python3
"""
Check dashboard update mechanism
"""

import sys
sys.path.insert(0, '..')
import time

# Test app state updates
try:
    from web_interface import AppState
    
    app_state = AppState()
    print("📊 Testing AppState updates...")
    
    # Test setting values
    app_state.rep_count = 5
    app_state.fps = 15.2
    app_state.phase = "going_down"
    app_state.locked = True
    
    print(f"✅ Set rep_count: {app_state.rep_count}")
    print(f"✅ Set fps: {app_state.fps}")
    print(f"✅ Set phase: {app_state.phase}")
    print(f"✅ Set locked: {app_state.locked}")
    
    # Check if values persist
    time.sleep(1)
    print(f"📋 After 1 second:")
    print(f"   rep_count: {app_state.rep_count}")
    print(f"   fps: {app_state.fps}")
    print(f"   phase: {app_state.phase}")
    print(f"   locked: {app_state.locked}")
    
except Exception as e:
    print(f"❌ AppState test failed: {e}")
    import traceback
    traceback.print_exc()
