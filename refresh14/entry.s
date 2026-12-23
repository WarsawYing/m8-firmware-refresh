.syntax unified
.arm
.macro part n
.section .text.\n,"ax",%progbits
.global \n
.type \n,%function
\n:
.endm
.macro thunk n,k
part \n
 push {r4,lr}
 blx \k
 pop {r4,pc}
.endm
thunk timer_entry, timer14
thunk info_entry, info14
thunk title_entry, title14
thunk content_entry, content14
thunk body_entry, body14
thunk top_entry, top14

@ Both dispatch sites are inside 44e30. r4 app r5 key. Preserve the frame.
part early_entry
 ldr r3,=0x154700
 @ Release the corresponding direction even when half-press bypasses late_entry.
 ldrb ip,[r3,#7]
 cmp ip,#0
 beq 3f
 cmp r5,#'u'
 biceq ip,ip,#2
 cmp r5,#'d'
 biceq ip,ip,#1
 strb ip,[r3,#7]
3:
 add r2,r4,#0x25400
 ldrb ip,[r2,#0x8c]
 cmp ip,#0
 beq 1f
 @ Hand back a reserved dial only after our last ON has been closed.
 ldrb r2,[r2,#0x344]
 tst r2,#1
 beq 2f
 ldrb r2,[r3,#11]
 cmp r2,#0
 beq 1f
2:
 mov r0,r4
 mov r1,r5
 blx wheel14
 b finish
1: mov r3,#0x25400
 b early_next
 .ltorg

part late_entry
 ldr r3,=0x154700
 ldrb r2,[r3,#36]
 cmp r2,#1
 bne normal_keys
 @ Physical wheel pulses are releases only. Cancel an ISO chord before routing.
 cmp r5,#'w'
 cmpne r5,#'c'
 bne 1f
 blx chord14
 cmp r0,#0
 bne finish
 b normal_keys
1:
 cmp r5,#'u'
 cmpne r5,#'d'
 bne normal_keys
 mov r0,r4
 mov r1,r5
 blx guard14
 b finish
 .ltorg

part down_entry
 push {r4,lr}
 mov r0,r5
 mov r2,r7
 ldr r1,[r7,#16]
 blx down14
 pop {r4,lr}
 ldr ip,=0x2628d
 bx ip
 .ltorg

part released_entry
 push {r0-r3,ip,lr}
 mov r0,r5
 blx release14
 pop {r0-r3,ip,lr}
 b release_next

part review_entry
 ldr r3,=0x154700
 ldrb r3,[r3]
 cmp r3,#1
 moveq r3,#0
 ldrbne r3,[r1,#0x34]
 b review_next
 .ltorg

part applied_entry
 mov r0,r6
 blx applied14
 mov r0,#0
 b applied_next
part idle
 ldr ip,=0x25f39
 bx ip
 .ltorg

@ Capture the native status, leave r0 and firmware error handling untouched.
.macro result name,call,offset
part \name
 push {r4,lr}
 bl \call
 ldr ip,=0x154700
 cmp r0,#0
 movne r1,#1
 moveq r1,#0
 strb r1,[ip,#\offset]
 pop {r4,pc}
 .ltorg
.endm
result isorc_entry,body,37
result evrc_entry,bodyev,38
thunk evclose_entry, evclose14

@ A delayed direction release must not bypass Double via the EV window.
part evup_entry
 cmp r1,#'u'
 cmpne r1,#'d'
 bne evnormal
 ldr ip,=0x154700
 ldrb ip,[ip,#36]
 cmp ip,#1
 bxeq lr
evnormal:
 b stockevup
 .ltorg

@ Only the C1 branch, after the native warning is posted. Preserve its
@ original state write and onward notification. r3, ip and flags are dead.
part c1_entry
 ldr r3,=0x17e38
 ldr r3,[r6,r3]
 ldr r2,[r4,#12]
 sub r2,r2,#5
 cmp r2,#95
 movhi r3,#4
 cmp r3,#5
 beq 1f
 @ Unsigned previous event < 1 gives 0xff, every other event gives zero.
 cmp r3,#1
 sbc r3,r3,r3
 ldr ip,=0x154700
 strb r3,[ip,#8]
1:
 ldr r2,[r4,#8]
 b c1next
 .ltorg

part menu_entry
 push {r0-r3,ip,lr}
 blx attach14
 pop {r0-r3,ip,lr}
 b prepare_stock
part choose_entry
 ldr ip,=0x154800
 cmp r1,ip
 addne ip,ip,#0xe0
 cmpne r1,ip
 bne choose_stock
 push {r4,lr}
 blx select14
 pop {r4,pc}
 .ltorg
@ GUI 0x28b0 changes restrictions on the fly. Preserve all original arguments.
part restrictions_entry
 push {r0-r3,ip,lr}
 blx sync14
 pop {r0-r3,ip,lr}
 b update_stock
