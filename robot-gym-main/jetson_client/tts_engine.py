import os
import subprocess


import queue

import glob

TTS_WAV_DIR = os.path.join(os.path.dirname(__file__), 'tts_wavs')

class TTSEngine:
    # List of all allowed phrases (pre-generated)
    ALLOWED_PHRASES = [
        # Squat corrections - longer detailed phrases
        "Push your knees outward",
        "Push your knees wider apart",
        "Keep your knees tracking outward",
        "Go deeper into the squat position",
        "Aim for more depth in your squat",
        "Lower yourself down further",
        "Keep your balance centered",
        "Make sure your weight stays centered",
        "Distribute your weight evenly on both feet",
        "Lift your chest up higher",
        "Keep your back straight and tall",
        "Maintain a neutral spine position",
        "Lower your hips down more",
        "Drop your hips lower",
        "Bring your hips up higher",
        "Lift your hips up as you stand",
        # Encouragement - longer motivational phrases
        "Good start, keep up that form",
        "Nice form, you are doing great",
        "Keep going, you are doing well",
        "Great work, maintain that intensity",
        "Stay strong, you can do this",
        "Keep pushing, you are almost there",
        "Great job, excellent execution",
        "Maintain this pace throughout",
        "Almost done, final reps coming up",
        "Final push, give it everything you have",
        "Finish strong, keep that form perfect",
        "Last stretch, you are doing amazing",
        # System messages
        "Person locked", "Lets begin", "Exercise changed to squat", "Session complete",
        "Hello scan me to start your session",
        "System ready scan the QR code and click lock to begin",
        "Person locked! Lets begin!",
        "Person unlocked!",
        "Session reset!",
        "Cannot lock: full body not visible.",
        "Switching to squat.",
        "Switching to pushup.",
        "Goodbye, see you next time!",
        "Stand in front of the camera so I can see your full body",
        "Perfect position, I can see you clearly now",
        # Advanced squat coaching
        "Excellent form, keep your knees tracking over your toes",
        "Push your knees outward to engage your glutes",
        "Keep your chest up and back straight throughout the movement",
        "Drive through your heels as you stand up",
        "Lower down slowly and control the descent",
        "Make sure your weight is balanced evenly on both feet",
        "Great depth, aim for parallel or below",
        "Maintain a neutral spine position",
        "Engage your core to protect your lower back",
        "Breathe in on the way down, exhale on the way up",
        "Perfect tempo, keep that rhythm going",
        "Fantastic job, your form is improving",
        "Stay focused on your breathing pattern",
        "Keep your head in a neutral position",
        "Amazing work, you are getting stronger every rep",
        # Pushup - longer detailed phrases
        "Lower your chest down to the ground",
        "Push yourself back up to the starting position",
        "Keep your elbows tucked in close to your body",
        "Spread your elbows outward for a wider stance",
        "Fully extend your arms at the top position",
        "Touch your chest to the floor gently",
        "Lock your elbows at the top of the movement",
        "Keep your back straight throughout the pushup",
        "Keep your core tight and engaged",
        "Breathe steadily throughout the movement",
        "Keep your body in a straight line from head to heels",
        "Lower your chest all the way to the ground",
        "Fully extend your arms at the top",
        # Lunge - longer detailed phrases
        "Step forward into the lunge position",
        "Step back to the starting position",
        "Keep your knee directly over your ankle",
        "Keep your torso upright and tall",
        "Switch to your other leg now",
        "Take a bigger step forward",
        "Take a smaller step this time",
        "Keep your balance steady and controlled",
        "Push through your heel to stand up",
        # Plank - longer detailed phrases
        "Hold this position steady",
        "Keep your hips level with your shoulders",
        "Do not let your hips drop down",
        "Engage your core muscles tightly",
        "Keep your neck in a neutral position",
        "Breathe slowly and steadily",
        "Stay strong in this plank position",
        "Plank time, hold it steady"
    ] + [f"{n} reps" for n in range(5, 35, 5)] + [f"Great job, you completed {n} repetitions" for n in [5, 10, 15, 20, 25, 30]]

    def _clean_env(self):
        # Minimal environment for subprocesses (no conda/miniforge pollution)
        # Keep some essential vars for espeak to work properly
        clean = {'PATH': '/usr/bin:/bin:/usr/local/bin'}
        # Preserve HOME and LANG if available
        for key in ['HOME', 'LANG', 'LC_ALL']:
            if key in os.environ:
                clean[key] = os.environ[key]
        return clean
    
    def __init__(self, method='aplay', voice='en', volume=100, rate=130):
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
        # Sanitize text for filename and map old short phrases to new longer ones
        text_map = {
            # System messages
            "Hello! Scan me to start your session.": "Hello scan me to start your session",
            "System ready. Scan the QR code and click lock to begin.": "System ready scan the QR code and click lock to begin",
            "Goodbye!": "Goodbye, see you next time!",
            "Goodbye.": "Goodbye, see you next time!",
            "Goodbye": "Goodbye, see you next time!",
            # Map old short phrases to new longer phrases
            "Knees out": "Push your knees outward",
            "Push knees wide": "Push your knees wider apart",
            "Knees outward": "Keep your knees tracking outward",
            "Go deeper": "Go deeper into the squat position",
            "More depth": "Aim for more depth in your squat",
            "Lower down": "Lower yourself down further",
            "Stay balanced": "Keep your balance centered",
            "Center weight": "Make sure your weight stays centered",
            "Even weight": "Distribute your weight evenly on both feet",
            "Chest up": "Lift your chest up higher",
            "Straight back": "Keep your back straight and tall",
            "Spine neutral": "Maintain a neutral spine position",
            "Hips down": "Lower your hips down more",
            "Lower hips": "Drop your hips lower",
            "Hips up": "Bring your hips up higher",
            "Lift hips": "Lift your hips up as you stand",
            "Good start": "Good start, keep up that form",
            "Nice form": "Nice form, you are doing great",
            "Keep going": "Keep going, you are doing well",
            "Great work": "Great work, maintain that intensity",
            "Stay strong": "Stay strong, you can do this",
            "Keep pushing": "Keep pushing, you are almost there",
            "Great job": "Great job, excellent execution",
            "Maintain pace": "Maintain this pace throughout",
            "Almost done": "Almost done, final reps coming up",
            "Final push": "Final push, give it everything you have",
            "Finish strong": "Finish strong, keep that form perfect",
            "Last stretch": "Last stretch, you are doing amazing",
        }
        if text in text_map:
            text = text_map[text]
        safe = text.lower().replace(' ', '_').replace('!', '').replace(',', '').replace(':', '').replace("'", "")
        return os.path.join(TTS_WAV_DIR, f"{safe}_stereo.wav")


    def generate_wavs(self, phrases=None):
        """Generate WAV files for all phrases needed, always as stereo 48kHz."""
        import time
        os.makedirs(TTS_WAV_DIR, exist_ok=True)
        if phrases is None:
            phrases = [
                # Squat corrections - longer detailed phrases
                "Push your knees outward",
                "Push your knees wider apart",
                "Keep your knees tracking outward",
                "Go deeper into the squat position",
                "Aim for more depth in your squat",
                "Lower yourself down further",
                "Keep your balance centered",
                "Make sure your weight stays centered",
                "Distribute your weight evenly on both feet",
                "Lift your chest up higher",
                "Keep your back straight and tall",
                "Maintain a neutral spine position",
                "Lower your hips down more",
                "Drop your hips lower",
                "Bring your hips up higher",
                "Lift your hips up as you stand",
                # Encouragement - longer motivational phrases
                "Good start, keep up that form",
                "Nice form, you are doing great",
                "Keep going, you are doing well",
                "Great work, maintain that intensity",
                "Stay strong, you can do this",
                "Keep pushing, you are almost there",
                "Great job, excellent execution",
                "Maintain this pace throughout",
                "Almost done, final reps coming up",
                "Final push, give it everything you have",
                "Finish strong, keep that form perfect",
                "Last stretch, you are doing amazing",
                # System messages
                "Person locked", "Lets begin", "Exercise changed to squat", "Session complete",
                "Hello scan me to start your session",
                "System ready scan the QR code and click lock to begin",
                "Person locked! Lets begin!",
                "Person unlocked!",
                "Session reset!",
                "Cannot lock: full body not visible.",
                "Switching to squat.",
                "Switching to pushup.",
                "Great work",
                "Goodbye, see you next time!",
                "Stand in front of the camera so I can see your full body",
                "Perfect position, I can see you clearly now",
                # Advanced squat coaching
                "Excellent form, keep your knees tracking over your toes",
                "Push your knees outward to engage your glutes",
                "Keep your chest up and back straight throughout the movement",
                "Drive through your heels as you stand up",
                "Lower down slowly and control the descent",
                "Make sure your weight is balanced evenly on both feet",
                "Great depth, aim for parallel or below",
                "Maintain a neutral spine position",
                "Engage your core to protect your lower back",
                "Breathe in on the way down, exhale on the way up",
                "Perfect tempo, keep that rhythm going",
                "Fantastic job, your form is improving",
                "Stay focused on your breathing pattern",
                "Keep your head in a neutral position",
                "Amazing work, you are getting stronger every rep",
                # Pushup - longer detailed phrases
                "Lower your chest down to the ground",
                "Push yourself back up to the starting position",
                "Keep your elbows tucked in close to your body",
                "Spread your elbows outward for a wider stance",
                "Fully extend your arms at the top position",
                "Touch your chest to the floor gently",
                "Lock your elbows at the top of the movement",
                "Keep your back straight throughout the pushup",
                "Keep your core tight and engaged",
                "Breathe steadily throughout the movement",
                "Keep your body in a straight line from head to heels",
                "Lower your chest all the way to the ground",
                "Fully extend your arms at the top",
                # Lunge - longer detailed phrases
                "Step forward into the lunge position",
                "Step back to the starting position",
                "Keep your knee directly over your ankle",
                "Keep your torso upright and tall",
                "Switch to your other leg now",
                "Take a bigger step forward",
                "Take a smaller step this time",
                "Keep your balance steady and controlled",
                "Push through your heel to stand up",
                # Plank - longer detailed phrases
                "Hold this position steady",
                "Keep your hips level with your shoulders",
                "Do not let your hips drop down",
                "Engage your core muscles tightly",
                "Keep your neck in a neutral position",
                "Breathe slowly and steadily",
                "Stay strong in this plank position",
                "Plank time, hold it steady"
            ]
            for n in range(5, 35, 5):
                phrases.append(f"{n} reps")
            for n in [5, 10, 15, 20, 25, 30]:
                phrases.append(f"Great job, you completed {n} repetitions")
        for phrase in phrases:
            wav_path = self._text_to_wav_path(phrase)
            if not os.path.exists(wav_path):
                tmp_wav = wav_path.replace('_stereo.wav', '_mono.wav')
                
                # Step 1: Generate mono WAV with espeak
                cmd = [
                    'espeak', f'-v{self.voice}', f'-a{self.volume}', f'-s{self.rate}',
                    '-w', tmp_wav, phrase
                ]
                print(f"[TTS][DEBUG] Generating: {phrase}")
                try:
                    subprocess.run(cmd, check=True, env=self._clean_env(), timeout=10)
                    
                    # Wait for mono file
                    for _ in range(10):
                        if os.path.exists(tmp_wav) and os.path.getsize(tmp_wav) > 100:
                            break
                        time.sleep(0.1)
                    
                    # Step 2: Convert to stereo, resample to 48kHz (HDMI standard), add padding
                    # -r 48000 = resample to 48kHz for HDMI audio
                    # -c 2 = convert to stereo
                    # pad 0.15 0.05 = silence at start/end to prevent cutoff
                    sox_cmd = ['sox', tmp_wav, '-r', '48000', '-c', '2', wav_path, 'pad', '0.15', '0.05']
                    subprocess.run(sox_cmd, check=True, env=self._clean_env(), timeout=5)
                    
                    # Cleanup temp mono file
                    if os.path.exists(tmp_wav):
                        os.remove(tmp_wav)
                    
                    file_size = os.path.getsize(wav_path) if os.path.exists(wav_path) else 0
                    print(f"[TTS] Generated: {wav_path} ({file_size} bytes)")
                except Exception as e:
                    print(f"[TTS] Failed to generate {phrase}: {e}")
                    if os.path.exists(tmp_wav):
                        os.remove(tmp_wav)



    def speak(self, text, priority=False):
        # Map old short phrases to new longer phrases for validation
        text_map = {
            "Hello! Scan me to start your session.": "Hello scan me to start your session",
            "System ready. Scan the QR code and click lock to begin.": "System ready scan the QR code and click lock to begin",
            # Map old short phrases to new longer phrases
            "Knees out": "Push your knees outward",
            "Push knees wide": "Push your knees wider apart",
            "Knees outward": "Keep your knees tracking outward",
            "Go deeper": "Go deeper into the squat position",
            "More depth": "Aim for more depth in your squat",
            "Lower down": "Lower yourself down further",
            "Stay balanced": "Keep your balance centered",
            "Center weight": "Make sure your weight stays centered",
            "Even weight": "Distribute your weight evenly on both feet",
            "Chest up": "Lift your chest up higher",
            "Straight back": "Keep your back straight and tall",
            "Spine neutral": "Maintain a neutral spine position",
            "Hips down": "Lower your hips down more",
            "Lower hips": "Drop your hips lower",
            "Hips up": "Bring your hips up higher",
            "Lift hips": "Lift your hips up as you stand",
            "Good start": "Good start, keep up that form",
            "Nice form": "Nice form, you are doing great",
            "Keep going": "Keep going, you are doing well",
            "Great work": "Great work, maintain that intensity",
            "Stay strong": "Stay strong, you can do this",
            "Keep pushing": "Keep pushing, you are almost there",
            "Great job": "Great job, excellent execution",
            "Maintain pace": "Maintain this pace throughout",
            "Almost done": "Almost done, final reps coming up",
            "Final push": "Final push, give it everything you have",
            "Finish strong": "Finish strong, keep that form perfect",
            "Last stretch": "Last stretch, you are doing amazing",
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

    def _speak_aplay(self, text):
        import socket
        SOCKET_PATH = '/tmp/tts_audio_server.sock'
        wav_path = self._text_to_wav_path(text)
        
        if not os.path.exists(wav_path):
            print(f"[TTS][ERROR] WAV file not found: {wav_path}")
            print(f"[TTS][ERROR] Phrase: '{text}' not pre-generated!")
            return
            
        if not os.path.exists(SOCKET_PATH):
            print(f"[TTS][ERROR] audio_server.py socket not found. Please start audio_server.py before running TTS.")
            return
            
        try:
            print(f"[TTS] Playing: {wav_path} ({os.path.getsize(wav_path)} bytes)")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.connect(SOCKET_PATH)
                # Send the WAV path followed by a newline so the server knows when the message ends
                client.sendall((wav_path + '\n').encode('utf-8'))
                # Wait for 'done' message from audio_server.py
                client.settimeout(10)
                resp = client.recv(16)
                if resp.strip() == b'done':
                    print(f"[TTS] ✓ Playback complete")
                else:
                    print(f"[TTS][WARN] Unexpected response: {resp}")
        except Exception as e:
            print(f"[TTS][ERROR] Playback failed: {e}")

