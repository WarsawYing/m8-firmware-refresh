.syntax unified
.macro part name
.section .text.\name,"ax",%progbits
.global \name
\name:
.endm

.arm
@ All eight callers use the file buffer, with a null generation out parameter.
@ Never normalize a count. A lost race goes to the original caller's busy path.
part take
    sub r2,r0,#0x100000
    cmp r2,#0x3ec0000
    bhi fail
    tst r0,#3
    bne fail
    ldr r2,[r0]
    cmp r2,#0
    beq fail
    ldr r2,[r0,#4]
    cmp r2,#1
    bne fail
    push {r4,lr}
    mov r4,r0
    add r0,r0,#4
    bl native_try
    cmp r0,#0
    ldrne r3,[r4,#12]
    addne r3,r3,#1
    strne r3,[r4,#12]
    ldrne r0,[r4]
    pop {r4,pc}
fail:
    mov r0,#0
    bx lr

.thumb
@ Called before age filtering. r5=app, r7=message. Replace mov r1,r7.
part down
    push {r4,lr}
    ldr r4,[r7,#16]
    cmp r4,#97
    beq 3f
    cmp r4,#83
    beq 3f
    subs r4,#99
    cmp r4,#21
    bhi 1f
    bl page
    ldr r2,=0x1547c0
    cmp r1,#255
    beq 4f
    ldr r3,=0x2548c
    ldrh r3,[r5,r3]
    cmp r3,#0
    beq 2f
    movs r1,#254
    b 2f
4:  movs r1,#0
2:  ldrb r3,[r2,r4]
    cmp r1,r3
    beq 1f
    strb r1,[r2,r4]
1:  movs r0,r5
    movs r1,r7
    pop {r4,pc}
3:  bl cancel
    b 1b
    .ltorg

@ Invalidate outstanding customs even when the same dialog is reopened.
part cancel
    .type cancel,%function
    ldr r0,=0x1547c0
    movs r1,#21
    movs r2,#254
1:  ldrb r3,[r0,r1]
    cmp r3,#0
    beq 2f
    strb r2,[r0,r1]
2:  subs r1,#1
    bpl 1b
    bx lr
    .ltorg

@ Return actual focus r0. r1=0 desktop, 255 native, 1..8 custom pages.
part page
    .type page,%function
    ldr r2,=0x17fe40
    ldr r0,[r2,#4]
    ldr r3,[r2]
    movs r1,#255
    cmp r0,#0
    beq 9f
    cmp r0,r3
    bne 1f
    movs r1,#0
    bx lr
1:  ldr r2,=0x70a4
    adds r2,r5,r2
    cmp r0,r2
    bne 9f
    ldr r2,[r0]
    ldr r3,=0x2b2a0
    cmp r2,r3
    bne 2f
    ldr r2,=0x153200
    ldrb r1,[r2]
    adds r1,#1
    bx lr
2:  ldr r3,=0x2c828
    cmp r2,r3
    bne 3f
    movs r1,#5
    bx lr
3:  adds r3,#88
    cmp r2,r3
    bne 9f
    ldr r2,=0x15327b
    ldrb r1,[r2]
    adds r1,#6
9:  bx lr
    .ltorg

@ Preserve native dispatch, including automatic timer cancel. Filter only a
@ release from a custom page. A fresh key-down always supersedes old state.
part up
    push {r4,lr}
    bl page
    ldr r4,[r6,#8]
    subs r4,#99
    cmp r4,#21
    bhi 9f
    ldr r2,=0x1547c0
    adds r2,r2,r4
    ldrb r3,[r2]
    cmp r3,#0
    beq 4f
    movs r4,#0
    strb r4,[r2]
    cmp r1,#255
    beq 9f
    cmp r1,#0
    bne 2f
    ldr r4,=0x254a8
    ldrb r4,[r5,r4]
    lsls r4,#31
    bne 9f
2:  cmp r1,r3
    beq 4f
    @ Ignore duplicate releases until the next press, except wheel pulses.
    ldrb r4,[r6,#8]
    cmp r4,#99
    beq 8f
    cmp r4,#119
    beq 8f
    movs r4,#254
    strb r4,[r2]
    b 8f
4:  cmp r1,#0
    beq 9f
    cmp r1,#255
    beq 9f
    cmp r1,#4
    beq 9f
    ldr r2,=0x2548c
    ldrh r2,[r5,r2]
    cmp r2,#0
    beq 9f
    cmp r1,#2
    beq 9f
8:  movs r0,#0
9:  pop {r4,pc}
    .ltorg

.arm
@ All non-shutter INFO callbacks arrive here with r2 = key & 255.
@ After saving, SET returns to stats, never back onto SET Start.
part calibration
    ldr r3,=0x153200
    ldrb r3,[r3]
    cmp r3,#3
    bne old_key
    cmp r2,#105
    cmpne r2,#108
    beq old_key
    ldr r3,=0xd4220
    ldr r3,[r3]
    cmp r3,#0
    bxeq lr
    add r3,r3,#0x25400
    ldrh r3,[r3,#0x8c]
    cmp r3,#0
    bxne lr
    ldr r3,=0x1539dc
    ldr r3,[r3]
    cmp r3,#5
    cmpeq r2,#115
    moveq r1,#108
    b old_key
    .ltorg

@ Check before the first DSP command. Never drain a foreign completion.
part checkbus
    ldr r1,=0x178a48
    ldr r2,[r1]
    cmp r2,#1
    ldreq r2,[r1,#8]
    ldreq r3,[r1,#16]
    orrseq r2,r2,r3
    movne r4,#4
    bne unload
    b before_dsp
    .ltorg

@ Check standard sRGB matrix continuity and curve order on the unmodified
@ SD buffer. Retain all E4c size, header and curve endpoint checks.
part verify
    add r0,r5,#0x2c0
    add r0,r0,#12
    mov r1,#3
1:  ldrh r2,[r0]
    ldrh r3,[r0,#18]
    cmp r2,r3
    bne unload
    ldrsh r2,[r0,#2]
    ldrsh r3,[r0,#4]
    add r2,r2,r3
    ldrsh r3,[r0,#20]
    ldrsh ip,[r0,#22]
    add r3,r3,ip
    cmp r2,r3
    bne unload
    ldrsh ip,[r0]
    orrs ip,ip,r2
    beq unload
    add r0,r0,#6
    subs r1,r1,#1
    bne 1b
    b curve
part curve
    add r0,r5,#0x3c00
    add r0,r0,#16
    add r1,r0,#0x800
    ldrb r2,[r0],#1
1:  ldrb r3,[r0],#1
    cmp r3,r2
    blo unload
    mov r2,r3
    cmp r0,r1
    blo 1b
    b checkbus

@ Return a contextual footer to the original INFO title renderer.
.thumb
part hint
    push {r4,lr}
    ldr r2,=0xd4230
    ldr r2,[r2]
    cmp r2,#0
    beq 3f
    blx profile
    cmp r0,#0
    beq 3f
    ldrh r1,[r0,#0x1a]
    cmp r1,#0
    bne 3f
    ldrh r1,[r0,#6]
    cmp r1,#2
    bne 2f
    ldrh r1,[r0,#8]
    cmp r1,#2
    bne 2f
    ldr r2,=0x2b099
    pop {r4,pc}
2:  ldr r2,=std_hint
    pop {r4,pc}
3:  ldr r2,=space_hint
    pop {r4,pc}
    .ltorg
.global space_hint
space_hint:
    .asciz "Use sRGB   INFO Exit"
    .balign 4
part std_hint
    .asciz "Sat + Contrast Std"
    .balign 4
