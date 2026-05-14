import socket
import subprocess
import threading
import os

SOCKET_PATH = '/tmp/tts_audio_server.sock'

def handle_client(conn):
    try:
        # Read all data until client closes connection
        chunks = []
        while True:
            chunk = conn.recv(1024)
            if not chunk:
                break
            chunks.append(chunk)
        data = b''.join(chunks)
        if not data:
            return
        wav_path = data.decode('utf-8').strip()
        if os.path.exists(wav_path):
            print(f"[AUDIO SERVER] Playing: {wav_path}")
            try:
                subprocess.run(['aplay', '-D', 'hw:0,3', wav_path], check=True)
            except Exception as e:
                print(f"[AUDIO SERVER] aplay failed: {e}")
        else:
            print(f"[AUDIO SERVER] File not found: {wav_path}")
        # Always send a 'done' message so client can block until finished
        try:
            conn.sendall(b'done')
        except Exception:
            pass
    finally:
        conn.close()

def main():
    if os.path.exists(SOCKET_PATH):
        os.remove(SOCKET_PATH)
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(SOCKET_PATH)
    server.listen(5)
    print(f"[AUDIO SERVER] Listening on {SOCKET_PATH}")
    try:
        while True:
            conn, _ = server.accept()
            threading.Thread(target=handle_client, args=(conn,), daemon=True).start()
    finally:
        server.close()
        os.remove(SOCKET_PATH)

if __name__ == '__main__':
    main()

