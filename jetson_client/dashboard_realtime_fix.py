#!/usr/bin/env python3
"""
Dashboard Real-time Fix - Force updates every frame
"""

import sys
import os
import time
import threading

sys.path.insert(0, '..')

# Simple dashboard state manager
class DashboardState:
    """Simple state manager with forced updates"""
    
    def __init__(self):
        self.data = {
            'rep_count': 0,
            'fps': 0.0,
            'phase': 'ready',
            'locked': False,
            'exercise': 'squat',
            'session_secs': 0,
            'errors': [],
            'ai_ready': True,
            'person_detected': False
        }
        self.last_update = time.time()
    
    def update(self, **kwargs):
        """Force update with new data"""
        for key, value in kwargs.items():
            if key in self.data:
                self.data[key] = value
        self.last_update = time.time()
        
        # Debug print every update
        if 'rep_count' in kwargs or 'locked' in kwargs:
            print(f"📊 Dashboard updated: reps={self.data['rep_count']}, person={self.data['person_detected']}, locked={self.data['locked']}")
    
    def get(self, key, default=None):
        """Get data value"""
        return self.data.get(key, default)
    
    def get_all(self):
        """Get all data"""
        return self.data.copy()

# Test dashboard state
if __name__ == "__main__":
    print("🧪 Testing DashboardState...")
    
    state = DashboardState()
    print("Initial state:", state.get_all())
    
    # Test updates
    state.update(rep_count=5, locked=True, person_detected=True)
    print("After update:", state.get_all())
    
    state.update(rep_count=6, locked=False, person_detected=False)
    print("After second update:", state.get_all())
    
    print("✅ DashboardState working")
