# How the story advances

Read from the clean ROM on 2026-12-23. Addresses are ROM offsets. "Seen" means that it also happened that way in the emulator.

## Outline

1. Opening: orphanage, shrine, naming, first battle, clothes. (Seen.)
2. Town tour: flags `0x471`-`0x477` and `0x47A` mark eight places visited; then the church (place 6) gives flag 1 and the
   first request (id 999, Elixir in the Gathering Grounds). (Seen.)
3. Five chapters. Each one is a run of ordinary requests followed by a story request with a boss.
4. Finishing the fifth story request leads to the final scenes and the credits.

## Chapters

- The chapter number is how many of the flags `0x20C`-`0x210` are set (`0x9C178`). Finishing a story request sets `0x1FF` + its type.
- Story requests have the types `0x0D`-`0x11`, in this order, and are given by person 2, 15, 22, 7 and 35 (`0x9C288`).
- Progress is a counter at `[0x02004000] + 2`, set back to 0 by each story request (`0x9C34C`). A finished request adds 4 + its
  difficulty, a failed one 1 + its difficulty (`0xA1DC4`).
- Percent reached (`0x9C3B4`): the counter against (45 + 3 x chapter) x percent / 100. Scenes come at fixed percents: 25, 50, 75, 100
  in chapters 0 and 1; 20, 40, 60, 80, 100 in 2 and 3; 15, 30, 45, 60, 80, 100 in 4 (flags `0x4D0`-`0x4E2`).
- So a chapter takes about 10 ordinary requests, and the whole game about 45 to 55. Which ones is chance: they are drawn from 164
  templates at `0x7F22BC` (0x4C bytes each). None of them is required by itself.

- The story requests lead to 0:10, 5:27, 2:23, 4:40 and 6:14 (dungeon:room), the final scenes to 8:0 and 8:1 (table at `0x7F2020`,
  12 bytes each: dungeon, room, ..., x at +4, y at +5). The first two were seen.
- New offers come only when a request is finished or given up. Some givers refuse until one of the two wears suitable clothes:
  template +0x48 picks a class mask at `0x7F904C` (12 bytes each; -1 asks for nothing). Talking to the giver before the goal is
  reached offers to call the request off.

## Requests

Two offers at `[0x02003FF4]`, 0x24 bytes each:

| Offset | Meaning |
|---|---|
| +0 | who gives it (index into `0x7F2164`, which gives the person) |
| +1, +2 | type, difficulty |
| +4 | template (999 is the first request) |
| +8 | place: dungeon, room, ..., tile x (+4), tile y (+5) |
| +0x0F, +0x13, +0x14 | monster, item, how many |
| +0x10 | person looked for |
| +1 | kinds: 0 beat one, 1 beat a pack, 2 find a person, 3 fetch, 4 deliver, 5 repair the pump, 6 beat the guardian, 7 learn a weak point, 8 make, 9 collect |
| +0x18 | 0 empty, 1 accepted, 2 or 3 on offer, 4 goal reached, 5 set aside |

A pack to be beaten (type 1) waits at fixed spots: the bits of +0x1C pick them from the 32 entries of the dungeon at `0x7F7180`
(8 bytes each: +0 room, +4 x, +5 y). +0x1B counts the wins; eight are enough.

People: `[0x0200314C]`, 12 bytes each; +3 is the town place (0-10), or 12 + dungeon.

## Places

- Town: struct in r0 at `0xAD70`, +4 is the place. Neighbours (up, right, down, left) at `0x2C2358`; 0 is the church home, 1 the shop, 11 the gate.
- World map: struct in r0 at `0xC020`, neighbours at `0x2C2388`; places 0-8 are the dungeons, 9 the town.
- Dungeon: `[0x02003FFC]` +0 dungeon, +1 room, +2 and +4 tile. Room records from the table each dungeon passes to `0x7CAB4`: +0x18 step
  handler, +0x1C width, +0x1D height. The handler compares the player with door rectangles (`0x7DF84`) and calls `0x7C700` (room, entry).
- Tile flags are at `0x020040D0` (bit 0 blocks); the row width comes from `0x3039E4`.
