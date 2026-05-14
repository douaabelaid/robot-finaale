from tts_engine import TTSEngine
# This will generate all WAVs in tts_wavs/ using your phrase list
tts = TTSEngine(method='aplay')
tts.generate_wavs()
