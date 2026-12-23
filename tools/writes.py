"""Single logged write path for ROM edits.

Every build transform receives a bytearray ROM and a WriteLog. `put()` checks bounds and overlap
against earlier writes, records the clean-ROM bytes it expects to replace, and appends the change.
A log line is `OFFSET ORIG_HEX NEW_HEX writer`.
"""
from __future__ import annotations

import bisect
from pathlib import Path


class WriteLog:
    def __init__(self, original: bytes):
        self.original = bytes(original)
        self.entries: list[tuple[int, bytes, bytes, str]] = []
        self.spans: list[tuple[int, int, str]] = []

    def put(self, rom: bytearray, offset: int, data: bytes, by: str, assert_orig: bytes | None = None) -> None:
        """Write `data` at `offset`; fail on bad range, overlap, or wrong expected bytes.

        No-op writes (data already equals the clean ROM bytes) are ignored.
        """
        data = bytes(data)
        end = offset + len(data)
        if not data:
            return
        if offset < 0 or end > len(self.original):
            raise ValueError(f"{by}: write 0x{offset:X}..0x{end:X} outside ROM")
        if len(rom) != len(self.original):
            raise ValueError(f"{by}: working ROM size {len(rom)} != {len(self.original)}")
        place = bisect.bisect_left(self.spans, (offset,))  # sorted and disjoint: only the neighbours can overlap
        for start, stop, other in self.spans[max(0, place - 1):place + 1]:
            if offset < stop and start < end:
                raise ValueError(f"{by}: write 0x{offset:X}..0x{end:X} overlaps {other} at 0x{start:X}..0x{stop:X}")
        expected = self.original[offset:end]
        if assert_orig is not None and expected != bytes(assert_orig):
            raise ValueError(f"{by}: original bytes at 0x{offset:X} are {expected.hex()}, expected {bytes(assert_orig).hex()}")
        if expected == data:
            return
        self.spans.insert(place, (offset, end, by))
        self.entries.append((offset, expected, data, by))
        rom[offset:end] = data

    def log_text(self) -> str:
        lines = []
        for offset, expected, data, by in sorted(self.entries, key=lambda entry: entry[0]):
            lines.append(f"{offset:06X} {expected.hex()} {data.hex()} {by}")
        return "\n".join(lines) + ("\n" if lines else "")

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.log_text(), encoding="utf-8", newline="\n")
