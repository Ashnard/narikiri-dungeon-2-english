"""Check that rom/narikiri2.gba is the clean Japanese dump named in rom.sha1."""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check():
    expected, name = (ROOT / "rom.sha1").read_text(encoding="utf-8").split()
    rom = ROOT / name
    if not rom.is_file():
        sys.exit(f"{name} not found: put your clean Japanese dump there (see README.md)")
    actual = hashlib.sha1(rom.read_bytes()).hexdigest()
    if actual != expected:
        sys.exit(f"{name} is not the clean Japanese dump: its SHA-1 is {actual}, not {expected}")


if __name__ == "__main__":
    check()
    print("ROM ok")
