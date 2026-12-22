.syntax unified
.arm
.macro routine name
.section .text.\name,"ax",%progbits
.global \name
.type \name,%function
\name:
.endm
routine claim
    mov r1,#1
    swp r2,r1,[r0]
    mov r0,r2
    bx lr
routine copy
    ldr r3,[r1],#4
    subs r2,r2,#4
    str r3,[r0],#4
    bne copy
    bx lr
routine zero
    mov r2,#0
1:  str r2,[r0],#4
    subs r1,r1,#4
    bne 1b
    bx lr
@ On the stock path r0,r1 are immediately replaced, r2,r3,ip,lr dead.
@ Preserve all six anyway on a hit. r9 is the displaced destination.
routine tile_entry
    ldr sb,=0x153800
    ldr sb,[sb]
    cmp sb,#0
    beq 2f
    push {r0-r3,ip,lr}
    ldr r2,[fp,#-0x60]
    ldr r0,=0x153804
    mov r1,r2,lsr #9
    cmp r1,#7
    bhi 1f
    ldr r0,[r0,r1,lsl #2]
    mov r1,r2,lsr #4
    and r1,r1,#31
    mov r0,r0,lsr r1
    tst r0,#1
    beq 1f
    ldr r0,[fp,#-0x50]
    ldr r1,[fp,#-0x54]
    bl repair
1:  pop {r0-r3,ip,lr}
2:  mov sb,#0x5d000000
    b resume_dct
    .ltorg
.macro wrap name,fn
routine \name
    push {r4,lr}
    bl \fn
    pop {r4,pc}
.endm
wrap encode_entry,encode13
wrap key_entry,key13
wrap content_entry,content13
wrap title_entry,title13
wrap timer_entry,timer13
