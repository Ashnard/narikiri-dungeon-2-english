; Long English strings through the full-size text path. Placed by tools/events.py in the free block next to vwf.s.

.equ GAME_ALLOC, 0x08003521
.equ GAME_FREE, 0x080035DD
.equ GAME_FORMAT, 0x08002649
.equ GAME_WIDE_NAME, 0x0800501D
.equ GAME_DRAW_TEXT, 0x080015B9
.equ SMALL_BUFFER, 0x03001460

; Replacement for 0x080016DC: format template r0 with the arguments after [r1], then draw it.
; The game formats into 160 bytes that end where its own write pointer lives; this uses 1024 bytes of heap.
print_template:
    push {r4-r7, lr}
    movs r4, r0
    movs r5, r1
    movs r0, #1
    lsls r0, r0, #10
    ldr r3, =GAME_ALLOC
    bl call
    movs r6, r0
    movs r7, r0
    bne print_format
    ldr r6, =SMALL_BUFFER
print_format:
    movs r0, r6
    movs r1, r4
    adds r2, r5, #4
    ldr r3, =GAME_FORMAT
    bl call
    movs r0, r6
    ldr r3, =GAME_DRAW_TEXT
    bl call
    movs r0, r7
    beq print_done
    ldr r3, =GAME_FREE
    bl call
print_done:
    pop {r4-r7}
    pop {r0}
    bx r0
call:
    bx r3

; Default player names. r0: profile. Each of the two 60-byte records starts with the menu name, then the dialogue name.
default_names:
    ldr r1, =JULIO
    movs r3, #2
default_player:
    ldr r2, [r1]
    str r2, [r0]
    strb r2, [r0, #19]
    lsrs r2, r2, #8
    strb r2, [r0, #20]
    lsrs r2, r2, #8
    strb r2, [r0, #21]
    lsrs r2, r2, #8
    strb r2, [r0, #22]
    ldrh r2, [r1, #4]
    strh r2, [r0, #4]
    strb r2, [r0, #23]
    lsrs r2, r2, #8
    strb r2, [r0, #24]
    adds r0, #60
    adds r1, #8
    subs r3, #1
    bne default_player
    bx lr

; Copy a name for event text: r0 destination, r1 source, r2 size. The game widens every name to two-byte glyphs;
; an English one is kept as it is.
copy_name:
    movs r3, r1
copy_look:
    ldrb r2, [r3]
    adds r3, #1
    cmp r2, #0
    beq copy_plain
    cmp r2, #0x80
    bcc copy_look
    movs r2, #64
    ldr r3, =GAME_WIDE_NAME
    bx r3
copy_plain:
    ldrb r2, [r1]
    strb r2, [r0]
    adds r0, #1
    adds r1, #1
    cmp r2, #0
    bne copy_plain
    bx lr

; The same for a name put in place of the token at r6. A floor (@F, @f) gets "the " in front, unless its name ends in a
; number ("Phantom Castle 3F", "Mine No. 1", "Hunting Grounds II") or is Eryante's Spring. Dungeons (@D, @d) have a
; table of their own for dialogue, where the word is part of the English name.
copy_token_name:
    ldrb r2, [r6, #1]
    movs r3, #0x20
    orrs r2, r3
    cmp r2, #0x66               ; f
    bne copy_name
    ldrb r2, [r1]
    cmp r2, #0
    beq copy_name
    cmp r2, #0x80
    bcs copy_name
    cmp r2, #0x45               ; E
    bne floor_look
    ldrb r2, [r1, #1]
    cmp r2, #0x72               ; r
    beq copy_name
floor_look:
    movs r3, r1
floor_end:
    ldrb r2, [r3]
    adds r3, #1
    cmp r2, #0
    bne floor_end
    subs r3, #2
    ldrb r2, [r3]
    cmp r2, #0x3A               ; a digit
    bcc copy_name
    cmp r2, #0x46               ; F
    beq copy_name
    cmp r2, #0x49               ; I
    beq copy_name
    movs r2, #0x74
    strb r2, [r0]
    movs r2, #0x68
    strb r2, [r0, #1]
    movs r2, #0x65
    strb r2, [r0, #2]
    movs r2, #0x20
    strb r2, [r0, #3]
    adds r0, #4
    b copy_name

; Name of the battle target r0, for the status line: r1. The battle keeps only the first 9 letters of a monster's name;
; where they match the monster's record, use the whole name from there.
.equ MONSTERS, 0x082BF4D4       ; 165 records of 0x34 bytes, name pointer first
enemy_name:
    push {r4, r5}
    movs r2, #0x9E
    lsls r2, r2, #1
    adds r1, r0, r2
    movs r2, #0x81
    lsls r2, r2, #1
    ldrb r2, [r0, r2]
    cmp r2, #165
    bcs enemy_done
    movs r3, #0x34
    muls r2, r3
    ldr r3, =MONSTERS
    ldr r2, [r3, r2]
    movs r3, #0
enemy_letter:
    ldrb r4, [r1, r3]
    ldrb r5, [r2, r3]
    cmp r4, r5
    bne enemy_differs
    adds r3, #1
    cmp r4, #0
    bne enemy_letter
    b enemy_done                ; the short name is whole
enemy_differs:
    cmp r3, #9
    bne enemy_done
    movs r1, r2
enemy_done:
    pop {r4, r5}
    bx lr
.pool
