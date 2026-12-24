; Variable-width names and lists in the 8x8 tile layer. Called from the loop head of the game's compact renderer
; (0x08001ADE); draws what it can and hands every other character back. Placed by tools/names.py, which supplies
; NARROW (95 x 8 row bytes, bit 0 leftmost), NARROW_WIDTHS (with the gap) and KANA (128 x 8 row bytes).
;
; The screen holds tile numbers, so a run of letters is composed into tiles of its own. They live where the font keeps
; its kana (tiles 0x71-0xEF): an equal tile is reused, otherwise one the tilemap no longer shows is overwritten. Kana
; themselves (Japanese player names) are drawn the same way.

.equ GAME_WRAP, 0x08001A81
.equ GAME_MARK_1, 0x08001C69
.equ GAME_MARK_2, 0x08001CE1
.equ TILEMAP, 0x03000058        ; 20 rows of 32 entries
.equ TILEMAP_END, 0x03000558
.equ TILE_BASE, 0x03000054
.equ FONT_VRAM, 0x03000050
.equ PAPER, 0x0300145A
.equ LAST_TILE, 0x0300145F      ; where the search for a free tile starts (alignment gap, see vwf.s)
.equ FIRST, 0x71
.equ COUNT, 127
.equ FONT_CACHE, 0xE20            ; FIRST * 32

; Frame: +0 used-tile bits (16), +16 rows (8 halfwords: this tile and the next), +32 tile (8 words), +64 pen,
;        +68 start cell, +72 used bits are valid, +76 string end of the run, +80 pushed r4-r7 r8 r9 lr, then the caller's.
.equ ROWS, 16
.equ TILE, 32
.equ PEN, 64
.equ START, 68
.equ VALID, 72
.equ RUN_END, 76
.equ CALLER, 104                ; the game's own text pointer: its [sp]

; In: r2 text, r5 window, r6 palette, r7 kana mode. Out: r2 text, r4 character, flags from cmp r4, #10.
draw_names:
    push {r5-r7, lr}
    mov r4, r8
    mov r5, r9
    push {r4, r5}
    sub sp, #80
    ldr r5, [sp, #80 + 8]
    movs r4, r2
    movs r0, #0
    str r0, [sp, #VALID]
again:
    ldrb r0, [r4]
    cmp r0, #0
    beq at_end
    cmp r0, #0x21
    bcc give_back
    cmp r0, #0x7E
    bls letters
    cmp r0, #0xA1
    bcc give_back
    cmp r0, #0xDD
    bhi give_back
    bl kana
    b again
letters:                        ; between %h and %h letters keep one cell each: the name-entry grid
    ldr r0, [sp, #80 + 16]
    cmp r0, #0
    bne give_back
    ldrb r0, [r4, #1]           ; a letter by itself is one typed into the name box: same font as the grid
    cmp r0, #0
    beq give_back
    bl measure
    cmp r0, #0
    beq give_back
    bl run
    b again
at_end:                         ; let the game step onto the terminator
    str r4, [sp, #CALLER]
    movs r2, r4
    subs r4, r4, #1
    str r4, [sp, #CALLER]
    movs r4, #1
    b leave
give_back:
    str r4, [sp, #CALLER]
    movs r2, r4
    ldrb r4, [r4]
leave:
    add sp, #80
    pop {r0, r1}
    mov r8, r0
    mov r9, r1
    pop {r5-r7}
    pop {r0}
    cmp r4, #10
    bx r0

; Is there a run of words at r4 to draw here? It ends at a control, at kana, at two spaces and before a word without a
; letter. r0: whether it has a lowercase letter; RUN_END is set.
measure:
    push {r5, lr}
    movs r1, r4
    movs r5, #0
measure_next:
    ldrb r0, [r1]
    cmp r0, #0x20
    beq measure_space
    bcc measure_end
    cmp r0, #0x7E
    bhi measure_end
    cmp r0, #0x61
    bcc measure_step
    cmp r0, #0x7A
    bhi measure_step
    movs r5, #1
measure_step:
    adds r1, #1
    b measure_next
measure_space:
    movs r2, r1
measure_word:                   ; the word after the space
    adds r2, #1
    ldrb r0, [r2]
    cmp r0, #0x21
    bcc measure_end
    cmp r0, #0x7E
    bhi measure_end
    movs r3, #0x20
    orrs r0, r3
    subs r0, #0x61
    cmp r0, #25
    bhi measure_word
    adds r1, #1
    b measure_next
measure_end:
    str r1, [sp, #8 + RUN_END]
    movs r0, r5
    pop {r5}
    pop {r1}
    bx r1

; Draw the run from r4 to RUN_END and move the cursor past it.
run:
    push {lr}
    movs r0, r5
    ldr r3, =GAME_WRAP
    bl call
    bl clear_rows
    movs r0, #0
    str r0, [sp, #4 + PEN]
    ldrb r0, [r5, #4]
    str r0, [sp, #4 + START]
    mov r9, r4
run_next:
    ldr r0, [sp, #4 + RUN_END]
    cmp r4, r0
    bcs run_flush
    ldrb r0, [r4]
    cmp r0, #0x20
    bne run_letter
    bl word_fits
    cmp r0, #0
    bne run_space
    bl flush                    ; the next word starts a new line
    bl clear_rows
    movs r0, #0
    str r0, [sp, #4 + PEN]
    ldrb r0, [r5, #2]
    strb r0, [r5, #4]
    movs r0, r5
    ldr r3, =GAME_WRAP
    bl call
    ldrb r0, [r5, #4]
    str r0, [sp, #4 + START]
    adds r4, #1
    mov r9, r4
    b run_next
run_space:
    movs r0, #0
run_letter:
    cmp r0, #0
    beq run_glyph
    subs r0, #0x20
run_glyph:
    movs r7, r0
    lsls r0, r0, #3
    ldr r1, =NARROW
    adds r0, r0, r1
    bl merge
    ldr r0, =NARROW_WIDTHS
    ldrb r0, [r0, r7]
    ldr r1, [sp, #4 + PEN]
    adds r0, r0, r1
    str r0, [sp, #4 + PEN]
    adds r4, #1
    cmp r0, #8
    bcc run_next
    subs r0, #8
    str r0, [sp, #4 + PEN]
    bl flush
    bl shift_rows
    b run_next
run_flush:
    ldr r0, [sp, #4 + PEN]
    cmp r0, #1                  ; only the gap of the last letter: nothing to show
    bls run_columns
    bl flush
run_columns:                    ; before two spaces the run keeps one cell a letter, so columns stay put
    ldrb r0, [r4]
    cmp r0, #0x20
    bne run_done
    ldrb r0, [r4, #1]
    cmp r0, #0x20
    bne run_done
    mov r0, r9
    subs r0, r4, r0
    ldr r1, [sp, #4 + START]
    adds r0, r0, r1
    ldrb r1, [r5, #4]
    cmp r0, r1
    bls run_done
    strb r0, [r5, #4]
run_done:
    pop {r0}
    bx r0

; r0: whether the space at r4 and the word after it fit on this line, or the window has no other line.
word_fits:
    push {lr}
    ldr r1, [sp, #8 + PEN]
    movs r2, r4
    ldr r3, =NARROW_WIDTHS
word_add:
    ldrb r0, [r2]
    subs r0, #0x20
    ldrb r0, [r3, r0]
    adds r1, r1, r0
    adds r2, #1
    ldrb r0, [r2]
    cmp r0, #0x21
    bcc word_added
    cmp r0, #0x7E
    bls word_add
word_added:
    subs r1, #1
    ldrb r0, [r5, #4]
    lsls r0, r0, #3
    adds r1, r1, r0
    ldrb r0, [r5, #2]
    lsls r0, r0, #3
    cmp r1, r0
    bls word_yes
    ldrb r0, [r5, #3]
    ldrb r1, [r5, #1]
    subs r0, r0, r1
    ldrb r1, [r5, #6]
    cmp r1, #0
    beq word_plain
    lsrs r0, r0, #1
word_plain:
    cmp r0, #1
    bls word_yes
    movs r0, #0
    b word_answer
word_yes:
    movs r0, #1
word_answer:
    pop {r1}
    bx r1

clear_rows:
    add r1, sp, #4 + ROWS
    movs r0, #0
    str r0, [r1]
    str r0, [r1, #4]
    str r0, [r1, #8]
    str r0, [r1, #12]
    bx lr
shift_rows:
    add r1, sp, #4 + ROWS
    movs r2, #8
shift_row:
    ldrh r0, [r1]
    lsrs r0, r0, #8
    strh r0, [r1]
    adds r1, #2
    subs r2, #1
    bne shift_row
    bx lr
; OR the 8 row bytes at r0 into the rows, at the pen.
merge:
    push {r4}
    add r1, sp, #8 + ROWS
    ldr r2, [sp, #8 + PEN]
    movs r3, #8
merge_row:
    ldrb r4, [r0]
    lsls r4, r2
    push {r2}
    ldrh r2, [r1]
    orrs r4, r2
    strh r4, [r1]
    pop {r2}
    adds r0, #1
    adds r1, #2
    subs r3, #1
    bne merge_row
    pop {r4}
    bx lr

; One kana at r4, 8 pixels wide, with the game's own voicing mark.
kana:
    push {lr}
    movs r0, r5
    ldr r3, =GAME_WRAP
    bl call
    bl clear_rows
    movs r0, #0
    str r0, [sp, #4 + PEN]
    ldrb r0, [r4]
    subs r0, #0xA1
    ldr r1, [sp, #4 + 80 + 16]  ; kana mode
    cmp r1, #0
    beq kana_plain
    adds r0, #64
kana_plain:
    lsls r0, r0, #3
    ldr r1, =KANA
    adds r0, r0, r1
    bl merge
    ldrb r0, [r5, #4]
    push {r0}
    bl flush_at_4
    pop {r0}
    strb r0, [r5, #4]           ; the mark goes above this cell
    str r4, [sp, #4 + CALLER]
    ldrb r1, [r5, #6]
    ldr r3, =GAME_MARK_1
    cmp r1, #1
    beq kana_mark
    ldr r3, =GAME_MARK_2
    cmp r1, #2
    bne kana_done
kana_mark:
    movs r0, r5
    add r1, sp, #4 + CALLER
    movs r2, r6
    bl call
    ldr r4, [sp, #4 + CALLER]
kana_done:
    ldrb r0, [r5, #4]
    adds r0, #1
    strb r0, [r5, #4]
    adds r4, #1
    pop {r0}
    bx r0
flush_at_4:                     ; flush, called with one more word on the stack
    push {r4-r7, lr}
    add r7, sp, #20 + 8
    b flush_body

call:
    bx r3
.pool

; Put the finished tile (low byte of each row) at the cursor and step right. Nothing is drawn past the window.
flush:
    push {r4-r7, lr}
    add r7, sp, #20 + 4
flush_body:                     ; r7 frame
    ldrb r0, [r5, #4]
    ldrb r1, [r5, #2]
    cmp r0, r1
    bcc flush_inside
    b flush_step
flush_inside:
    ; expand to 4 bits a pixel: ink 15, else paper
    movs r0, r7
    adds r0, #ROWS
    movs r1, r7
    adds r1, #TILE
    ldr r2, =PAPER
    ldrb r2, [r2]
    movs r3, #15
    ands r2, r3
    mov r12, r2
    movs r6, #8
expand_row:
    ldrh r2, [r0]
    lsls r2, r2, #24
    movs r3, #0
    movs r4, #8
expand_pixel:
    lsls r3, r3, #4
    lsls r2, r2, #1
    bcc expand_paper
    push {r2}
    movs r2, #15
    orrs r3, r2
    pop {r2}
    b expand_step
expand_paper:
    add r3, r12
expand_step:
    subs r4, #1
    bne expand_pixel
    str r3, [r1]
    adds r0, #2
    adds r1, #4
    subs r6, #1
    bne expand_row
    ; an equal tile?
    ldr r4, =FONT_VRAM
    ldr r4, [r4]
    ldr r0, =FONT_CACHE
    adds r4, r4, r0             ; r4 first tile of the cache
    movs r6, #0
    movs r0, r7
    adds r0, #TILE
    ldr r1, [r0]
    ldr r2, [r0, #16]
    ldr r3, [r0, #24]
equal_tile:
    push {r1}
    ldr r5, [r4, #24]
    cmp r5, r3
    bne equal_no
    ldr r5, [r4, #16]
    cmp r5, r2
    bne equal_no
    ldr r5, [r4]
    cmp r5, r1
    bne equal_no
    ldr r1, [r0, #4]
    ldr r5, [r4, #4]
    cmp r5, r1
    bne equal_no
    ldr r1, [r0, #8]
    ldr r5, [r4, #8]
    cmp r5, r1
    bne equal_no
    ldr r1, [r0, #12]
    ldr r5, [r4, #12]
    cmp r5, r1
    bne equal_no
    ldr r1, [r0, #20]
    ldr r5, [r4, #20]
    cmp r5, r1
    bne equal_no
    ldr r1, [r0, #28]
    ldr r5, [r4, #28]
    cmp r5, r1
equal_no:
    pop {r1}
    beq tile_ready
    adds r4, #32
    adds r6, #1
    cmp r6, #COUNT
    bcc equal_tile
    bl free_tile
    ; copy it in
    lsls r1, r6, #5
    ldr r4, =FONT_VRAM
    ldr r4, [r4]
    ldr r0, =FONT_CACHE
    adds r4, r4, r0
    adds r4, r4, r1
    movs r0, r7
    adds r0, #TILE
    movs r2, #8
copy_word:
    ldr r1, [r0]
    str r1, [r4]
    adds r0, #4
    adds r4, #4
    subs r2, #1
    bne copy_word
tile_ready:                     ; r6 number in the cache
    lsrs r0, r6, #3
    movs r1, #7
    ands r1, r6
    movs r2, #1
    lsls r2, r1
    ldrb r1, [r7, r0]
    orrs r1, r2
    strb r1, [r7, r0]
    ldr r5, [sp, #4]
    ldr r0, [sp, #8]            ; palette
    lsls r0, r0, #12
    ldr r1, =TILE_BASE
    ldr r1, [r1]
    adds r1, r1, r6
    adds r1, #FIRST
    orrs r0, r1
    ldrb r1, [r5, #4]
    lsls r1, r1, #1
    ldrb r2, [r5, #5]
    lsls r2, r2, #6
    adds r1, r1, r2
    ldr r2, =TILEMAP
    strh r0, [r2, r1]
flush_step:
    ldr r5, [sp, #4]
    ldrb r0, [r5, #4]
    adds r0, #1
    strb r0, [r5, #4]
    pop {r4-r7}
    pop {r0}
    bx r0

; r6: a cache tile the tilemap does not show (any one if all are shown). r7 frame.
free_tile:
    push {lr}
    movs r0, r7
    adds r0, #VALID
    ldr r1, [r0]
    cmp r1, #0
    bne free_search
    movs r1, #1
    str r1, [r0]
    movs r0, #0
    str r0, [r7]
    str r0, [r7, #4]
    str r0, [r7, #8]
    str r0, [r7, #12]
    ldr r1, =TILEMAP
    ldr r2, =TILEMAP_END
    ldr r3, =TILE_BASE
    ldr r3, [r3]
    adds r3, #FIRST
used_entry:
    ldrh r0, [r1]
    lsls r0, r0, #22
    lsrs r0, r0, #22
    subs r0, r0, r3
    cmp r0, #COUNT
    bcs used_next
    lsrs r4, r0, #3
    movs r5, #7
    ands r0, r5
    movs r5, #1
    lsls r5, r0
    ldrb r0, [r7, r4]
    orrs r0, r5
    strb r0, [r7, r4]
used_next:
    adds r1, #2
    cmp r1, r2
    bcc used_entry
free_search:
    ldr r4, =LAST_TILE
    ldrb r6, [r4]
    movs r3, #COUNT
free_next:
    adds r6, #1
    cmp r6, #COUNT
    bcc free_test
    movs r6, #0
free_test:
    lsrs r0, r6, #3
    ldrb r0, [r7, r0]
    movs r1, #7
    ands r1, r6
    lsrs r0, r1
    movs r1, #1
    tst r0, r1
    beq free_found
    subs r3, #1
    bne free_next
free_found:
    strb r6, [r4]
    pop {r0}
    bx r0
.pool
