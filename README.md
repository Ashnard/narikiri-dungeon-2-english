# Tales of the World: Narikiri Dungeon 2 - English translation

An unofficial English translation patch for **Tales of the World: Narikiri Dungeon 2** (Game Boy Advance, Namco, 2002).

- The whole script is in English: story, town and dungeon talk, requests, menus, items, artes and monsters.
- The title screen, menus, place names and battle labels are redrawn in English.
- Dialogue uses a proportional font, and names are entered on a Latin keyboard.
- Gameplay, ROM size and saves work as in the original. The staff roll is unchanged.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Title screen](docs/screenshots/01_title.png) | ![World map scene](docs/screenshots/02_story.png) | ![Town map](docs/screenshots/03_town.png) |
| ![Church](docs/screenshots/04_dialogue.png) | ![Hunter's Woods](docs/screenshots/05_dungeon.png) | ![Battle](docs/screenshots/06_battle.png) |
| ![Main menu](docs/screenshots/07_menu.png) | ![Artes](docs/screenshots/08_artes.png) | ![Clothing](docs/screenshots/09_clothing.png) |

## How to patch

You need your own clean dump of the Japanese game. This project does not provide the game.

1. Get `narikiri2_en.bps` from this repository's Releases page, or [build it yourself](#building-from-source).
2. Check that your dump is the right one:

   | | |
   |---|---|
   | Game code | `AN9J` |
   | Size | 8,388,608 bytes |
   | CRC32 | `231B9FCA` |
   | SHA-1 | `2FEB4CFF9485C68758C1FAC847C6EB907E747A01` |

3. Apply the patch with either tool:
   - **In a browser:** open [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/), choose your dump as the ROM file and
     `narikiri2_en.bps` as the patch file, then select *Apply patch*.
   - **On Windows, Linux or macOS:** open [Floating IPS](https://github.com/Alcaro/Flips), select *Apply Patch*, then choose the
     patch and your dump.
4. Play the new `.gba` file in an emulator or on a flash cartridge.

If the patcher reports a wrong checksum, the dump is a different version or has already been patched.

**Saves:** in-game saves from the Japanese version load, but names already stored in them stay in Japanese. Start a new game to
have everything in English. Do not load savestates made with the Japanese version.

## Optional patch with conveniences

`narikiri2_en_qol.bps` is the same translation with three additions. Apply it to the clean Japanese dump **instead of**
`narikiri2_en.bps`, not on top of it. Saves work with both.

- **Running by default:** in dungeons the party runs, and holding B walks. The original does the opposite. As in the original,
  battles met while running can begin with a surprise attack, so walk when you want to be careful.
- **Quick text:** hold R to show text at once and turn pages. It stops at choices.
- **Trading without a cable:** choose Trade on the title screen, then Connect. If no other console is found, you can trade an
  outfit for its counterpart at the same level, for example a boy's Swordsman for the girl's. The outfit you get is new: its
  statistics are the basic ones for that level. Trade appears only while no suspended game is waiting.

## Known limits

- Trading over a link cable has not been tested, and the game has not been played from start to finish in one go.
- Found a problem? Please open an issue with a screenshot.

## Building from source

Needs Python 3.12 or newer, no packages. Put the clean dump at `rom/narikiri2.gba`, then run:

```sh
python -X utf8 tools/check.py    # checks the dump and runs the tests
python -X utf8 tools/build.py    # writes build/narikiri2_en and build/narikiri2_en_qol, each as .gba and .bps
```

The English text is in `script/en/`, names and terms are in `glossary.md`, and technical notes are in `docs/re/`.

## Credits

- **Translation and hacking:** [Ashnard](https://github.com/Ashnard)
- **Technical reference:** the public ROM notes of GimoXagros's Korean Narikiri Dungeon 2 project. None of its text, code or fonts
  is used.
- **Fonts:** RetroSans and PixelSans by [SpicyGame Studios](https://spicygame.itch.io/fonts) (CC0)
- **Original game:** Alfa System and Namco

The tools and the English text are under the [MIT licence](LICENSE). The game, its characters and its original text belong to
their owners. This is a fan project with no connection to Bandai Namco. Please do not share patched ROMs.
