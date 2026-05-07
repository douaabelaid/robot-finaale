#!/usr/bin/env python3
"""
TTS_CLIENT.PY - Client for TTS Server

Lightweight client to send TTS requests to the separate TTS server process.
Replaces heavy TTSEngine imports in main system.
"""

import socket
import time
import threading

class TTSClient:
    """Lightweight TTS client that communicates with TTS server."""
    
    def __init__(self, socket_path="/tmp/robot_gym_tts.sock"):
        self.socket_path = socket_path
        self._last_spoken = ""
        self._last_speak_time = 0.0
        self._tts_lock = threading.Lock()
        
    def speak(self, text: str, force: bool = False):
        """Send text to TTS server for speech synthesis."""
        if not text:
            return
            
        # Deduplication
        now = time.time()
        with self._tts_lock:
            if not force and text == self._last_spoken and now - self._last_speak_time < 4.0:
                return
            self._last_spoken = text
            self._last_speak_time = now
        
        # Clean text
        text = text.strip()[:100]  # Limit length
        
        try:
            # Connect to TTS server
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.settimeout(1.0)  # 1 second timeout
            client.connect(self.socket_path)
            
            # Send text
            client.send((text + '\n').encode('utf-8'))
            
            # Get response
            response = client.recv(64).decode('utf-8').strip()
            client.close()
            
            if response == "OK":
                return True
            elif response == "QUEUE_FULL":
                print("⚠️  TTS queue full")
                return False
            else:
                print(f"⚠️  TTS server response: {response}")
                return False
                
        except socket.error as e:
            print(f"⚠️  TTS server unavailable: {e}")
            return False
        except Exception as e:
            print(f"⚠️  TTS client error: {e}")
            return False
            
    def is_server_available(self):
        """Check if TTS server is running."""
        try:
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.settimeout(0.5)
            client.connect(self.socket_path)
            client.close()
            return True
        except:
            return False

# Global TTS client instance
_tts_client = None

def get_tts_client():
    """Get singleton TTS client."""
    global _tts_client
    if _tts_client is None:
        _tts_client = TTSClient()
    return _tts_client

def speak(text: str, force: bool = False):
    """Convenience function for TTS."""
    client = get_tts_client()
    return client.speak(text, force)
