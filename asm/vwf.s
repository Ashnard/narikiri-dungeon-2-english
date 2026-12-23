; Variable-width text for the full-size renderer (replaces 0x080015B8 and the cursor setter 0x08001710).
; Thumb, assembled by tools/thumb.py; tools/vwf.py places it and supplies ADVANCE, GLYPHS, SPACE and DIGIT.
;
; Printable ASCII is drawn with its own advance. Every other glyph keeps the original 12-pixel step, and at a
; 12-pixel boundary the original drawing routine still runs, so Japanese text without ASCII is unchanged.
; Words wrap whole. Spaces that pad a number are as wide as a digit, so right-aligned numbers stay aligned.
;
; The game keeps the cursor in cells. The pen may stand short of that cell: FRACTION remembers by how many pixels,
; and for which cell and row, so a second call can continue the line and a moved cursor cancels it.

.equ WINDOW, 0x03000040     ; +0 left, +2 right, +3 bottom, +4 cell, +5 row, +7..9 prompt, +10 delay
.equ FRACTION, 0x0300145C   ; +0 pixels short, +1 cell, +2 row (alignment gap before the text buffer)
.equ DIRTY, 0x03001458
.equ PAPER, 0x0300145A
.equ PIXELS, 0x03000558     ; 30 tiles a row, 4 bits a pixel
.equ GAME_CLEAR, 0x0800105D
.equ GAME_DRAW, 0x080014E1
.equ GAME_WRAP, 0x0800152D
.equ GAME_DELAY, 0x08001569
.equ GAME_PROMPT, 0x080023B9
.equ GAME_CODE, 0x080050AD

; r4 text, r5 window, r6 kana mode, r7 pen x in pixels, r8 right edge, r9 previous character
draw_text:
    push {r4-r7, lr}
    mov r7, r9
    mov r6, r8
    push {r6, r7}
    sub sp, #8
    movs r4, r0
    movs r6, #0
    ldr r5, =WINDOW
    ldrb r0, [r5, #10]
    str r0, [sp, #4]
    ldrb r0, [r4]
    cmp r0, #0
    beq leave
    bl load_pen
    movs r0, #0
    mov r9, r0
next:
    ldrb r2, [r4]
    cmp r2, #0
    beq finish
    movs r0, #2                 ; the window can change while a prompt waits
    ldrsb r0, [r5, r0]
    movs r1, #12
    muls r0, r1
    mov r8, r0
    cmp r2, #0x20
    bhi visible
    beq space
    cmp r2, #0x0A
    beq newline
    cmp r2, #0x10
    beq clear
    cmp r2, #0x11
    beq prompt
    cmp r2, #0x12
    beq mode
    cmp r2, #0x15
    beq speed
    b single
finish:
    bl store_pen
leave:
    add sp, #8
    pop {r3, r4}
    mov r8, r3
    mov r9, r4
    pop {r4-r7}
    pop {r0}
    bx r0

newline:
    bl break_line
    b done_one
clear:
    ldr r3, =GAME_CLEAR
    bl call_r3
    bl whole_cell
    b done_one
prompt:
    bl store_pen
    movs r1, #8
    ldrsb r1, [r5, r1]
    movs r0, #9
    ldrsb r0, [r5, r0]
    lsls r0, r0, #1
    adds r1, r1, r0
    subs r1, #1
    movs r2, #7
    ldrsb r2, [r5, r2]
    movs r0, #0x1C
    ldr r3, =GAME_PROMPT
    bl call_r3
    bl load_pen
    b done_one
speed:
    adds r4, #1
    ldrb r0, [r4]
    str r0, [sp, #4]
    b done_one
mode:
    movs r0, #1
    subs r6, r0, r6
done_one:
    movs r0, #0
    mov r9, r0
    b advance_one

visible:
    cmp r2, #0x7E
    bls letter
    movs r0, r2
    subs r0, #0x80
    cmp r0, #0x1F
    bls double
    cmp r2, #0xDF
    bhi double
single:                         ; half-width kana and the rest: the game picks the glyph
    movs r0, #12
    bl fit
    movs r0, r4
    movs r1, r6
    ldr r3, =GAME_CODE
    bl call_r3
    lsls r0, r0, #16
    lsrs r0, r0, #16
    beq single_done             ; a mark already merged into the previous kana
    lsrs r2, r0, #8
    lsls r1, r0, #24
    lsrs r1, r1, #24
    bl draw_wide
single_done:
    movs r0, #0x80
    mov r9, r0
    b advance_one
double:
    movs r0, #12
    bl fit
    ldrb r1, [r4]
    ldrb r2, [r4, #1]
    bl draw_wide
    adds r4, #1
    movs r0, #0x80
    mov r9, r0
    b advance_one

space:
    movs r1, r4                 ; look past the run of spaces
space_scan:
    adds r1, #1
    ldrb r0, [r1]
    cmp r0, #0x20
    beq space_scan
    movs r3, #SPACE
    subs r0, #0x30
    cmp r0, #9
    bhi space_ready
    subs r1, r1, r4
    cmp r1, #1
    bhi space_padding
    mov r0, r9                  ; one space after visible ASCII is a word gap, but "TP: 5" is a padded number
    cmp r0, #0x3A
    beq space_padding
    subs r0, #0x21
    cmp r0, #0x5D
    bls space_ready
space_padding:
    movs r3, #DIGIT
space_ready:
    movs r0, r7
    adds r0, r0, r3
    cmp r0, r8
    bls space_draw
    mov r7, r8                  ; no room: swallow it and let the next word wrap
    b remember
space_draw:
    movs r1, r3
    movs r0, #0
    b draw_ascii

letter:
    mov r0, r9
    subs r0, #0x21
    cmp r0, #0x5D
    bls letter_fits             ; inside a word
    movs r1, r4
    movs r3, #0
    ldr r2, =ADVANCE
word_scan:
    ldrb r0, [r1]
    subs r0, #0x20
    beq word_end
    cmp r0, #0x5E
    bhi word_end
    ldrb r0, [r2, r0]
    adds r3, r3, r0
    adds r1, #1
    b word_scan
word_end:
    subs r3, #1                 ; the last letter's gap may hang over the edge
    adds r0, r7, r3
    cmp r0, r8
    bls letter_fits
    movs r0, #0
    ldrsb r0, [r5, r0]
    movs r1, #12
    muls r0, r1
    adds r0, r0, r3
    cmp r0, r8
    bhi letter_fits             ; longer than a whole line: break inside it
    bl break_line
letter_fits:
    ldrb r0, [r4]
    subs r0, #0x20
    ldr r1, =ADVANCE
    ldrb r1, [r1, r0]
    push {r0, r1}
    subs r0, r1, #1
    bl fit
    pop {r0, r1}
draw_ascii:                     ; r0 glyph number, r1 advance
    push {r1}
    lsls r0, r0, #5
    ldr r2, =GLYPHS
    adds r0, r0, r2
    bl blit
    pop {r1}
    adds r7, r7, r1
    cmp r7, r8
    bls drawn
    mov r7, r8
drawn:
    bl wait
remember:
    ldrb r0, [r4]
    mov r9, r0
advance_one:
    adds r4, #1
    ldr r0, =DIRTY
    movs r1, #1
    strb r1, [r0]
    b next
.pool

; Start a new line if r0 more pixels do not fit.
fit:
    adds r0, r0, r7
    cmp r0, r8
    bhi break_line
    bx lr
; The game's own line break, scrolling included.
break_line:
    push {lr}
    ldrb r0, [r5, #2]
    strb r0, [r5, #4]
    ldr r3, =GAME_WRAP
    bl call_r3
    bl whole_cell
    pop {r0}
    bx r0
whole_cell:
    movs r7, #4
    ldrsb r7, [r5, r7]
    movs r0, #12
    muls r7, r0
    bx lr
call_r3:
    bx r3
wait:
    push {lr}
    add r0, sp, #8
    ldr r3, =GAME_DELAY
    bl call_r3
    pop {r0}
    bx r0

; Glyph with code bytes r1 r2, 12 pixels wide.
draw_wide:
    push {lr}
    cmp r1, #0x87
    bhi wide_high
    subs r1, #0x81
    b wide_index
wide_high:
    subs r1, #0x85
wide_index:
    lsls r0, r1, #1
    adds r0, r0, r1
    lsls r0, r0, #6
    adds r2, r2, r0
    subs r2, #0x40
    movs r0, r7                 ; cell = pen / 12, remainder in r0
    movs r1, #0
wide_divide:
    cmp r0, #12
    bcc wide_divided
    subs r0, #12
    adds r1, #1
    b wide_divide
wide_divided:
    cmp r0, #0
    bne wide_between
    movs r0, r1
    movs r1, #5
    ldrsb r1, [r5, r1]
    ldr r3, =GAME_DRAW
    bl call_r3
    b wide_drawn
wide_between:
    lsls r0, r2, #5
    ldr r1, =0x080AC3F4
    adds r0, r0, r1
    movs r1, #12
    bl blit
wide_drawn:
    adds r7, #12
    add r0, sp, #8
    ldr r3, =GAME_DELAY
    bl call_r3
    pop {r0}
    bx r0

store_pen:                      ; cell = pen / 12 rounded up
    movs r1, #0
    movs r0, #0
store_step:
    cmp r0, r7
    bcs store_ready
    adds r0, #12
    adds r1, #1
    b store_step
store_ready:
    subs r0, r0, r7
    ldr r2, =FRACTION
    strb r1, [r5, #4]
    strb r0, [r2]
    strb r1, [r2, #1]
    ldrb r0, [r5, #5]
    strb r0, [r2, #2]
    bx lr
load_pen:
    push {lr}
    bl whole_cell
    ldr r2, =FRACTION
    ldrb r0, [r5, #4]
    ldrb r1, [r2, #1]
    cmp r0, r1
    bne load_done
    ldrb r0, [r5, #5]
    ldrb r1, [r2, #2]
    cmp r0, r1
    bne load_done
    ldrb r0, [r2]
    subs r7, r7, r0
load_done:
    pop {r0}
    bx r0
.pool

; Draw r1 columns of the 16-row glyph at r0 (halfword rows, bit 0 leftmost) with the pen at r7.
; r0 row bits, r1 pixels, r2 mask, r3 paper, r4 address, r5 columns left, r6 glyph, r7 rows left
blit:
    push {r4-r7, lr}
    mov r4, r8
    mov r5, r9
    mov r6, r10
    push {r4-r6}
    movs r6, r0
    mov r8, r1
    ldr r2, =WINDOW
    movs r0, #5
    ldrsb r0, [r2, r0]
    lsls r1, r0, #4             ; a text row is 60 tiles: 0x780 bytes
    subs r0, r1, r0
    lsls r0, r0, #7
    ldr r4, =PIXELS
    adds r4, r4, r0
    lsrs r0, r7, #3
    lsls r0, r0, #5
    adds r4, r4, r0
    movs r0, #7
    ands r0, r7
    lsls r0, r0, #2
    movs r1, #0xF
    lsls r1, r0
    mov r9, r1
    ldr r1, =PAPER
    ldrb r1, [r1]
    movs r2, #0xF
    ands r1, r2
    mov r10, r1
    lsls r1, r0
    mov r12, r1
    movs r7, #16
blit_row:
    push {r4}
    ldrh r0, [r6]
    adds r6, #2
    ldr r1, [r4]
    mov r2, r9
    mov r3, r12
    mov r5, r8
blit_pixel:
    bics r1, r2
    lsrs r0, r0, #1
    bcc blit_paper
    orrs r1, r2
    b blit_step
blit_paper:
    orrs r1, r3
blit_step:
    subs r5, #1
    beq blit_row_done
    lsls r3, r3, #4
    lsls r2, r2, #4
    bne blit_pixel
    str r1, [r4]
    adds r4, #32
    ldr r1, [r4]
    movs r2, #0xF
    mov r3, r10
    b blit_pixel
blit_row_done:
    str r1, [r4]
    pop {r4}
    adds r4, #4
    subs r7, #1
    beq blit_done
    cmp r7, #8
    bne blit_row
    movs r0, #0x3A              ; the lower tiles are one tile row (0x3C0) down, less the 32 bytes just crossed
    lsls r0, r0, #4
    adds r4, r4, r0
    b blit_row
blit_done:
    pop {r4-r6}
    mov r8, r4
    mov r9, r5
    mov r10, r6
    pop {r4-r7}
    pop {r0}
    bx r0
.pool

; Replacement for 0x08001710: move the cursor to cell r0, row r1 of the window.
set_cursor:
    ldr r3, =WINDOW
    ldrb r2, [r3]
    adds r2, r2, r0
    strb r2, [r3, #4]
    ldrb r0, [r3, #1]
    adds r0, r0, r1
    strb r0, [r3, #5]
    ldr r3, =FRACTION
    movs r0, #0
    strb r0, [r3]
    bx lr
.pool
