"""Small two-pass assembler for the Thumb (ARMv4T) subset this project's patches use. Standard library only.

    code, labels = assemble(text, origin, {"NAME": value})

One instruction per line, comments from ';' to the end. `name:` defines a label, `.equ NAME, value` a constant,
`ldr rX, =value` a pooled literal and `.pool` flushes the literals. Anything not listed here is an error, never a guess.
"""
from __future__ import annotations

import re
import struct


class AsmError(ValueError):
    pass


CONDITIONS = {name: number for number, name in enumerate(
    "beq bne bcs bcc bmi bpl bvs bvc bhi bls bge blt bgt ble".split())}
ALU = {name: number for number, name in enumerate(
    "ands eors lsls lsrs asrs adcs sbcs rors tst rsbs cmp cmn orrs muls bics mvns".split())}
SHIFTS = {"lsls": 0, "lsrs": 1, "asrs": 2}
REG_OFFSET = {"str": 0x5000, "strh": 0x5200, "strb": 0x5400, "ldrsb": 0x5600,
              "ldr": 0x5800, "ldrh": 0x5A00, "ldrb": 0x5C00, "ldrsh": 0x5E00}
IMM_OFFSET = {"str": (0x6000, 4), "ldr": (0x6800, 4), "strb": (0x7000, 1), "ldrb": (0x7800, 1),
              "strh": (0x8000, 2), "ldrh": (0x8800, 2)}
NAMED = {"sp": 13, "lr": 14, "pc": 15}


def register(text: str) -> int | None:
    if text in NAMED:
        return NAMED[text]
    match = re.fullmatch(r"r(\d+)", text)
    return int(match[1]) if match and int(match[1]) < 16 else None


def low(text: str) -> int:
    number = register(text)
    if number is None or number > 7:
        raise AsmError(f"{text!r} is not a low register")
    return number


def split_operands(text: str) -> list[str]:
    return [part.strip() for part in re.findall(r"\[[^\]]*\]|\{[^}]*\}|[^,\s][^,]*", text)]


def register_list(text: str) -> tuple[int, bool]:
    bits, extra = 0, False
    for part in text.strip("{}").split(","):
        part = part.strip()
        if part in ("lr", "pc"):
            extra = True
        elif "-" in part:
            first, last = (low(item) for item in part.split("-"))
            bits |= sum(1 << number for number in range(first, last + 1))
        else:
            bits |= 1 << low(part)
    return bits, extra


def assemble(text: str, origin: int, constants: dict[str, int] | None = None) -> tuple[bytes, dict[str, int]]:
    symbols, items, pool, at = dict(constants or {}), [], [], origin

    def flush():
        nonlocal at
        if pool:
            if at % 4:
                items.append((at, 0, "pad", []))
                at += 2
            for number, (label, value) in enumerate(pool):
                symbols[label] = at
                items.append((at, 0, ".word", [value]))
                at += 4
            pool.clear()

    for number, line in enumerate(text.splitlines(), 1):
        line = line.split(";")[0].strip()
        while match := re.match(r"(\w+):\s*", line):
            if match[1] in symbols:
                raise AsmError(f"line {number}: {match[1]} defined twice")
            symbols[match[1]] = at
            line = line[match.end():]
        if not line:
            continue
        name, _, rest = line.partition(" ")
        operands = split_operands(rest)
        if name == ".equ":
            symbols[operands[0]] = int(operands[1], 0)
            continue
        if name == ".pool":
            flush()
            continue
        if name == "ldr" and operands[1].startswith("="):
            label = next((key for key, value in pool if value == operands[1][1:]), None)
            if label is None:
                label = f"literal at line {number}"
                pool.append((label, operands[1][1:]))
            operands[1] = "@" + label
        items.append((at, number, name, operands))
        at += 4 if name == "bl" else 2
    flush()

    def value(token: str) -> int:
        total = 0
        for sign, part in re.findall(r"([+-]?)\s*([^+-]+)", token.lstrip("#")):
            part = part.strip()
            amount = symbols[part] if part in symbols else int(part, 0)
            total += -amount if sign == "-" else amount
        return total

    out = bytearray()
    for at, number, name, operands in items:
        try:
            code = encode(name, operands, at, value, symbols)
        except (AsmError, ValueError, IndexError) as error:
            raise AsmError(f"line {number}: {name} {', '.join(operands)}: {error}") from None
        if at != origin + len(out):
            raise AsmError(f"line {number}: address mismatch")
        out += code
    return bytes(out), symbols


def field(amount: int, bits: int, scale: int = 1) -> int:
    if amount % scale or not 0 <= amount // scale < 1 << bits:
        raise AsmError(f"{amount} does not fit")
    return amount // scale


def branch(target: int, at: int, bits: int) -> int:
    distance = target - at - 4
    if distance % 2 or not -(1 << bits) <= distance < 1 << bits:
        raise AsmError(f"branch of {distance} bytes is out of range")
    return distance >> 1 & (1 << bits) - 1


def encode(name, operands, at, value, symbols) -> bytes:
    half = lambda *codes: struct.pack(f"<{len(codes)}H", *codes)
    if name == "pad":
        return half(0)
    if name == ".word":
        return struct.pack("<I", value(operands[0]) & 0xFFFFFFFF)
    if name in ("push", "pop"):
        bits, extra = register_list(operands[0])
        return half((0xB400 if name == "push" else 0xBC00) | extra << 8 | bits)
    if name == "b":
        return half(0xE000 | branch(value(operands[0]), at, 11))
    if name == "bl":
        offset = branch(value(operands[0]), at, 22)
        return half(0xF000 | offset >> 11 & 0x7FF, 0xF800 | offset & 0x7FF)
    if name in CONDITIONS:
        return half(0xD000 | CONDITIONS[name] << 8 | branch(value(operands[0]), at, 8))
    if name == "bx":
        return half(0x4700 | register(operands[0]) << 3)
    if name == "mov":
        to, source = register(operands[0]), register(operands[1])
        return half(0x4600 | (to & 8) << 4 | source << 3 | to & 7)
    if name == "add" and operands[0] == "sp" or name == "sub" and operands[0] == "sp":
        return half(0xB000 | (name == "sub") << 7 | field(value(operands[1]), 7, 4))
    if name == "add":
        if operands[1] == "sp":
            return half(0xA800 | low(operands[0]) << 8 | field(value(operands[2]), 8, 4))
        to, source = register(operands[0]), register(operands[1])
        if to < 8 and source < 8:
            raise AsmError("use adds for two low registers")
        return half(0x4400 | (to & 8) << 4 | source << 3 | to & 7)
    if name == "cmp" and register(operands[1]) is not None and max(register(item) for item in operands) > 7:
        to, source = register(operands[0]), register(operands[1])
        return half(0x4500 | (to & 8) << 4 | source << 3 | to & 7)
    if name in ("movs", "cmp") and operands[1].startswith("#"):
        return half((0x2000 if name == "movs" else 0x2800) | low(operands[0]) << 8 | field(value(operands[1]), 8))
    if name == "movs":
        return half(0x1C00 | low(operands[1]) << 3 | low(operands[0]))
    if name in ("adds", "subs"):
        minus = name == "subs"
        if len(operands) == 2:
            if operands[1].startswith("#"):
                return half(0x3000 | minus << 11 | low(operands[0]) << 8 | field(value(operands[1]), 8))
            operands = [operands[0], *operands]
        base = 0x1800 | minus << 9 | low(operands[1]) << 3 | low(operands[0])
        if operands[2].startswith("#"):
            return half(base | 0x400 | field(value(operands[2]), 3) << 6)
        return half(base | low(operands[2]) << 6)
    if name in SHIFTS and operands[-1].startswith("#"):
        source = operands[1] if len(operands) == 3 else operands[0]
        amount = field(value(operands[-1]), 5)
        if not amount and name != "lsls":
            raise AsmError("a right shift by 0 means 32")
        return half(SHIFTS[name] << 11 | amount << 6 | low(source) << 3 | low(operands[0]))
    if name in ALU and len(operands) == 2:
        return half(0x4000 | ALU[name] << 6 | low(operands[1]) << 3 | low(operands[0]))
    if name in REG_OFFSET:
        to, address = low(operands[0]), operands[1]
        if address.startswith("@"):
            return half(0x4800 | to << 8 | field(symbols[address[1:]] - (at + 4 & ~3), 8, 4))
        parts = [part.strip() for part in address.strip("[]").split(",")]
        if len(parts) == 2 and not parts[1].startswith("#"):
            return half(REG_OFFSET[name] | low(parts[1]) << 6 | low(parts[0]) << 3 | to)
        offset = value(parts[1]) if len(parts) == 2 else 0
        if parts[0] == "sp":
            return half({"str": 0x9000, "ldr": 0x9800}[name] | to << 8 | field(offset, 8, 4))
        base, scale = IMM_OFFSET[name]
        return half(base | field(offset, 5, scale) << 6 | low(parts[0]) << 3 | to)
    raise AsmError("unsupported instruction")
