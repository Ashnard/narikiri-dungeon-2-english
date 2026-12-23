"""Build the English ROM and BPS patch from the clean Japanese dump.

build_image() applies TRANSFORMS (redrawn text graphics and fonts, variable-width dialogue) through the logged WriteLog
path; the identity test keeps an empty transform list equal to the clean dump. Output size is always exactly 8 MiB.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bps  # noqa: E402
import events  # noqa: E402
import names  # noqa: E402
import script  # noqa: E402
import textgfx  # noqa: E402
import vwf  # noqa: E402
from check_rom import check  # noqa: E402
from writes import WriteLog  # noqa: E402

TRANSFORMS = (textgfx.apply, vwf.apply, events.apply, names.apply, script.apply)

SOURCE = ROOT / "rom/narikiri2.gba"
OUTPUT_DIR = ROOT / "build"
ROM_SIZE = 8 * 1024 * 1024


def load_clean() -> bytes:
    check()
    source = SOURCE.read_bytes()
    if len(source) != ROM_SIZE:
        raise ValueError(f"clean dump size {len(source)} != {ROM_SIZE}")
    return source


def build_image(source: bytes | None = None, transforms=()):
    """Apply transforms(rom, log) in order; return (target bytes, WriteLog)."""
    source = load_clean() if source is None else bytes(source)
    if len(source) != ROM_SIZE:
        raise ValueError(f"source size {len(source)} != {ROM_SIZE}")
    rom = bytearray(source)
    log = WriteLog(source)
    for transform in transforms:
        transform(rom, log)
    target = bytes(rom)
    if len(target) != ROM_SIZE:
        raise ValueError(f"target size {len(target)} != {ROM_SIZE}")
    return target, log


def write_outputs(source: bytes, target: bytes, log: WriteLog, output_dir: Path = OUTPUT_DIR):
    output_dir.mkdir(parents=True, exist_ok=True)
    rom_path = output_dir / "narikiri2_en.gba"
    patch_path = output_dir / "narikiri2_en.bps"
    log.save(output_dir / "writes.txt")
    rom_path.write_bytes(target)
    patch = bps.make(source, target)
    if bps.apply(source, patch) != target:
        raise RuntimeError("BPS re-apply mismatch")
    patch_path.write_bytes(patch)
    return rom_path, patch_path


def main():
    source = load_clean()
    target, log = build_image(source, TRANSFORMS)
    rom_path, patch_path = write_outputs(source, target, log)
    digest = hashlib.sha1(target).hexdigest()
    state = "identity" if target == source else f"{len(log.entries)} writes"
    print(f"{rom_path.relative_to(ROOT)}: {len(target)} bytes, {state}, sha1 {digest}")
    print(f"{patch_path.relative_to(ROOT)}: {patch_path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
