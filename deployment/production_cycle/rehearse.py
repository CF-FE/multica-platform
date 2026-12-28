"""Exercise retirement in a fresh isolated fixture instead of staging legacy production."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    subprocess.run([sys.executable, "-IB", "-m", "unittest", "discover", "-s",
                    str(Path(__file__).resolve().parent), "-p", "test_retired_audio.py"], check=True)
