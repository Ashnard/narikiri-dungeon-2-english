"""Create and apply BPS patches (standard library only).

    python -X utf8 tools/bps.py CLEAN.gba PATCH.bps OUT.gba    # apply a patch

A patch is a list of actions that write the target from start to end. Data that the build only moved is copied from the
player's own ROM, so the patch does not carry it.
"""
import sys
import zlib
from pathlib import Path

SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)
BLOCK = 32  # moved data is recognised by blocks of this size
MIN_RUN = 12  # shorter runs of one byte are stored as they are
MIN_SAME = 4  # shorter unchanged stretches inside a change are stored as they are


def pack(value: int) -> bytes:
    """BPS number: seven bits a byte, lowest first, the last byte marked with bit 7; one less for every further byte."""
    data = bytearray()
    while value > 0x7F:
        data.append(value & 0x7F)
        value = (value >> 7) - 1
    data.append(value | 0x80)
    return bytes(data)


def pack_offset(value: int) -> bytes:
    return pack(abs(value) << 1 | (value < 0))


def checksum(data: bytes) -> bytes:
    return zlib.crc32(data).to_bytes(4, "little")


def changes(source: bytes, target: bytes) -> list[tuple[int, int]]:
    """Ranges of the target that differ from the same place in the source; close neighbours are joined."""
    ranges, step = [], 256
    for start in range(0, len(target), step):
        if source[start:start + step] == target[start:start + step]:
            continue
        for at in range(start, min(start + step, len(target))):
            if at < len(source) and source[at] == target[at]:
                continue
            if ranges and at - ranges[-1][1] < MIN_SAME:
                ranges[-1][1] = at + 1
            else:
                ranges.append([at, at + 1])
    return [(low, high) for low, high in ranges]


def common_length(a: bytes, i: int, b: bytes, j: int, end: int) -> int:
    length = 0
    while j + length < end and i + length < len(a) and a[i + length] == b[j + length]:
        length += 1
    return length


def make(source: bytes, target: bytes) -> bytes:
    blocks = {}
    for at in range(0, len(source) - BLOCK + 1, 4):
        blocks.setdefault(source[at:at + BLOCK], at)
    patch = bytearray(b"BPS1" + pack(len(source)) + pack(len(target)) + pack(0))
    done = copied_source = copied_target = 0

    def action(kind, length):
        patch.extend(pack(length - 1 << 2 | kind))

    def literal(low, high):
        if high > low:
            action(TARGET_READ, high - low)
            patch.extend(target[low:high])

    for low, high in changes(source, target):
        if low > done:
            action(SOURCE_READ, low - done)
        at = pending = low
        while at < high:
            run = 1
            while at + run < high and target[at + run] == target[at]:
                run += 1
            if run >= MIN_RUN:  # write the byte once and repeat it
                literal(pending, at + 1)
                action(TARGET_COPY, run - 1)
                patch.extend(pack_offset(at - copied_target))
                copied_target = at + run - 1
                at = pending = at + run
                continue
            origin = blocks.get(target[at:at + BLOCK]) if at + BLOCK <= high else None
            if origin is not None:
                length = common_length(source, origin, target, at, high)
                literal(pending, at)
                action(SOURCE_COPY, length)
                patch.extend(pack_offset(origin - copied_source))
                copied_source = origin + length
                at = pending = at + length
                continue
            at += 1
        literal(pending, high)
        done = high
    if done < len(target):
        action(SOURCE_READ, len(target) - done)
    patch += checksum(source) + checksum(target)
    return bytes(patch + checksum(patch))


def apply(source: bytes, patch: bytes) -> bytes:
    if patch[:4] != b"BPS1" or checksum(patch[:-4]) != patch[-4:]:
        raise ValueError("not a BPS patch, or a damaged one")
    if checksum(source) != patch[-12:-8]:
        raise ValueError("this patch is for a different ROM")
    at = 4

    def number():
        nonlocal at
        value, weight = 0, 1
        while True:
            byte = patch[at]
            at += 1
            value += (byte & 0x7F) * weight
            if byte & 0x80:
                return value
            weight <<= 7
            value += weight

    def offset():
        value = number()
        return -(value >> 1) if value & 1 else value >> 1

    number()
    size = number()
    note = number()
    at += note
    target = bytearray()
    from_source = from_target = 0
    while at < len(patch) - 12:
        value = number()
        kind, length = value & 3, (value >> 2) + 1
        if kind == SOURCE_READ:
            target += source[len(target):len(target) + length]
        elif kind == TARGET_READ:
            target += patch[at:at + length]
            at += length
        elif kind == SOURCE_COPY:
            from_source += offset()
            target += source[from_source:from_source + length]
            from_source += length
        else:
            from_target += offset()
            for _ in range(length):  # may read what it has just written
                target.append(target[from_target])
                from_target += 1
    if len(target) != size or checksum(target) != patch[-8:-4]:
        raise ValueError("the patched file is not what the patch describes")
    return bytes(target)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    clean, patch_file, out = map(Path, sys.argv[1:])
    try:
        out.write_bytes(apply(clean.read_bytes(), patch_file.read_bytes()))
    except ValueError as error:
        sys.exit(str(error))
    print(f"wrote {out}")
