"""List and export the battle voice clips (standard library only): build/voices/*.wav and a page to write them down.

    python -X utf8 tools/voices.py

The clips are the game's own recordings: build/ is git-ignored, and they must stay out of git and out of releases.
A clip is known by the first sound number that plays it. Notes: docs/re/engine.md section 12.
"""
from __future__ import annotations

import base64
import csv
import json
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_rom  # noqa: E402

SONGS, SONG_COUNT = 0xCD9FC, 827      # {song pointer, player, player}
RATE = 8000                           # every voice clip has this rate; the other sounds do not
OUTFITS, OUTFIT_COUNT = 0x2B580C, 201  # 64 bytes: names, then from +12 {arte, level, 0, 0}
FIGHTERS = 0x3AE950                   # one record pointer an outfit; record +0x14 state handlers, +0x20 their end
ARTES, ARTE_COUNT = 0x374A38, 232     # 20 bytes: menu name, dialogue name
ARTE_LISTS = (0x2C0000, 0x300000)     # runs of {state, arte, flags}, one for each fighter that uses artes
CHARACTERS = 28                       # outfits 1-28 are Tales characters
CODE = (0x8030700, 0x8040000)         # the fighters' own state handlers
OUT = ROOT / "build/voices"


class Voices:
    def __init__(self, rom: bytes):
        self.rom = rom
        self.english = self._table(sorted((ROOT / "script/en").glob("*.tsv")), 1)
        self.japanese = self._table([ROOT / "script/source.tsv"], 3)
        self.sounds = self._sounds()          # sound number -> offset of its recording
        self.clips: dict[int, list[int]] = {}  # recording -> sound numbers
        for number, offset in self.sounds.items():
            self.clips.setdefault(offset, []).append(number)
        self._label()

    def u32(self, at: int) -> int:
        return struct.unpack_from("<I", self.rom, at)[0]

    def u16(self, at: int) -> int:
        return struct.unpack_from("<H", self.rom, at)[0]

    @staticmethod
    def _table(paths, column: int) -> dict[int, str]:
        names = {}
        for path in paths:
            for line in path.read_text(encoding="utf-8").splitlines()[1:]:
                cells = line.split("\t")
                if len(cells) > column and not line.startswith("#"):
                    names[int(cells[0].split("@")[0], 16)] = cells[column]
        return names

    def name(self, table: int, size: int, index: int, names=None) -> str:
        return (names or self.english).get(self.u32(table + size * index) & 0xFFFFFF, "?")

    def _sounds(self) -> dict[int, int]:
        """One-track songs that play a single 8 kHz recording."""
        found = {}
        for number in range(SONG_COUNT):
            song = self.u32(SONGS + 8 * number) & 0xFFFFFF
            if self.rom[song] != 1:
                continue
            voices, track = self.u32(song + 4) & 0xFFFFFF, self.u32(song + 8) & 0xFFFFFF
            head = self.rom[track:track + 80]
            at = head.find(0xBD)              # the voice command
            if at < 0:
                continue
            entry = voices + 12 * head[at + 1]
            if self.rom[entry] in (0x40, 0x80):  # a key map: the first note picks the voice
                key = next((head[i + 1] for i in range(at + 2, 78) if head[i] >= 0xCF), None)
                if key is None:
                    continue
                if self.rom[entry] == 0x40:
                    key = self.rom[(self.u32(entry + 8) & 0xFFFFFF) + key]
                entry = (self.u32(entry + 4) & 0xFFFFFF) + 12 * key
            if self.rom[entry] & 7:
                continue
            recording = self.u32(entry + 4) & 0xFFFFFF
            if recording + 16 < len(self.rom) and abs(self.u32(recording + 4) / 1024 - RATE) < 50:
                found[number] = recording
        return found

    def seconds(self, clip: int) -> float:
        return self.u32(clip + 12) / RATE

    def _literals(self, start: int, end: int) -> set[int]:
        """Sound numbers a piece of code loads into a register."""
        found = set()
        for at in range(start, end, 2):
            op, after = self.u16(at), self.u16(at + 2)
            register = op >> 8 & 7
            if op & 0xF800 == 0x4800:
                value = self.u32((at + 4 & ~3) + (op & 255) * 4)
            elif op & 0xF800 == 0x2000 and after & 0xF800 == 0 and after & 7 == register == after >> 3 & 7:
                value = (op & 255) << (after >> 6 & 31)
            else:
                continue
            if value in self.sounds:
                found.add(value)
        return found

    def _arte_lists(self) -> list[dict[int, int]]:
        lists, at = [], ARTE_LISTS[0]
        rom = self.rom
        while at < ARTE_LISTS[1]:
            count = 0
            if rom[at] >= 26 and 0 < rom[at + 1] < ARTE_COUNT:
                count = 1
                while rom[at + 4 * count] == rom[at] + count and 0 < rom[at + 4 * count + 1] < ARTE_COUNT:
                    count += 1
            if count >= 3:
                lists.append({rom[at + 4 * i]: rom[at + 4 * i + 1] for i in range(count)})
            at += 4 * max(count if count >= 3 else 1, 1)
        return lists

    def _label(self) -> None:
        """Who uses each sound, and during which arte."""
        lists = self._arte_lists()
        users: dict[int, set[tuple[int, int]]] = {}  # handler -> (outfit, arte or 0)
        for outfit in range(1, OUTFIT_COUNT):
            record = self.u32(FIGHTERS + 4 * outfit)
            if not 0x82FD000 < record < 0x8300000:
                continue
            record &= 0xFFFFFF
            known = {self.rom[OUTFITS + 64 * outfit + k] for k in range(12, 60, 4)} - {0}
            artes = max(lists, key=lambda row: len(known & set(row.values()))) if outfit <= CHARACTERS else {}
            if len(known & set(artes.values())) * 2 < len(known) or outfit == 28:  # Dymlos only borrows Stahn's artes
                artes = {}
            for word in range(13):
                value = self.u32(record + 4 * word)
                if value & 1 and CODE[0] <= value < CODE[1]:
                    users.setdefault(value & 0xFFFFFE, set()).add((outfit, 0))
            handlers = self.u32(record + 0x14) & 0xFFFFFF
            for state in range(((self.u32(record + 0x20) & 0xFFFFFF) - handlers) // 4):
                value = self.u32(handlers + 4 * state)
                if value & 1 and CODE[0] <= value < CODE[1]:
                    users.setdefault(value & 0xFFFFFE, set()).add((outfit, artes.get(state, 0)))
        self.users: dict[int, set[tuple[int, int]]] = {}
        starts = sorted(users)
        for start, end in zip(starts, starts[1:] + [CODE[1] & 0xFFFFFF]):
            for sound in self._literals(start, min(end, start + 0x800)):
                self.users.setdefault(self.sounds[sound], set()).update(users[start])
        # Each character has a block of 16 numbers up to 775: a clip no handler names belongs to the block's owner.
        for clip, numbers in self.clips.items():
            if clip not in self.users and numbers[0] < 776:
                block = numbers[0] // 16
                owners = {outfit for other, them in self.clips.items() if them[0] // 16 == block
                          for outfit, _ in self.users.get(other, ())}
                if len(owners) == 1:
                    self.users[clip] = {(owners.pop(), 0)}

    def speakers(self, clip: int) -> list[str]:
        return sorted({self.name(OUTFITS, 64, outfit) for outfit, _ in self.users.get(clip, ())})

    def artes(self, clip: int, names=None) -> list[str]:
        numbers = sorted({arte for _, arte in self.users.get(clip, ()) if arte})
        return [self.name(ARTES, 20, arte, names) for arte in numbers]

    def rows(self) -> list[dict]:
        rows = []
        for clip, numbers in self.clips.items():
            who = self.speakers(clip)
            label = "Unknown" if not who else ", ".join(who[:3]) + (f" and {len(who) - 3} more" if len(who) > 3 else "")
            rows.append({"sound": numbers[0], "who": label, "seconds": round(self.seconds(clip), 2),
                         "arte": ", ".join(self.artes(clip)), "arte_jp": "、".join(self.artes(clip, self.japanese)).replace("％ｈ", ""),
                         "offset": clip})
        return sorted(rows, key=lambda row: (row["who"] == "Unknown", row["sound"]))


def write_wave(voices: Voices, clip: int, path: Path) -> None:
    samples = voices.rom[clip + 16:clip + 16 + voices.u32(clip + 12)]
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(1)
        out.setframerate(RATE)
        out.writeframes(bytes(value ^ 0x80 for value in samples))  # signed in the ROM, unsigned in the file


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Battle voice clips</title>
<style>
:root { color-scheme: light dark; }
body { font: 16px/1.5 system-ui, sans-serif; max-width: 60rem; margin: 0 auto; padding: 1rem; }
header { position: sticky; top: 0; background: Canvas; padding: .5rem 0; border-bottom: 1px solid GrayText; z-index: 1; }
header > * { margin-right: .75rem; }
h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin: 1.5rem 0 .25rem; }
.clip { display: grid; grid-template-columns: 6.5rem 13rem 1fr auto; gap: .75rem; align-items: center; padding: .35rem 0; }
.clip small { display: block; } input[type=text] { font: inherit; padding: .3rem; width: 100%; box-sizing: border-box; }
button { font: inherit; padding: .3rem .7rem; cursor: pointer; }
@media (max-width: 40rem) { .clip { grid-template-columns: 1fr 1fr; } }
</style></head><body>
<h1>Battle voice clips</h1>
<p>Play a clip and write the Japanese you hear. Enter goes to the next clip and plays it. Tick "No words" for grunts and
sounds. The arte is what the character is using when the clip plays; the words may differ. Your work is kept in this
browser; use Save to get the file for the project.</p>
<header><button id="save">Save voices.tsv</button><label><input type="checkbox" id="todo"> Only what is left</label>
<span id="count" role="status"></span></header>
<main id="list"></main>
<script>
const clips = __CLIPS__;
const KEY = "narikiri2-voices";
let done = {};
try { done = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}
const list = document.getElementById("list"), player = new Audio();
const rows = [];
let speaker = null;
const finished = c => { const d = done[c.sound]; return !!d && (!!d.jp || !!d.none); };
function store() { try { localStorage.setItem(KEY, JSON.stringify(done)); } catch (e) {} count(); }
function count() {
  document.getElementById("count").textContent = clips.filter(finished).length + " of " + clips.length + " done";
}
function play(c) { player.src = "data:audio/wav;base64," + c.wave; player.play(); }
function filter() {
  const only = document.getElementById("todo").checked;
  rows.forEach(r => r.row.hidden = only && finished(r.clip));
  rows.forEach(r => r.row.style.display = r.row.hidden ? "none" : "");
}
clips.forEach((c, i) => {
  if (c.who !== speaker) {
    speaker = c.who; const h = document.createElement("h2"); h.textContent = speaker; list.append(h);
  }
  const row = document.createElement("div"); row.className = "clip";
  const button = document.createElement("button"); button.textContent = "Play " + c.sound; button.onclick = () => play(c);
  const hint = document.createElement("div"); hint.textContent = c.arte || "No arte known";
  const small = document.createElement("small"); small.textContent = (c.arte_jp ? c.arte_jp + ", " : "") + c.seconds + " s";
  hint.append(small);
  const text = document.createElement("input"); text.type = "text"; text.lang = "ja";
  text.setAttribute("aria-label", "Japanese heard in clip " + c.sound); text.value = (done[c.sound] || {}).jp || "";
  const label = document.createElement("label"), none = document.createElement("input"); none.type = "checkbox";
  none.checked = !!(done[c.sound] || {}).none; label.append(none, " No words");
  const keep = () => { done[c.sound] = { jp: text.value.trim(), none: none.checked }; store(); };
  text.oninput = keep; none.onchange = keep;
  text.onkeydown = e => {
    if (e.key !== "Enter" || e.isComposing) return;
    const next = rows.slice(i + 1).find(r => !r.row.hidden);
    if (next) { next.text.focus(); play(next.clip); }
  };
  row.append(button, hint, text, label); list.append(row); rows.push({ row, text, clip: c });
});
document.getElementById("todo").onchange = filter;
document.getElementById("save").onclick = () => {
  const lines = ["sound\\twho\\tarte\\tseconds\\tjapanese\\tenglish"];
  clips.forEach(c => { const d = done[c.sound] || {};
    lines.push([c.sound, c.who, c.arte, c.seconds, d.none ? "-" : (d.jp || "").replace(/\\s+/g, " "), ""].join("\\t")); });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([lines.join("\\n") + "\\n"], { type: "text/tab-separated-values" }));
  link.download = "voices.tsv"; link.click();
};
count();
</script></body></html>
"""


def main() -> None:
    check_rom.check()
    voices = Voices((ROOT / "rom/narikiri2.gba").read_bytes())
    rows = voices.rows()
    OUT.mkdir(parents=True, exist_ok=True)
    for row in rows:
        write_wave(voices, row["offset"], OUT / f"voice_{row['sound']}.wav")
    with open(OUT / "clips.tsv", "w", encoding="utf-8", newline="") as file:
        table = csv.writer(file, delimiter="\t", lineterminator="\n")
        table.writerow(["sound", "who", "arte", "arte_jp", "seconds"])
        table.writerows([row[key] for key in ("sound", "who", "arte", "arte_jp", "seconds")] for row in rows)
    for row in rows:  # inside the page, so that it works wherever it is opened
        row["wave"] = base64.b64encode((OUT / f"voice_{row['sound']}.wav").read_bytes()).decode("ascii")
    data = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    (OUT / "index.html").write_text(PAGE.replace("__CLIPS__", data), encoding="utf-8")
    known = sum(row["who"] != "Unknown" for row in rows)
    print(f"{len(rows)} clips ({known} with a speaker, {sum(bool(row['arte']) for row in rows)} with an arte) -> {OUT}")


if __name__ == "__main__":
    main()
