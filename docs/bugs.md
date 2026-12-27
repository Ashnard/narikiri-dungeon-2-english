# Problems found while playing

`- [ ]` is open; `- [x]` is fixed, or the game's own and left alone. Each line says where, what, and what was decided.

- [x] Name entry: typed lowercase letters were thinner than capitals and unevenly spaced ("Fi nn"). Our fault: fixed in `asm/names.s`; a letter by itself uses the font of the letter grid.
- [x] Main menu: the Gald box showed only the last digit of the amount. Our fault: "Gald" is one cell longer than ガルド, so the line wrapped. Fixed in `2c3d10`; a test checks the box.
- [x] Trade screen: the outfit's statistics wrapped and scrolled HP, TP and Attack away. Same cause; fixed in `373824`-`373854`.
- [x] Menus: the hand cursor covered the corner of a few green labels (Change, Remove, Clothing, the Config list, "Roots etc."). Our fault: longer words than the Japanese. Moved 1 to 4 pixels in `graphics/labels.tsv`.
- [x] Trade, Quest and Equip screens: numbers and labels were out of line. Fixed in `373824`-`373854`, `2c4324` and `2c3df0`; a test checks the trade box.
- [x] Lines with a monster's name: "so much Grizzly" and the like read wrongly. Now "so many", which suits any name. "This Dance Shoes" is fixed in one line; "this" before an item with a plural name can still appear in others, because the game cannot adjust it.
- [x] Element icons: a few pixels of the kanji were left at the rim. Fixed in `medal_labels`; all nine icons checked.
- [x] Optional patch: the Yes and No balloons of the trade without a cable half covered "Connect". They now stand to its right.
- [x] The green tabs "Change", "Remove" and "Clothing" stand 2 pixels right of centre: centred, the hand cursor covers their first letter; moved 4 pixels, they looked crooked.
- [x] Button hints made of several pieces ("LR: Info", "Arte Setup", "SELECT: Auto ON/OFF"...) stood 6 to 16 pixels left of centre, because the English is shorter. All nine now share the centre of the Japanese (`HINT_LAYOUTS`).
- [x] Magic Lens enemy info: the element icons shared a line with the labels, so the Fire icon touched the "t" in "Resist". The battle font atlas tiles BB-C2 now use the small-font icons with a blank bottom row, and the labels sit one line above their icons; a test checks the gap.
- [x] Visual review dialogue fixes (7 lines): "dress up like that" (315ca0), "there are hamburgers" (3494b8), "Hweel" spelling (33a978), "No, no!" instead of French "Non, non!" (31e8e4, 31f11c), "tradespeople" (325c7c) and "How rude I was to such an illustrious knight" (32a448).
- [x] Visual review page-break fixes (6 lines): rewrapped or shortened dialogue that ended on a stub last line under six characters (314a6c, 314f0c, 315b8c, 31f040, 325844, 325a60).
