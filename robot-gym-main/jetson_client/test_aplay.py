import subprocess

subprocess.run(['aplay', '-D', 'hw:0,3', 'tts_wavs/goodbye_stereo.wav'], check=True)
