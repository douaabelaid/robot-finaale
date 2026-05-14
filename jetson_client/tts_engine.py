import os
import subprocess


import queue

import glob

TTS_WAV_DIR = os.path.join(os.path.dirname(__file__), 'tts_wavs')

class TTSEngine:
    # List of all allowed phrases (pre-generated)
    ALLOWED_PHRASES = [
        # Squat/General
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
        # Pushup
        "Lower chest", "Push up", "Elbows in", "Elbows out", "Full extension", "Touch the floor", "Lock elbows", "Back straight", "Core tight", "Breathe steady",
        # Lunge
        "Step forward", "Step back", "Knee over ankle", "Keep torso upright", "Switch legs", "Big step", "Small step", "Balance steady", "Push through heel",
        # Plank
        "Hold position", "Keep hips level", "Don't drop hips", "Engage core", "Neck neutral", "Breathe slow", "Stay strong in plank", "Plank time"
    ] + [f"{n} reps" for n in range(5, 35, 5)]
    def __init__(self, method='aplay', voice='en', volume=100, rate=90):
        # Force method to 'aplay' always
        self.method = 'aplay'
        self.voice = voice
        self.volume = volume
        self.rate = rate
        self.hdmi_sink = None
        self._is_speaking = False
        self.tts_queue = queue.Queue()
        # Always pre-generate WAVs at startup
        self.generate_wavs()

    def _text_to_wav_path(self, text):
        # Sanitize text for filename and force robust mapping for long phrases
        text_map = {
            "Hello! Scan me to start your session.": "Hello scan me to start your session",
            "System ready. Scan the QR code and click lock to begin.": "System ready scan the QR code and click lock to begin"
        }
        if text in text_map:
            text = text_map[text]
        safe = text.lower().replace(' ', '_').replace('!', '').replace(',', '').replace(':', '').replace("'", "")
        return os.path.join(TTS_WAV_DIR, f"{safe}_stereo.wav")


    def generate_wavs(self, phrases=None):
        """Generate WAV files for all phrases needed, always as stereo 32000Hz and normalized."""
        import time
        os.makedirs(TTS_WAV_DIR, exist_ok=True)
        if phrases is None:
            phrases = [
                # Squat/General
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
                # Pushup
                "Lower chest", "Push up", "Elbows in", "Elbows out", "Full extension", "Touch the floor", "Lock elbows", "Back straight", "Core tight", "Breathe steady",
                # Lunge
                "Step forward", "Step back", "Knee over ankle", "Keep torso upright", "Switch legs", "Big step", "Small step", "Balance steady", "Push through heel",
                # Plank
                "Hold position", "Keep hips level", "Don't drop hips", "Engage core", "Neck neutral", "Breathe slow", "Stay strong in plank", "Plank time"
            ]
            for n in range(5, 35, 5):
                phrases.append(f"{n} reps")
        for phrase in phrases:
            wav_path = self._text_to_wav_path(phrase)
            if not os.path.exists(wav_path):
                tmp_wav = wav_path + ".tmp"
                cmd = [
                    'espeak', f'-v{self.voice}', f'-a{self.volume}', f'-s{self.rate}',
                    '-w', tmp_wav, phrase
                ]
                try:
                    subprocess.run(cmd, check=True)
                    # Wait for file to be written and nonzero
                    for _ in range(10):
                        if os.path.exists(tmp_wav) and os.path.getsize(tmp_wav) > 1000:
                            break
                        time.sleep(0.1)
                    # Convert to stereo, 32kHz, normalized
                    subprocess.run(['sox', tmp_wav, '-r', '32000', '-c', '2', wav_path, 'gain', '-n'], check=True)
                    os.remove(tmp_wav)
                    print(f"[TTS] Generated: {wav_path}")
                except Exception as e:
                    print(f"[TTS] Failed to generate {phrase}: {e}")



    def speak(self, text, priority=False):
        # Strictly enforce use of pre-generated phrases
        text_map = {
            "Hello! Scan me to start your session.": "Hello scan me to start your session",
            "System ready. Scan the QR code and click lock to begin.": "System ready scan the QR code and click lock to begin"
        }
        check_text = text_map.get(text, text)
        if check_text not in self.ALLOWED_PHRASES:
            raise ValueError(f"TTS phrase not allowed or not pre-generated: '{text}'\nAllowed phrases: {self.ALLOWED_PHRASES}")
        self._is_speaking = True
        try:
            self._speak_aplay(text)
        finally:
            self._is_speaking = False

    def is_speaking(self):
        # For compatibility with the rest of the codebase
        return self._is_speaking or not self.tts_queue.empty()

    def _speak_espeak(self, text):
        cmd = [
            'espeak',
            f'-v{self.voice}',
            f'-a{self.volume}',
            f'-s{self.rate}',
            text
        ]
        try:
            subprocess.run(cmd, check=True)
        except Exception as e:
            print(f"[TTS] espeak failed: {e}")

    def _speak_aplay(self, text):
        # Send WAV path to persistent audio server daemon via Unix socket, auto-start if needed
        import time
        import socket
        import subprocess
        wav_path = self._text_to_wav_path(text)
        SOCKET_PATH = '/tmp/tts_audio_server.sock'
        audio_server_path = os.path.join(os.path.dirname(__file__), 'audio_server.py')
        if os.path.exists(wav_path):
            print(f"[TTS] Playing: {wav_path}")
            if not os.path.exists(SOCKET_PATH):
                print(f"[TTS][ERROR] audio_server.py socket not found. Please start audio_server.py before running TTS.")
                return
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(SOCKET_PATH)
                    client.sendall(wav_path.encode('utf-8'))
                    # Wait for 'done' message from audio_server.py
                    client.settimeout(10)
                    resp = client.recv(16)
                    if resp.strip() == b'done':
                        print(f"[TTS][DEBUG] Playback finished (blocking)")
                    else:
                        print(f"[TTS][DEBUG] Unexpected response from audio_server.py: {resp}")
            except Exception as e:
                print(f"[TTS] audio_server.py communication failed: {e}")
        else:
            print(f"[TTS] WAV not found for: {text} (skipping TTS)")
