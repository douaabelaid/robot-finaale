"""
TTS_ENGINE.PY - Text To Speech Engine
Male voice | PC: Windows SAPI (en-US) | Jetson: espeak (en-us)
Date: 2025
"""

import platform
import threading
import queue
import time
import subprocess


class TTSEngine:
    """
    Text-to-Speech engine
    - PC     → Windows SAPI via PowerShell (stable, no freeze)
    - Jetson → espeak (lightweight, ARM-native)
    Speaks in background thread to avoid blocking main loop
    """

    def __init__(self, config: dict = None):
        self.config       = config or {}
        self.is_jetson    = platform.machine() == 'aarch64'
        self._backend     = None
        self.tts_queue    = queue.Queue(maxsize=3)
        self.running      = False
        self._thread      = None
        self._is_speaking = False
        self.initialize()

    # ── Init ──────────────────────────────────────────────────────────────────

    def initialize(self):
        try:
            if self.is_jetson:
                self._init_espeak()
            else:
                self._init_sapi()
        except Exception as e:
            print(f"⚠️  TTS init warning: {e} — TTS disabled")
            self._backend = None

        self.running = True
        self._thread = threading.Thread(
            target=self._speaker_loop,
            daemon=True
        )
        self._thread.start()
        print("✅ TTSEngine démarré (background thread)")

    def _init_sapi(self):
        """Windows SAPI via PowerShell — stable, no freeze, no pip install"""
        result = subprocess.run(
            ['powershell', '-Command',
             'Add-Type -AssemblyName System.Speech; '
             '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
             '$s.Volume = 100'],
            capture_output=True, timeout=5
        )
        if result.returncode != 0:
            raise RuntimeError("Windows SAPI not available")
        self._backend = 'sapi'
        print("🔊 TTS: Windows SAPI — en-US male voice selected")

    def _init_espeak(self):
        result = subprocess.run(
            ['espeak', '--version'],
            capture_output=True
        )
        if result.returncode != 0:
            raise RuntimeError("espeak not found. Run: sudo apt install espeak")
        self._backend = 'espeak'
        print("🔊 TTS: espeak (Jetson ARM) — en-us male voice")

    # ── Speaker thread ────────────────────────────────────────────────────────

    def _speaker_loop(self):
        """Background thread — processes speech queue"""
        while self.running:
            try:
                text = self.tts_queue.get(timeout=0.5)
                self._is_speaking = True
                try:
                    self._speak_now(text)
                except Exception as e:
                    print(f"⚠️  TTS speaker error: {e}")
                finally:
                    self._is_speaking = False  # ✅ ALWAYS reset even if crash
                self.tts_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                print(f"⚠️  TTS loop error: {e}")
                self._is_speaking = False

    def _speak_now(self, text: str):
        """Actually speaks — called from background thread only"""
        try:
            if self._backend == 'sapi':
                # ✅ Force en-US male voice — no french accent
                safe_text = text.replace("'", " ").replace('"', ' ')
                ps_script = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "$s.Rate = 0; "
                    "$s.Volume = 100; "
                    "$s.SelectVoice('Microsoft David Desktop'); "
                    f"$s.Speak('{safe_text}')"
                )
                subprocess.run(
                    ['powershell', '-Command', ps_script],
                    capture_output=True,
                    timeout=20
                )

            elif self._backend == 'espeak':
                # ✅ en-us+m3 — American English male, no french accent
                subprocess.run(
                    ['espeak', '-v', 'en-us+m3', '-s', '160', '-p', '40', text],
                    capture_output=True,
                    timeout=15
                )

        except subprocess.TimeoutExpired:
            print("⚠️  TTS timeout — skipping")
        except Exception as e:
            print(f"⚠️  TTS speak error: {e}")

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(self, text: str, priority: bool = False):
        """Queue a message to be spoken."""
        if not text or self._backend is None:
            return

        if priority:
            while not self.tts_queue.empty():
                try:
                    self.tts_queue.get_nowait()
                except queue.Empty:
                    break
            try:
                self.tts_queue.put_nowait(text)
            except queue.Full:
                pass
            return

        try:
            self.tts_queue.put_nowait(text)
        except queue.Full:
            pass  # Silent skip

    def is_speaking(self) -> bool:
        return self._is_speaking or not self.tts_queue.empty()

    def stop(self):
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)
        print("🛑 TTSEngine arrêté")


# ── Test ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("🧪 Test TTS Windows SAPI — en-US voice")
    tts = TTSEngine()
    time.sleep(1)
    tts.speak("Fitness session started. Let's go!")
    time.sleep(4)
    tts.speak("Align your knees with your toes.")
    time.sleep(4)
    tts.speak("Great form! Keep pushing!")
    time.sleep(4)
    tts.stop()
    print("✅ Test TTS terminé")