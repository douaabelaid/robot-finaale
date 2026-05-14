#!/usr/bin/env python3
import os
import sys
import wave
import contextlib

# List of all allowed phrases (must match TTSEngine.ALLOWED_PHRASES normalization)
ALLOWED = [
    "Knees out", "Push knees wide", "Knees outward",
    "Go deeper", "More depth", "Lower down",
    "Stay balanced", "Center weight", "Even weight",
    "Chest up", "Straight back", "Spine neutral",
    "Hips down", "Lower hips", "Hips up", "Lift hips",
    "Good start", "Nice form", "Keep going", "Great work",
    "Stay strong", "Keep pushing", "Great job", "Maintain pace",
    "Almost done", "Final push", "Finish strong", "Last stretch",
    "Person locked", "Lets begin", "Exercise changed to squat", "Session complete",
    "Hello scan me to start your session",
    "System ready scan the QR code and click lock to begin",
    "Person locked! Lets begin!",
    "Goodbye!",
    "Lower chest", "Push up", "Elbows in", "Elbows out", "Full extension", "Touch the floor", "Lock elbows", "Back straight", "Core tight", "Breathe steady",
    "Step forward", "Step back", "Knee over ankle", "Keep torso upright", "Switch legs", "Big step", "Small step", "Balance steady", "Push through heel",
    "Hold position", "Keep hips level", "Don't drop hips", "Engage core", "Neck neutral", "Breathe slow", "Stay strong in plank", "Plank time"
] + [f"{n} reps" for n in range(5, 35, 5)]

def phrase_to_filename(phrase):
    text_map = {
        "Hello! Scan me to start your session.": "Hello scan me to start your session",
        "System ready. Scan the QR code and click lock to begin.": "System ready scan the QR code and click lock to begin"
    }
    phrase = text_map.get(phrase, phrase)
    safe = phrase.lower().replace(' ', '_').replace('!', '').replace(',', '').replace(':', '').replace("'", "")
    return f"{safe}.wav"

def check_wav(path):
    if not os.path.exists(path):
        return False, "missing"
    try:
        with contextlib.closing(wave.open(path, 'rb')) as wf:
            rate = wf.getframerate()
            channels = wf.getnchannels()
            if rate != 48000 or channels != 2:
                return False, f"bad format ({rate}Hz, {channels}ch)"
    except Exception as e:
        return False, f"error: {e}"
    return True, "ok"

def main():
    wav_dir = os.path.join(os.path.dirname(__file__), 'tts_wavs')
    missing = []
    bad = []
    for phrase in ALLOWED:
        fname = phrase_to_filename(phrase)
        path = os.path.join(wav_dir, fname)
        ok, msg = check_wav(path)
        if not ok:
            if msg == "missing":
                missing.append(fname)
            else:
                bad.append((fname, msg))
    if missing:
        print("Missing WAVs:")
        for f in missing:
            print("  ", f)
    if bad:
        print("WAVs with wrong format:")
        for f, why in bad:
            print(f"  {f}: {why}")
    if not missing and not bad:
        print("All required WAVs are present and in correct format (48kHz stereo).")
    else:
        print("\nTo convert all bad files to 48kHz stereo, run:")
        for f, why in bad:
            print(f"  sox tts_wavs/{f} -r 48000 -c 2 tts_wavs/{f}")

if __name__ == "__main__":
    main()
