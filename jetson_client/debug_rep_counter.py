#!/usr/bin/env python3
"""
Debug rep counter to see why it's counting when Person=False
"""

import sys
sys.path.insert(0, '..')
from fixed_rep_counter import SquatCounter

# Test the counter logic
counter = SquatCounter()

print("🧪 Testing SquatCounter logic...")

# Test with no keypoints (should not count)
print("\n1. Testing with no person (empty keypoints):")
result1 = counter.update([])
print(f"   Result: {result1}")

# Test with invalid keypoints
print("\n2. Testing with invalid keypoints:")
invalid_keypoints = [[0, 0]] * 20  # All zeros
result2 = counter.update(invalid_keypoints)
print(f"   Result: {result2}")

# Test with valid keypoints but no movement
print("\n3. Testing with static valid keypoints:")
static_keypoints = [[100, 100], [120, 120], [140, 140]] * 6  # Static position
result3 = counter.update(static_keypoints)
print(f"   Result: {result3}")

print(f"\nFinal counter state: reps={counter.rep_count}, state={counter.state}")
