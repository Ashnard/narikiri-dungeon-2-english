# Compression and compressed resources

Status: Phase 1D, updated 2026-12-14. **Verified** items were reproduced on our clean dump with
`tools/gba_compress.py` / `tools/scan_compressed.py`; **reported** items come from the public Korean
ND2 notes and still need local disassembly/runtime proof.

## 1. Codecs (`tools/gba_compress.py`)

All streams use the standard GBA BIOS 4-byte header: low byte = type, upper 24 bits little-endian =
decompressed size.

| Type | Name | Format | Status |
|---|---|---|---|
| `0x10` | LZ77 (LZ10) | flag byte MSB-first; 1 = 2-byte reference (`len = (b0>>4)+3`, `disp = ((b0&0xF)<<8|b1)+1`), 0 = literal | decompressor + greedy compressor, roundtrip verified |
| `0x30` | Run-length | byte-oriented blocks: control byte with bit7=0 copies `(c&0x7F)+1` literal bytes; bit7=1 repeats the next byte `(c&0x7F)+3` times (3..130). Final block may overshoot the declared size by up to 3 bytes; output is truncated to header size | decompressor + compressor, roundtrip verified |
| `0x20` | Huffman | not yet implemented; raises `HuffmanError` | recognised only; no current target depends on it |

Tests (`tests/test_compress.py`):
- synthetic LZ77 and RL roundtrips (including long runs and repeated patterns);
- **real RL block at `0x3AC1D8`**: header `30 80 00 00` -> 128 bytes (133-byte stream), first bytes
  `30 33 03 00 33 33 00 00 33 00 00 00 ...`. This matches the Korean note that the formation-selection
  border lives here and matches their byte-oriented RL reader; the first attempt used a wrong
  flag-bit RL interpretation and was corrected against this block (`gba_rl.py` in the Korean repo).
  Recompressing with our RL encoder and decompressing gives the same 128 bytes.
- RL decoder tolerates a final block overshooting the declared size by up to 3 bytes (some real map
  resources rely on this), truncating to header size. The compressor never emits overshoot.
- **real LZ77 block at `0x37B3D0`**: header `10 00 05 00` -> 1280 bytes; decoded and recompressed/
  decompressed roundtrip passes. `0x37B3D0 = 0x3768F8 + 0x4AD8`, i.e. offset-table entry 5 of the
  title resource block described below.

The compressor is greedy and not guaranteed to reproduce the original encoder's byte stream, only the
decoded bytes. Untouched resources stay byte-identical in the identity build; modified resources are
recompressed and checked by decoded-output equality.

## 2. Title resource block (first verified container)

At `0x3768F8` there is a resource archive matching the accessor at `0x080033FC` exactly:
`count = 20` at `0x3768F8`, then 20 little-endian u32 offsets relative to `0x3768F8` starting at
`0x3768FC` (`0x54, 0xD4, 0xF4, 0x114, 0x4AD8, ..., 0x97BC`). Entries 0,1,2,5,6,7 point at raw
RGB555 palette blocks; all other entries are compressed streams. Verified layout:

| Index | Offset -> ROM | Header / decoded | Content (see graphics.md) |
|---|---|---|---|
| 0 | 0x54 -> 0x37694C | raw 128 B | palettes banks 0-3 |
| 1,2 | 0xD4, 0xF4 -> 0x3769CC, 0x3769EC | raw 32 B each | palettes |
| 3 | 0x114 -> 0x376A0C | RL `30 00 50 00`, 20480 B | TBD |
| 4 | 0x4AD8 -> 0x37B3D0 | LZ77 `10 00 05 00`, 1280 B | tests/test_compress.py |
| 5,6,7 | 0x503C, 0x50BC, 0x50DC -> 0x37B934, 0x37B9B4, 0x37B9D4 | raw 128+32+32 B | palettes |
| 8 | 0x50FC -> 0x37B9F4 | RL `30 80 0A 00`, 2688 B | TBD |
| 9 | 0x57A4 -> 0x37C09C | RL `30 C0 42 00`, 17088 B | title logo |
| 10 | 0x7A78 -> 0x37E370 | RL, 512 B | title prompt |
| 11 | 0x7BF0 -> 0x37E4E8 | RL `30 00 01 00`, 256 B | TBD |
| 12 | 0x7C8C -> 0x37E584 | RL `30 80 01 00`, 384 B | title menu trade |
| 13 | 0x7DB4 -> 0x37E6AC | RL, 512 B | continue |
| 14 | 0x7F3C -> 0x37E834 | RL, 512 B | new game |
| 15 | 0x80DC -> 0x37E9D4 | RL, 640 B | resume |
| 16 | 0x82F0 -> 0x37EBE8 | RL, 3328 B | copyright line |
| 17 | 0x8AE8 -> 0x37F3E0 | RL, 3584 B | TBD |
| 18 | 0x933C -> 0x37FC34 | RL `30 A0 05 00`, 1440 B | Namco sub-logo (1150-byte stream) |
| 19 | 0x97BC -> 0x3800B4 | RL `30 00 18 00`, 6144 B | last entry; following bytes are the next data |

Other resource tables: `0x380F08` (135 entries, map labels/hints) and `0x3A7ADC` (87 entries, UI/hints/
battle palettes); total 242 entries. The archive ends at the next data after entry 19's stream;
ownership of bytes beyond a decoded stream's end must be checked per resource before replacing
anything.

Decoder at `0x080033D4` (**verified by Thumb disassembly**): takes the stream pointer in r0, reads the
high nibble of byte 0 (`lsls #24; lsrs #28`), calls `0x080A6040` for nibble 1 (LZ77) or `0x080A604C`
for nibble 3 (RL), and returns without decompressing for anything else (a malformed `00` type byte
therefore caused the formation-border bug documented by the Korean project). `0x080A6040` is verified
as `svc #0x11; bx lr` (BIOS LZ77UnCompWram) and `0x080A604C` as `svc #0x14; bx lr` (RLUnCompWram).
Right after the decoder, `0x080033FC` is a table accessor: r0 = table base,
r1 = index; it checks `[r0]` as count, then returns `r0 + ((u32*)(r0+4))[r1]` — i.e. u32 count then
u32 offsets relative to the table base. Our codecs are the standard BIOS formats and match real
blocks above.

## 2b. All three resource tables decode (`tools/resources.py`, `tests/test_resources.py`)

Verified over the clean dump: table counts are exactly 20 / 135 / 87 (total 242 entries), all starts
ascending. **229 entries decompress** with our LZ77/RL codec (including the two JP-original map
resources whose final RL block overshoots by up to 3 bytes); **13 entries are raw RGB555 palettes**
(32/64/128/320/512 bytes). No Huffman (`0x20`) resource exists in these tables.

## 3. Stream scan (`tools/scan_compressed.py`)

4-aligned scan of the asset-heavy region `0x370000..0x3B0000`:
- **302 valid streams**: 204 RL (`0x30`), 98 LZ77 (`0x10`). Stored in `work/re/compressed_streams.tsv`.
- Whole-ROM scan finds 7,361 "valid" streams (6,590 RL, 771 LZ), dominated by accidental matches in
  code/data; never treat an arbitrary header hit as a resource. Use resource tables and consumer
  routines for ownership.

## 4. What still needs doing

- Disassemble/verify `0x080033D4` and its callers, and record which resource tables point at which
  streams (title, town/world labels, battle HUD, formation, hints, fonts, opening/map captions).
- Map each resource to its VRAM/OAM destination and palette (needed for the Phase 1E graphics survey).
- Implement Huffman only if a real in-scope resource uses `0x20`.
- Build a resource-aware `unpack/repack` layer for the Phase 3 identity build: untouched streams copied
  verbatim, modified streams recompressed with decoded-equality checks and bounds checks against the
  next resource.
