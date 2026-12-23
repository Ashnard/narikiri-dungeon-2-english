"""One-command check: ROM identity plus the repository test suite.

Grows with the project: build/identity, extraction roundtrip, text lint and
QA gates are added here as each phase lands. The pre-commit hook runs this.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from check_rom import check  # noqa: E402


def main():
    check()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        sys.exit(1)
    print(f"check ok: {result.testsRun} tests")


if __name__ == "__main__":
    main()
