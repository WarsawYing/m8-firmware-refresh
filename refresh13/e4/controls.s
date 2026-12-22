.syntax unified
.arm
.macro part name
.section .text.\name,"ax",%progbits
.global \name
\name:
.endm

@ Both INFO edges. The stock dispatcher drops old presses but keeps releases.
part info_down
    and r2,r1,#255
    cmp r2,#'a'
    cmpne r2,#'S'
    bxne lr
    b focused
part info_up
    and r2,r1,#255
    cmp r2,#'a'
    cmpne r2,#'S'
    bne e3_key
    b focused
part focused
    ldr r2,=0x17fe44
    ldr r2,[r2]
    cmp r0,r2
    bxne lr
    cmp r0,#0
    bxeq lr
    ldr r2,[r0]
    ldr r3,=0x2b2a0
    cmp r2,r3
    beq visible
    bx lr
    .ltorg
part visible
    ldrb r2,[r0,#32]
    tst r2,#4
    bxne lr
    ldr r2,=0x153200
    ldrb r2,[r2]
    cmp r2,#3
    bxeq lr
    b close_info
    .ltorg

@ r2 = -1 in EV, 0 in ISO, 2 in LOOK. GRID was handled separately.
part wheel
    cmp r2,#0
    bne 1f
    cmp r1,#'w'
    moveq r1,#'d'
    cmp r1,#'c'
    moveq r1,#'u'
1:  cmp r1,#'w'
    b dispatch
part ev_label
    .word ev_label+4
    .asciz "UP/DN ISO   Dial EV"

@ Reuse get-index, label table, native measurement and paint routines.
part iso_list
    push {r4-r8,lr}
    bl get_index
    mov r8,r0
    mov r4,#0
    mov r6,#32
1:  mov r0,#36
    mov r1,r6
    mov r2,#248
    mov r3,#28
    mov ip,#0
    cmp r4,r8
    moveq ip,#0xf800
    bl paint_rect
    ldr r7,=0xef63c
    ldr r7,[r7,r4,lsl #2]
    cmp r4,#0
    ldreq r7,=0x2c917
    mov r0,r7
    mov r1,#4
    bl measure
    rsb r0,r0,#320
    mov r0,r0,asr #1
    add r1,r6,#3
    mov r2,r7
    ldr r3,=0x4ffff
    bl paint_text
    add r6,r6,#30
    add r4,r4,#1
    cmp r4,#6
    blo 1b
    pop {r4-r8,pc}
    .ltorg

@ Snapshot gates, never wait. E3 idle() checks the current job, writer and queue.
part acquire
    push {ip,lr}
    bl idle4
    pop {ip,lr}
    cmp r0,#0
    bxeq lr
    ldr r0,=0xd422c
    ldr r0,[r0]
    cmp r0,#0
    bxeq lr
    b try_now
    .ltorg
part idle4
    ldr r0,=0xd4220
    ldr r0,[r0]
    sub r1,r0,#0x100000
    cmp r1,#0x3ec0000
    bhi unavailable
    tst r0,#3
    bne unavailable
    add r0,r0,#0x25400
    ldrh r0,[r0,#0x8c]
    cmp r0,#0
    b idle_tail
    .ltorg
part idle_tail
    bne unavailable
    ldr ip,=0x25f39
    bx ip
    .ltorg
.global unavailable
unavailable:
    mov r0,#0
    bx lr

@ Inline continuation inside the ARM loader, r4 = provisional result.
part post_file
    cmp r0,#0
    movne r4,#3
    cmp r4,#0
    b file_result

@ Header is identical across supported profiles. Retain the original 24-byte
@ comparison too. Rotating XOR is a fault screen, not a file checksum.
part header
    mov r0,#0
    mov r1,#0
1:  ldr r2,[r5,r1]
    eor r0,r2,r0,ror #5
    add r1,r1,#4
    cmp r1,#464
    blo 1b
    ldr r2,=0xef6a6e54
    cmp r0,r2
    b curves
    .ltorg
part curves
    mov r4,#3
    bne free_lut
    add r1,r5,#1040
    mov r2,#15
1:  ldrb r0,[r1]
    ldrb r3,[r1,#2047]
    cmp r0,r3
    bhs free_lut
    add r1,r1,#2048
    subs r2,r2,#1
    bne 1b
    b before_dsp
part before_dsp
    bl idle4
    cmp r0,#0
    moveq r4,#4
    beq free_lut
    mov r4,#0
    b transform4

@ On the desktop, a release can arrive after INFO ceded focus to the
@ shutter. Suppress the remaining desktop actions during full press only.
@ Native shutter flag clearing precedes this point. No change to capture.
part held_full
    add r3,r4,#0x25400
    ldrb r3,[r3,#0x8d]
    cmp r3,#0
    bne app_return
    sub r3,r5,#0x69
    b app_switch
