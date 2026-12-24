; Subtitles for the voice clips in battle. Placed by tools/subtitles.py, which supplies RECORDS.
;
; The battle shows arte names with the dialogue font: the first text line of the shared pixel buffer, on rows 1-2 of the
; text layer. A subtitle uses the second line of that buffer, which a banner leaves empty, and shows it on rows 3-4, or on
; rows 15-16 when the results fill the top. If a window with two lines of text is open, it wins and there is no subtitle.
;
; What is on screen is remembered in columns 30-31 of the layer's own map (rows 3 and 4), which are outside the picture:
; whatever clears the layer for another screen also ends the subtitle.

.equ MAP, 0x03000058            ; the layer's map in RAM: 20 rows of 32 halfwords
.equ HIGH, 0x03000118           ; row 3, under an arte name
.equ LOW, 0x03000418            ; row 15, between the party and a skill's name on the results screen
.equ STATUS, 0x03000498         ; row 17, column 0: a letter of the small font while HP and TP are shown
.equ CURRENT, 0x03000154        ; row 3, column 30: the record shown, or any other value for none
.equ TIMER, 0x03000194          ; row 4, column 30: frames left; column 31: 1 once drawn
.equ LINE, 0x03000CD8           ; second text line of the pixel buffer, 0x780 bytes
.equ WINDOW, 0x03000040
.equ FRACTION, 0x0300145C
.equ PAPER, 0x0300145A
.equ DIRTY, 0x03001458          ; +0 pixels, +1 map
.equ GAME_FILL, 0x080A6025      ; r0 value, r1 destination, r2 words and mode
.equ GAME_DRAW_TEXT, 0x080015B9
.equ GAME_UPLOAD, 0x08001EF9
.equ GAME_SONGS, 0x080CD9A8
.equ BLANK, 0xF000
.equ BLACK, 0x77777777         ; colour 7 of the text palette

; A sound starts: r0 number. Replaces lsls r0, r0, #16 and ldr r2, =GAME_SONGS; every other register is kept.
sound:
    push {r1, r4, r5}
    lsls r0, r0, #16
    lsrs r1, r0, #16
    ldr r2, =RECORDS            ; {sound, text offset, width, frames}, ends with sound 0
sound_next:
    ldrh r4, [r2]
    cmp r4, #0
    beq sound_done
    cmp r4, r1
    beq sound_found
    adds r2, #6
    b sound_next
sound_found:
    ldr r4, =CURRENT
    str r2, [r4]
    ldrb r5, [r2, #5]
    ldr r4, =TIMER
    str r5, [r4]                ; not drawn yet
sound_done:
    pop {r1, r4, r5}
    ldr r2, =GAME_SONGS
    bx lr

; Once a frame, before the layer is sent to video memory.
frame:
    push {r4, lr}
    ldr r4, =CURRENT
    ldr r4, [r4]
    lsrs r0, r4, #24
    cmp r0, #8
    bne upload
    ldr r1, =TIMER
    ldrh r0, [r1]
    cmp r0, #0
    beq expire
    subs r0, #1
    strh r0, [r1]
    ldrh r0, [r1, #2]
    cmp r0, #0
    beq show
    ldr r0, =LINE               ; the bar's corner is always black, unless something cleared the buffer
    ldr r0, [r0]
    ldr r1, =BLACK
    cmp r0, r1
    beq upload
show:
    bl hide
    bl taken
    bne expire
    movs r0, r4
    bl draw
    b upload
expire:
    bl hide
    ldr r0, =CURRENT
    movs r1, #0
    str r1, [r0]
upload:
    ldr r3, =GAME_UPLOAD
    bl call_r3
    pop {r4}
    pop {r0}
    bx r0
call_r3:
    bx r3
.pool

; Take the subtitle off the map, leaving any cell that shows something else.
hide:
    push {lr}
    ldr r0, =HIGH
    bl hide_line
    ldr r0, =LOW
    bl hide_line
    pop {r0}
    bx r0
hide_line:
    push {r4, r5, lr}
    movs r1, #60
    ldr r5, =BLANK
hide_row:
    movs r2, #0
hide_cell:
    ldrh r3, [r0, r2]
    ldr r4, =0xC13C
    subs r3, r3, r4
    cmp r3, #60
    bcs hide_next
    strh r5, [r0, r2]
hide_next:
    adds r2, #2
    cmp r2, #60
    bne hide_cell
    adds r0, #64
    subs r1, #30
    bne hide_row
    ldr r0, =DIRTY
    movs r1, #1
    strb r1, [r0, #1]
    pop {r4, r5}
    pop {r0}
    bx r0

; Does anything else show the second text line? Out: flags, not equal if so.
taken:
    ldr r0, =MAP
    ldr r1, =0x500
    adds r1, r1, r0
    ldr r3, =0x13C
taken_cell:
    ldrh r2, [r0]
    lsls r2, r2, #22
    lsrs r2, r2, #22
    subs r2, r2, r3
    cmp r2, #60
    bcc taken_found
    adds r0, #2
    cmp r0, r1
    bne taken_cell
    bx lr
taken_found:
    cmp r0, #0
    bx lr

; Draw record r0. The text window, which a banner may be using, is put back afterwards.
draw:
    push {r4-r7, lr}
    movs r4, r0
    sub sp, #20
    ldr r0, =BLACK
    str r0, [sp, #16]
    add r0, sp, #16
    ldr r1, =LINE
    ldr r2, =0x050001E0
    ldr r3, =GAME_FILL
    bl call_r3
    ldr r5, =WINDOW
    ldr r0, [r5]
    str r0, [sp]
    ldr r0, [r5, #4]
    str r0, [sp, #4]
    ldr r0, [r5, #8]
    str r0, [sp, #8]
    ldr r6, =FRACTION
    ldr r7, =PAPER
    ldrb r0, [r7]
    str r0, [sp, #12]
    ldr r0, =0x02130000         ; left 0, right 19 cells, bottom 2
    str r0, [r5]
    ldr r0, =0x00000101         ; cell 1, row 1
    str r0, [r5, #4]
    movs r0, #0                 ; no delay
    str r0, [r5, #8]
    movs r0, #8                 ; 8 pixels short of cell 1: a margin of 4
    strb r0, [r6]
    movs r0, #1
    strb r0, [r6, #1]
    strb r0, [r6, #2]
    movs r0, #7
    strb r0, [r7]
    ldrh r0, [r4, #2]
    ldr r1, =RECORDS
    adds r0, r0, r1
    ldr r3, =GAME_DRAW_TEXT
    bl call_r3
    ldr r0, [sp]
    str r0, [r5]
    ldr r0, [sp, #4]
    str r0, [r5, #4]
    ldr r0, [sp, #8]
    str r0, [r5, #8]
    ldr r0, [sp, #12]
    strb r0, [r7]
    movs r0, #0
    strb r0, [r6]
    ldrb r2, [r4, #4]           ; width in tiles, centred on 30
    movs r0, #30
    subs r0, r0, r2
    lsrs r0, r0, #1
    lsls r0, r0, #1
    ldr r1, =STATUS
    ldrh r1, [r1]
    lsls r1, r1, #22
    lsrs r1, r1, #22
    subs r1, #1
    cmp r1, #0xFF
    ldr r1, =HIGH
    bcc draw_row
    ldr r1, =LOW
draw_row:
    adds r1, r1, r0
    ldr r0, =0xC13C             ; tile 0x13C with the text palette
draw_cell:
    strh r0, [r1]
    movs r3, r1
    adds r3, #64
    adds r0, #30
    strh r0, [r3]
    subs r0, #29
    adds r1, #2
    subs r2, #1
    bne draw_cell
    ldr r0, =DIRTY
    movs r1, #1
    strb r1, [r0]
    strb r1, [r0, #1]
    ldr r0, =TIMER
    strh r1, [r0, #2]
    add sp, #20
    pop {r4-r7}
    pop {r0}
    bx r0
.pool
