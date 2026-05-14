#!/bin/bash
# Batch-generate all TTS WAVs with espeak and convert to 48kHz stereo
set -e
echo "Converting all WAVs to 48kHz stereo..."
echo "Done! Run: python3 check_tts_wavs.py to verify."

cd "$(dirname "$0")"
mkdir -p tts_wavs

# Generate mono WAVs with espeak
python3 - <<'END'
import os
PHRASES = [
        'Knees out', 'Push knees wide', 'Knees outward', 'Go deeper', 'More depth', 'Lower down',
        'Stay balanced', 'Center weight', 'Even weight', 'Chest up', 'Straight back', 'Spine neutral',
        'Hips down', 'Lower hips', 'Hips up', 'Lift hips', 'Good start', 'Nice form', 'Keep going', 'Great work',
        'Stay strong', 'Keep pushing', 'Great job', 'Maintain pace', 'Almost done', 'Final push', 'Finish strong', 'Last stretch',
        'Person locked', 'Lets begin', 'Exercise changed to squat', 'Session complete',
        'Hello scan me to start your session', 'System ready scan the QR code and click lock to begin',
        'Person locked! Lets begin!', 'Goodbye!', 'Lower chest', 'Push up', 'Elbows in', 'Elbows out', 'Full extension',
        'Touch the floor', 'Lock elbows', 'Back straight', 'Core tight', 'Breathe steady', 'Step forward', 'Step back',
        'Knee over ankle', 'Keep torso upright', 'Switch legs', 'Big step', 'Small step', 'Balance steady', 'Push through heel',
        'Hold position', 'Keep hips level', "Don't drop hips", 'Engage core', 'Neck neutral', 'Breathe slow',
        'Stay strong in plank', 'Plank time'
] + [f'{n} reps' for n in range(5, 35, 5)]
def norm(p): return p.lower().replace(' ', '_').replace('!', '').replace(',', '').replace(':', '').replace("'", "") + '.wav'
for phrase in PHRASES:
        fname = norm(phrase)
        outpath = f'tts_wavs/{fname}'
        os.system(f'espeak -v en -s 150 -w "{outpath}" "{phrase}"')
        # Check file size
        if os.path.exists(outpath) and os.path.getsize(outpath) <= 44:
                print(f'WARNING: {outpath} is empty or invalid!')
END

echo "Converting all non-empty WAVs to 48kHz stereo..."
for f in tts_wavs/*.wav; do
    # Only convert if file is not empty (greater than 44 bytes)
    if [ $(stat -c%s "$f") -gt 44 ]; then
        sox "$f" -r 48000 -c 2 "${f%.wav}_stereo.wav"
    else
        echo "WARNING: $f is empty or invalid, skipping conversion."
    fi
done
echo "Done! Run: python3 check_tts_wavs.py to verify."

