import subprocess
import sys


def test_prints_hello() -> None:
    out = subprocess.run([sys.executable, "main.py"], capture_output=True, text=True).stdout
    assert out.strip() == "hello"
