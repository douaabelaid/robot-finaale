import sys
import subprocess
subprocess.run(['aplay', '-D', 'hw:0,3', sys.argv[1]], check=True)

