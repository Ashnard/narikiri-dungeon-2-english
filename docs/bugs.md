# Problems found while playing

`- [ ]` is open; `- [x]` is fixed, or the game's own and left alone. Each line says where, what, and what was decided.

- [x] Name entry: typed lowercase letters were thinner than capitals and unevenly spaced ("Fi nn"). Our fault: fixed in `asm/names.s`; a letter by itself uses the font of the letter grid.
- [x] Main menu: the Gald box showed only the last digit of the amount. Our fault: "Gald" is one cell longer than ガルド, so the line wrapped. Fixed in `2c3d10`; a test checks the box.
- [x] Trade screen: the outfit's statistics wrapped and scrolled HP, TP and Attack away. Same cause; fixed in `373824`-`373854`.
