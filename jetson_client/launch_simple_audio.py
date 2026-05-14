#!/usr/bin/env python3
"""
SIMPLE LAUNCHER - Robot-gym with basic audio

This launches the robot-gym system with simple, reliable audio methods
that bypass pygame and complex PulseAudio setup to avoid memory issues.
"""

import os
import sys

def setup_clean_environment():
    """Setup completely clean environment optimized for Jetson Nano 4GB"""
    print("🔧 Setting up clean environment (simple audio mode)...")
    
    # Remove ALL problematic environment variables
    problematic_vars = [
        'LD_PRELOAD', 'CONDA_DEFAULT_ENV', 'CONDA_PREFIX', 
        'CONDA_PREFIX_1', 'CONDA_SHLVL', '_CE_CONDA'
    ]
    
    for var in problematic_vars:
        if var in os.environ:
            print(f"  ➜ Removing {var}: {os.environ[var]}")
            del os.environ[var]
    
    # Set clean environment
    os.environ['LD_PRELOAD'] = ''
    
    # Optimize library loading
    os.environ['LD_LIBRARY_PATH'] = '/usr/lib/aarch64-linux-gnu'
    
    # Memory and threading optimizations
    optimizations = {
        'OPENBLAS_NUM_THREADS': '1',
        'OMP_NUM_THREADS': '1', 
        'MKL_NUM_THREADS': '1',
        'PYTORCH_CUDA_ALLOC_CONF': 'max_split_size_mb:128',
        'CUDA_LAUNCH_BLOCKING': '1',
        'PYTHONDONTWRITEBYTECODE': '1',
        'MALLOC_ARENA_MAX': '1'
    }
    
    for key, value in optimizations.items():
        os.environ[key] = value
        print(f"  ➜ Set {key}={value}")
    
    # Display environment
    if 'DISPLAY' not in os.environ:
        os.environ['DISPLAY'] = ':1'
    
    print("✅ Environment optimized for Jetson Nano 4GB (simple audio mode)")

def test_core_imports():
    """Test only core imports (audio will use simple methods)"""
    print("\n🔍 Testing core system imports...")
    
    try:
        import torch
        print(f"✅ PyTorch: {torch.__version__}")
        
        from ultralytics import YOLO
        print("✅ Ultralytics YOLO")
        
        print("🔊 Audio will use simple espeak/aplay methods")
        return True
    except Exception as e:
        print(f"❌ Core import test failed: {e}")
        return False

def main():
    print("🔊 ROBOT-GYM SIMPLE AUDIO LAUNCHER")
    print("=" * 40)
    print("Using simple audio methods (espeak/aplay)")
    print("")
    
    # Setup environment first
    setup_clean_environment()
    
    # Test core imports
    if not test_core_imports():
        print("\n❌ LAUNCH FAILED")
        print("Core system imports failed.")
        return 1
    
    print("\n🎯 Core tests passed - launching robot-gym (simple audio)...")
    print("=" * 40)
    
    try:
        # Import and run main directly (no subprocess!)
        from main import main as robot_gym_main
        robot_gym_main()
        
    except KeyboardInterrupt:
        print("\n✅ System stopped by user")
    except Exception as e:
        print(f"❌ Launch error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
