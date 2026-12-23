"""GBA BIOS LZ77 (0x10) and run-length (0x30) compression, verified on real blocks.

Header: 4 little-endian bytes; low byte is the type (0x10 LZ77, 0x30 RL),
upper 24 bits are the decompressed size. Both codecs are the standard GBA BIOS
SWI 0x11 (LZ77UnCompWram) and SWI 0x14 (RLUnCompWram) formats.

Huffman (0x20) is recognised but not implemented yet; no resource handled by
the current build needs it. Callers must handle HuffmanError explicitly.
"""
from __future__ import annotations

import struct

LZ77 = 0x10
HUFFMAN = 0x20
RL = 0x30


class CompressionError(ValueError):
    """Invalid or unsupported GBA compressed stream."""


class HuffmanError(CompressionError):
    """Huffman streams are not supported yet."""


def header(kind: int, size: int) -> bytes:
    if kind not in (LZ77, HUFFMAN, RL):
        raise CompressionError(f"unknown compression type 0x{kind:02X}")
    if not 0 <= size <= 0xFFFFFF:
        raise CompressionError("decompressed size does not fit the 24-bit header")
    return bytes((kind,)) + size.to_bytes(3, "little")


def read_header(data: bytes) -> tuple[int, int]:
    if len(data) < 4:
        raise CompressionError("stream shorter than its 4-byte header")
    kind = data[0]
    size = int.from_bytes(data[1:4], "little")
    return kind, size


def lz77_decompress(data: bytes) -> bytes:
    """Decompress a standard GBA/LZ10 stream (header included)."""
    kind, size = read_header(data)
    if kind != LZ77:
        raise CompressionError(f"expected LZ77 header 0x10, got 0x{kind:02X}")
    out = bytearray()
    pos = 4
    length = len(data)
    while len(out) < size:
        if pos >= length:
            raise CompressionError("truncated LZ77 flags")
        flags = data[pos]
        pos += 1
        for bit in range(7, -1, -1):
            if len(out) >= size:
                break
            if flags & (1 << bit):
                if pos + 2 > length:
                    raise CompressionError("truncated LZ77 reference")
                b0, b1 = data[pos], data[pos + 1]
                pos += 2
                count = ((b0 >> 4) & 0x0F) + 3
                displacement = (((b0 & 0x0F) << 8) | b1) + 1
                if displacement > len(out):
                    raise CompressionError("LZ77 reference before start of output")
                start = len(out) - displacement
                for i in range(count):
                    if len(out) >= size:
                        break
                    out.append(out[start + i])
            else:
                if pos >= length:
                    raise CompressionError("truncated LZ77 literal")
                out.append(data[pos])
                pos += 1
    if len(out) != size:
        raise CompressionError(f"LZ77 size mismatch: header {size}, decoded {len(out)}")
    return bytes(out)


def lz77_compress(raw: bytes, max_chain: int = 128) -> bytes:
    """Compress to standard LZ10: cheapest parse over the longest match found in the last max_chain candidates.

    Never emits distance 1: the BIOS VRAM decoder writes halfwords, so such a reference would read stale memory.
    """
    if len(raw) > 0xFFFFFF:
        raise CompressionError("input too large for LZ77 header")
    raw = bytes(raw)
    length = len(raw)
    # Longest match at every position; hash chains on 3-byte prefixes keep this fast on real graphics.
    head: dict[bytes, list[int]] = {}
    matches = [(0, 0)] * length
    for pos in range(length - 2):
        chain = head.setdefault(raw[pos:pos + 3], [])
        limit = min(18, length - pos)
        best_len = best_disp = 0
        for prev in reversed(chain[-max_chain:]):
            disp = pos - prev
            if disp > 4096:
                break
            if disp < 2:
                continue
            current = 3
            while current < limit and raw[prev + current] == raw[pos + current]:
                current += 1
            if current > best_len:
                best_len, best_disp = current, disp
                if best_len == limit:
                    break
        matches[pos] = (best_len, best_disp)
        chain.append(pos)
    # Cheapest way to the end from each position: a literal costs 9 bits, a match 17.
    cost = [0] * (length + 1)
    step = [1] * length
    for pos in range(length - 1, -1, -1):
        cost[pos] = 9 + cost[pos + 1]
        for size in range(3, matches[pos][0] + 1):
            if 17 + cost[pos + size] < cost[pos]:
                cost[pos], step[pos] = 17 + cost[pos + size], size
    out = bytearray(header(LZ77, length))
    pos = 0
    while pos < length:
        flag_index = len(out)
        out.append(0)
        for bit in range(7, -1, -1):
            if pos >= length:
                break
            if step[pos] >= 3:
                out[flag_index] |= 1 << bit
                out += (((step[pos] - 3) << 12) | (matches[pos][1] - 1)).to_bytes(2, "big")
            else:
                out.append(raw[pos])
            pos += step[pos]
    return bytes(out)


def rl_decompress(data: bytes) -> bytes:
    """Decompress a standard GBA run-length stream (header included).

    Each block starts with a control byte:
      bit7 = 0: copy the next (control & 0x7F) + 1 bytes literally;
      bit7 = 1: repeat the next byte (control & 0x7F) + 3 times.
    The BIOS decoder tolerates a final repeat block overshooting the declared
    size (some real streams use up to 3 padding bytes); the result is truncated
    to the header size.
    """
    kind, size = read_header(data)
    if kind != RL:
        raise CompressionError(f"expected RL header 0x30, got 0x{kind:02X}")
    out = bytearray()
    pos = 4
    length = len(data)
    while len(out) < size:
        if pos >= length:
            raise CompressionError("truncated RL control byte")
        control = data[pos]
        pos += 1
        if control & 0x80:
            count = (control & 0x7F) + 3
            if pos >= length:
                raise CompressionError("truncated RL repeat block")
            value = data[pos]
            pos += 1
            out.extend(bytes((value,)) * count)
        else:
            count = (control & 0x7F) + 1
            if pos + count > length:
                raise CompressionError("truncated RL literal block")
            out.extend(data[pos:pos + count])
            pos += count
    if len(out) > size + 3:
        raise CompressionError(f"RL output {len(out)} overshoots header size {size} by more than 3 bytes")
    return bytes(out[:size])


def rl_compress(raw: bytes) -> bytes:
    """Compress to standard GBA RL (header included). Repeat blocks cover 3..130 equal bytes."""
    if len(raw) > 0xFFFFFF:
        raise CompressionError("input too large for RL header")
    out = bytearray(header(RL, len(raw)))
    pos = 0
    length = len(raw)
    while pos < length:
        run = 1
        while pos + run < length and run < 130 and raw[pos + run] == raw[pos]:
            run += 1
        if run >= 3:
            out.append(0x80 | (run - 3))
            out.append(raw[pos])
            pos += run
            continue
        # Collect literals up to 128 bytes, stopping before the next repeat run.
        start = pos
        pos += 1
        while pos < length and pos - start < 128:
            next_run = 1
            while pos + next_run < length and next_run < 3 and raw[pos + next_run] == raw[pos]:
                next_run += 1
            if next_run >= 3:
                break
            pos += 1
        block = raw[start:pos]
        out.append(len(block) - 1)
        out.extend(block)
    return bytes(out)


def decompress(data: bytes) -> bytes:
    kind, _ = read_header(data)
    if kind == LZ77:
        return lz77_decompress(data)
    if kind == RL:
        return rl_decompress(data)
    if kind == HUFFMAN:
        raise HuffmanError("Huffman (0x20) compression is not implemented yet")
    raise CompressionError(f"unsupported compression type 0x{kind:02X}")


def compress(raw: bytes, kind: int) -> bytes:
    if kind == LZ77:
        return lz77_compress(raw)
    if kind == RL:
        return rl_compress(raw)
    if kind == HUFFMAN:
        raise HuffmanError("Huffman (0x20) compression is not implemented yet")
    raise CompressionError(f"unsupported compression type 0x{kind:02X}")
