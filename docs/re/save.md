# Save / EEPROM facts for QA

Status: Phase 1E, 2026-12-14. From the public Korean ND2 reverse-engineering notes, with the listed
bytes spot-checked in our dump. These facts guide cold-boot/save QA and forbidden-write ranges.

- **Save type:** `EEPROM_V122` string at `0x3741D8` (unique); descriptor at `0x3741F0`: u32 `0x2000`
  (**8 KiB** logical save), u16 block count `0x0400`, address bits byte `0x0E` at `0x3741F8`.
  Keep EEPROM code and descriptor untouched.
- **Save signature:** pointer literal at ROM `0xA1E4` points to `0x082BF4C8` (`"NARIKIRI"` at file
  `0x2BF4C8`), copied by CpuSet wrapper `0x080A6024` (literal load at `0x0800A1CC`/`0x0800A1D2`).
  Do not move or realign this string: copying unaligned words changes the pattern the cold-boot
  loader accepts.
- **Physical save layout:** first 8 bytes of a valid physical save read `IRIKIRAN` (byte-reversed
  `NARIKIRI` due to EEPROM word order). A VBA-M 32 KiB SRAM file wraps the 8 KiB save plus `0xFF`
  padding. Mesen `.sav` handling and endianness must be tested separately; never assume a file from
  another emulator loads unchanged.
- **Clean-build stance:** no save-format changes, no soft-reset hacks, no boot notice, no save repair
  needed (the Korean v0.5 repair applied only to a derivative FFR SRAM base). Saves created by the
  clean Japanese game or by our build should load across each other as long as EEPROM code, save
  signature and data layout stay intact.
- **QA scenarios for later phases:** cold boot with no save; new game -> save -> power cycle ->
  Continue; suspend save -> resume -> confirm suspend is consumed; a 32 KiB VBA-M-style padded copy;
  corrupt signature/body handling (should match original game behavior, not crash differently).
  Use fresh copies of saves; never commit `.sav`, `.srm`, `.state` or `.mss`.
- **Reported runtime observations (unverified locally):** erased EEPROM / all-zero / wrong signature
  are treated as a new game; a bit-flipped body with a valid signature triggers the game's
  corrupt-save message and returns to title/logo without writing; suspend data is deleted after
  resume.
