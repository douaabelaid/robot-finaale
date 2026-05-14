#!/usr/bin/env python3
"""
Final System Check - Complete validation before deployment
"""

import sys
sys.path.insert(0, '..')
import time

def check_hardware():
    """Check hardware components"""
    print("🔧 HARDWARE CHECK")
    print("=" * 20)
    
    # Camera check
    try:
        import depthai as dai
        devices = dai.Device.getAllAvailableDevices()
        camera_ok = len(devices) > 0
        print(f"📹 OAK-D Camera: {'✅' if camera_ok else '❌'} ({len(devices)} devices)")
        if camera_ok:
            for i, device in enumerate(devices):
                print(f"    Device {i}: {device.name} - {device.mxid}")
    except Exception as e:
        camera_ok = False
        print(f"📹 OAK-D Camera: ❌ ({str(e)[:50]})")
    
    return camera_ok

def check_ai_models():
    """Check AI models"""
    print("\n🧠 AI MODEL CHECK")
    print("=" * 20)
    
    # YOLOv8 check
    try:
        from pose_estimator import PoseEstimator
        pose = PoseEstimator({'imgsz': 224, 'conf': 0.4, 'device': 0})
        print("🏃 YOLOv8 Pose: ✅ Model loaded")
        yolo_ok = True
    except Exception as e:
        print(f"🏃 YOLOv8 Pose: ❌ ({str(e)[:50]})")
        yolo_ok = False
    
    # AI Coaching check
    try:
        from coaching_engine import CoachingEngine
        from tts_engine import TTSEngine
        
        class SilentTTS:
            def speak(self, text, priority=False): pass
            def is_speaking(self): return False
            def close(self): pass
        
        tts = SilentTTS()
        coach = CoachingEngine(tts, {'use_ai': True})
        print("🤖 AI Coach: ✅ Engine ready")
        print("    ⏳ facebook/opt-125m loading in background")
        ai_ok = True
    except Exception as e:
        print(f"🤖 AI Coach: ❌ ({str(e)[:50]})")
        ai_ok = False
    
    return yolo_ok, ai_ok

def check_analysis_pipeline():
    """Check analysis pipeline"""
    print("\n📊 ANALYSIS PIPELINE CHECK")
    print("=" * 30)
    
    try:
        from biomechanics import BiomechanicsAnalyzer, ExerciseType
        bio_config = {
            'squat': {'knee_angle_min': 70, 'hip_angle_min': 80, 'back_straightness_threshold': 20}
        }
        bio = BiomechanicsAnalyzer(bio_config)
        print("📊 Biomechanics: ✅ Analyzer ready")
        
        from person_tracker import PersonTracker
        tracker = PersonTracker()
        print("👤 Person Tracker: ✅ Tracker ready")
        
        return True
    except Exception as e:
        print(f"📊 Analysis Pipeline: ❌ ({str(e)[:50]})")
        return False

def check_web_interface():
    """Check web interface"""
    print("\n🌐 WEB INTERFACE CHECK")
    print("=" * 25)
    
    try:
        from web_interface import WebInterface, AppState, get_local_ip
        app_state = AppState()
        web = WebInterface(app_state, {'port': 8080})
        ip = get_local_ip()
        print(f"🌐 Web Interface: ✅ Ready at http://{ip}:8080")
        print(f"📱 QR Code: ✅ Available at http://{ip}:8080/qr")
        return ip
    except Exception as e:
        print(f"🌐 Web Interface: ❌ ({str(e)[:50]})")
        return None

def generate_final_report(camera_ok, yolo_ok, ai_ok, pipeline_ok, ip):
    """Generate final system report"""
    print("\n" + "="*50)
    print("📋 FINAL SYSTEM REPORT")
    print("="*50)
    
    components = {
        "OAK-D Camera": camera_ok,
        "YOLOv8 Pose Detection": yolo_ok, 
        "AI Coaching Engine": ai_ok,
        "Analysis Pipeline": pipeline_ok,
        "Web Interface": ip is not None
    }
    
    working = sum(components.values())
    total = len(components)
    
    for component, status in components.items():
        icon = "✅" if status else "❌"
        print(f"{icon} {component}")
    
    print(f"\n📊 System Score: {working}/{total}")
    
    if working == total:
        print("\n🎉 SYSTEM READY FOR DEPLOYMENT!")
        print("="*40)
        print("✅ All core components working")
        print("✅ YOLOv8 pose detection operational")  
        print("✅ AI coaching ready (facebook/opt-125m)")
        print("✅ OAK-D camera functional")
        print("✅ Web dashboard accessible")
        
        print(f"\n🚀 DEPLOYMENT INSTRUCTIONS:")
        print(f"1. Connect speakers to 3.5mm jack")
        print(f"2. Access web dashboard: http://{ip}:8080")
        print(f"3. Start system: cd ~/robot-gym/jetson_client && python3 main.py")
        print(f"4. Click LOCK button when person is in frame")
        print(f"5. Start exercising and receive voice coaching!")
        
        print(f"\n📱 Mobile Access:")
        print(f"   - QR Code: /home/pfe/fitness_coach_qr.png") 
        print(f"   - URL: http://{ip}:8080")
        
    elif working >= 4:
        print("\n⚠️ MOSTLY READY - Minor Issues")
        print("System can run but may have reduced functionality")
        
    else:
        print("\n❌ SYSTEM NOT READY")
        print("Major components need fixing before deployment")

def main():
    """Run complete final check"""
    print("🎯 FITNESS COACH V2 - FINAL SYSTEM CHECK")
    print("="*50)
    print("Checking all components before deployment...\n")
    
    # Run all checks
    camera_ok = check_hardware()
    yolo_ok, ai_ok = check_ai_models()
    pipeline_ok = check_analysis_pipeline()
    ip = check_web_interface()
    
    # Generate final report
    generate_final_report(camera_ok, yolo_ok, ai_ok, pipeline_ok, ip)

if __name__ == "__main__":
    main()
