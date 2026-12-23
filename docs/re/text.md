# Text encoding, pointer inventory and open questions

Status: Phase 1 in progress, updated 2026-12-14. Findings marked **verified** were reproduced on
`rom/narikiri2.gba` in this repo; **reported** means the public Korean ND2 notes state it and we
have not yet proved it in our build.

## 1. Two text encodings (**verified** in `tools/game_text.py` + tests)

### Full text (CP932)

- Null-terminated CP932 strings: kanji/kana are normal Shift-JIS two-byte sequences; ASCII bytes are
  literal ASCII; `0x0A` is a line break.
- Example target `0x305064`:
  `何故だ？\nお前たちは何の為に戦う？@P私の邪魔をしようと言うのか？`
- Control/placeholder syntax is ASCII-ish: `@P`, `@L`, `@K`, `@I`, `@E`, `@T`, `@B`, `@C`, `@D`,
  `@F`, `@G`, `@N`, `@S`, `@c`, `@d`, `@e`, `@i`, `@t`, plus `%k`, `%l`, `%s`, `%d`/`%Nd`, `%0t`,
  `%h`, `%2d`-style printf widths. Semantics and argument counts are not yet mapped.
- Low control bytes (other than `0x0A`) in a pointer target are a reliable sign of binary data, not
  full text.

### Compact text (one-byte kana expanded through ROM tables)

- Stored as one-byte half-width kana codes plus optional `0x12` mode switches; the renderer expands
  each code through four 16-bit tables to a full-width glyph:
  - `0x0CADA4` ASCII table (32 entries; e.g. space -> `0x8140`, `-` etc.);
  - `0x0CAE64` kana mode 0, `0x0CAEE0` mode 0 dakuten/handakuten marks;
  - `0x0CAF18` kana mode 1 (hiragana vs katakana), `0x0CAF94` mode 1 marks.
- `0x12` toggles between mode 0 and mode 1; `0xDE`/`0xDF` combine with the preceding byte through
  the mark table (two bytes consumed).
- **Verified examples** (pointer slot -> target -> decoded):
  - `0x2B2CC0` -> `0x2B5790` -> `アースブレイド` (ITEM_001)
  - `0x2B2CD4` -> `0x2B5770` -> `アーチェのリボン` (ITEM_002, raw `b1 b0 c1 aa 12 c9 12 d8 ce de dd`)
  - `0x2B2CFC` -> `0x2B56EC` -> `アクアマント` (ITEM_004)
  - `0x2B2D10` -> `0x2B569C` -> `あじむしゃのあかし` (ITEM_005, raw starts/ends with `0x12`)
  - `0x2C165C` -> compact names `アーチェ`, `マリー`, `ルーティ`, `コングマン`, `ファラ`, `クレス` (pointer table at `0x2C14EC` etc.)
- The Korean code's `decode_game_text` describes the same table walk. Its Hangul glyph range
  (`index >= 671`) belongs to the Korean build and does not occur in Japanese text.

### Compact text is not only item names

Compact decoding also applies to dialogue/menu strings in pages `0x30-0x37`:
`俺様はコングマン！\n世界最強の男だ！`, `へっ？`, `右に同じっ`, `盗賊で来なさい（仮）`, etc.
A CP932-only extractor wrongly shows these as half-width kana or drops them. Any extractor must
decode both encodings and track which renderer consumes each string.

## 2. Pointer and candidate inventory

`tools/inventory.py` scans every 4-aligned 32-bit little-endian word for GBA ROM pointers and keeps
targets in the first-pass text band `[0x280000, 0x380000)` that decode as Japanese under either
codec, dropping full strings with low control bytes and one-byte compact false positives.

Current output (`work/re/pointer_candidates.tsv`, rebuilt by `python -X utf8 tools/inventory.py`):

| Metric | Count |
|---|---|
| Candidate targets | **9,715** |
| Pointer sites pointing at them | **10,741** |
| `full` (CP932) targets | **7,578** |
| `compact` targets | **2,137** |

Targets by 64 KiB page: `29:1 2a:1 2b:1372 2c:1186 30:651 31:1120 32:1067 33:1030 34:1079 35:962 36:1053 37:193`.

Punctuation-only lines are included: `……`, `！？`, `『』`, `－－－` etc. are real text even without
kana/kanji. ASCII-only dev placeholders such as `enemy0`, `party1`, `none` and dash fillers are tracked
separately rather than as Japanese text.

Why the band: scanning the whole ROM finds ~14,000 decodable targets, but pages below `0x28` and
above `0x37` are overwhelmingly binary data that happens to decode (e.g. `0x6D`, `0x73`, `0x7B`,
`0x7C`, `0x7F` pointer-like tables, sprite data, code). Those must not enter the text table.

### Cross-check with the Korean baseline (**verified against our dump, reported coordinates**)

`analysis/v0.9c/pointer_audit.csv` from the public Korean repo lists 10,380 rows:
`full_text` 8,945, `compact` 1,227, `other_declared_pointer` 207, `pointer_table` 1. Reading the
clean JP ROM at the 10,172 `full_text`/`compact` storage offsets gives valid in-ROM pointers, all
null-terminated, 9,246 distinct targets (8,945 full-target unique, 1,051 compact-target unique).
Every one of those targets decodes as CP932 (including compact strings' half-width form), but
compact strings need the table codec for meaning.

Reconciliation of the pointer locations (done once, 2026-12-14; the script is no longer kept):

| Target category | Count |
|---|---|
| Shared (our scan + audit, including punctuation-only) | 9,234 |
| Audit-only ASCII placeholders (`-`, `---`, `???`, `enemyN`, `partyN`, `none`) | 12 |
| Ours-only interior alias (pointer lands inside another string body; not standalone) | 102 |
| Ours-only candidate (not in audit; mostly real names/NPC/options/event strings) | 324 |
| Ours-only short/symbol (compact one-char/symbol candidates) | 55 |

At the pointer-slot level: 10,152 of our 10,741 slots overlap the audit's 10,172; 20 audited slots
point only at the ASCII placeholders; 589 slots are ours-only. The audit carries consumer IDs in
eight families whose storage ranges are already useful table boundaries:

| Family | Rows | Pointer slots | Pointer targets | ID grouping |
|---|---|---|---|---|
| D | 8,945 | `0x0091FC..0x7F9604` | `0x2B38F0..0x3741BC` | full-text/scenario/punctuation |
| ITEM | 157 | `0x2B2CAC..0x2B38DC` | `0x2B3910..0x2B57A8` | item names/descriptions |
| JOB | 201 | `0x2B5810..0x2B8A10` | `0x2B8A4C..0x2B95B8` | jobs/classes/artes names? verify |
| MONSTER | 165 | `0x2BF4D4..0x2C1624` | `0x2C1658..0x2C1C08` | monster names |
| CHARACTER | 22 | `0x2C5334..0x2C567C` | `0x2C5714..0x2C5FF8` | character/person names |
| BATTLE | 71 | `0x2C7B60..0x375E24` | `0x2BF2A4..0x2C7B58` | battle/UI messages |
| ARTE | 232 | `0x374A38..0x375C44` | `0x2BC354..0x2BEFE4` | arte/skill names in a table near compressed assets |
| SELECT | 379 | `0x3AE0C0..0x3AE6B4` | `0x2C7BD0..0x2C860C` | selection/menu strings |

The audit's `D` family mixes dialogue, system messages and placeholders; the family ranges are a map
of where to look, not yet a per-table stride proof. `SELECT` storage span `0x5F4` over 379 entries is
almost exactly 4 bytes per entry, consistent with a plain u32 pointer table at `0x3AE0C0`.

Evidence that the first scan's 10,897/11,916 number was inflated: it decoded compact
strings as raw half-width CP932 (and counted half-width kana-only strings), so it mixed compact text
with noise. The 9,715-target inventory is the working baseline until every ours-only row is resolved
by the exact table/consumer audit.

## 3. Known table structure

- Item table at `0x2B2CAC`, record stride `0x14`: pointer slots at `+0x00` (name) and `+0x10`
  (description). **Verified** stride/name slots for ITEM_000..011; count 157 and description pointer
  offset are **reported** by the Korean notes and need local verification.
- Pointer table at `0x2C14EC`.. (`0x2C165C` target block) holds compact character/person names.
- More tables (job/class names, skills, monster/character books, UI labels, message IDs) visible in
  pages `0x28-0x2C`; not yet delimited.

## 4. Observed control/format syntax (not yet decoded in the renderer)

Counts below are from CP932-valid pointer targets in text-band strings before strict filtering, so
treat them as triage, not final frequencies.

- `@` placeholders: `@P` (~2,200), `@L` (~850), `@E`, `@I`, `@T`, `@D`, `@C`, `@F`, `@S`, `@B`,
  `@G`, `@K`, `@N`, and lowercase `@c`, `@d`, `@e`, `@i`, `@t`, `@m`, `@o`. Some clearly stand for
  names/items/locations (e.g. `@Bさん！`, `@Iを渡しますか？`); others likely wait/page/voice/portrait
  controls (`@P`, `@L`, `@K`, `@S` are candidates). Must be resolved by tracing the dialogue
  renderer; do not guess argument counts.
- `%` formats: `%k` (~440, candidate page wait), `%l` (~320), `%s` (~25), `%d`/`%Nd` with widths
  (`%2d`, `%3d`, `%4d`, `%5d`, `%6d`, `%7d`), `%0t` (55), `%h` (387, compact/half-width mode?).
  `%h` and compact-mode raw text appear in status/battle/menu strings.
- Compact strings can contain ASCII-looking format bytes that expand through the ASCII table to
  full-width forms (`％ｓ`, `＠ｉ`); the engine's formatter may recognize both forms. Must be traced.
- No other C0 control byte has been confirmed in real full text; `0x12` is confirmed in compact.

## 5. Open questions for the rest of Phase 1

1. Exact list of pointer tables and consumers: which tables are walked by code, which slots point to
   shared string starts, which targets are unreferenced/inline/fixed-length (item names, names,
   default names, save data, etc.).
2. Decode renderer routines: large dialogue renderer, compact/menu renderer, numeric formatter,
   "%" expansion, "@" substitution, page waits, text speed, name entry. Record routine addresses and
   calling conventions.
3. Reconcile our 9,667-target inventory with the Korean 10,172-binding baseline and classify every
   candidate as text/UI/data/false positive.
4. Find strings with no pointer (code immediates, base+offset, embedded buffers) via marker build /
   runtime logging; find pre-rendered tile text via the graphics survey.

## 6. Tools added so far

- `tools/game_text.py` - decoders + roundtrip-unit-testable helpers (`decode_full`, `decode_compact`,
  `decode_any`).
- `tools/inventory.py` - candidate pointer/text scan -> `work/re/pointer_candidates.tsv`.
- `tests/test_game_text.py`, `tests/test_inventory.py` - known-string and population checks.
