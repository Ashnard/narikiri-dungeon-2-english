; Clothing trades without a link cable, for the optional patch only. Placed by tools/qol.py, which supplies COUNTERPART
; (one outfit number for each outfit), NO_PARTNER (a string) and SOLO (a new byte at the end of the trade screen's record).
;
; The game's trade is kept as it is. When it finds no other console, the player may go on alone: the link is switched off
; and what the screen would read from it is filled in here every frame, so the other side always agrees.

.equ GAME_START, 0x080A48C1     ; the first question of the trade screen
.equ GAME_CONNECT, 0x080A49D5   ; 0 partner found, 2 or 6 none, 1 stopped by the player
.equ GAME_TRANSFER, 0x080A418D
.equ GAME_CONNECTED, 0x080A4845
.equ GAME_YES_NO, 0x080A43B1    ; r0 record, r1 x, r2 y; 0 is yes
.equ GAME_LINK_OFF, 0x08003F69
.equ GAME_PRINT, 0x080016FD
.equ GAME_NEW_OUTFIT, 0x080085D1 ; r0 56 bytes, r1 outfit, r2 level
.equ LINK, 0x030033B0           ; +3 consoles seen, +7 error
.equ SENT, 0x03003380           ; followed by 16 bytes received from each console
.equ MINE, 0xA0                 ; in the record: pointer to the outfit given
.equ THEIRS, 0xA4               ; in the record: the outfit received

; Before the first question: alone only when chosen again.
start:
    movs r1, #SOLO
    movs r2, #0
    strb r2, [r0, r1]
    ldr r3, =GAME_START
    bx r3

connect:
    push {r4, lr}
    movs r4, r0
    ldr r3, =GAME_CONNECT
    bl call_r3
    cmp r0, #2
    beq nobody
    cmp r0, #6
    bne connected
nobody:
    ldr r3, =GAME_LINK_OFF
    bl call_r3
    movs r1, #SOLO
    movs r0, #1
    strb r0, [r4, r1]
    ldr r0, =NO_PARTNER
    ldr r3, =GAME_PRINT
    bl call_r3
    movs r0, r4
    movs r1, #0xC4              ; right of the word Connect, which the balloons would half cover
    movs r2, #0x50
    ldr r3, =GAME_YES_NO
    bl call_r3
    cmp r0, #0
    beq alone
    movs r1, #SOLO
    movs r0, #0
    strb r0, [r4, r1]
    movs r0, #1
    b connected
alone:                          ; this console is number 0, the other side number 1
    str r0, [r4]
    movs r1, #1
    str r1, [r4, #4]
connected:
    pop {r4}
    pop {r1}
    bx r1

; The outfit received is the counterpart of the one given, new and at the same level.
transfer:
    movs r1, #SOLO
    ldrb r1, [r0, r1]
    cmp r1, #0
    bne counterpart
    ldr r3, =GAME_TRANSFER
    bx r3
counterpart:
    push {lr}
    movs r1, #MINE
    ldr r3, [r0, r1]
    adds r0, #THEIRS
    ldrb r2, [r3, #1]
    ldrb r1, [r3]
    ldr r3, =COUNTERPART
    ldrb r1, [r3, r1]
    ldr r3, =GAME_NEW_OUTFIT
    bl call_r3
    movs r0, #0
    pop {r1}
    bx r1

; Once a frame, r4 record: is the other console there?
state:
    movs r1, #SOLO
    ldrb r0, [r4, r1]
    cmp r0, #0
    beq ask_game
    ldr r1, =LINK
    movs r0, #3
    strb r0, [r1, #3]
    movs r0, #0
    strb r0, [r1, #7]
    ldr r1, =SENT
    ldrh r0, [r1]
    strh r0, [r1, #0x10]
    strh r0, [r1, #0x20]
ask_game:
    ldr r3, =GAME_CONNECTED
    bx r3

call_r3:
    bx r3
.pool
