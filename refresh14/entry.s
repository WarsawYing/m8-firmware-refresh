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
 ldrb r3,[r3]
 cmp r3,#1
 bne 1f
 ldr r3,=0x2548c
 ldrb r3,[r4,r3]
 cmp r3,#0
 beq 1f
 mov r0,r4
 mov r1,r5
 blx wheel14
 b finish
1: mov r3,#0x25400
 b early_next
 .ltorg

part late_entry
 ldr r3,=0x154700
 ldrb r2,[r3]
 cmp r2,#1
 beq 1f
 ldrb r2,[r3,#36]
 cmp r2,#1
 bne normal_keys
 cmp r5,#'u'
 cmpne r5,#'d'
 bne normal_keys
 mov r0,r4
 mov r1,r5
 blx guard14
 b finish
1:
 mov r0,r4
 mov r1,r5
 blx late14
 cmp r0,#1
 beq info_open
 cmp r0,#2
 beq play_open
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
 blx cancel14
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

part setup_entry
 ldr r3,=0x154700
 ldrb r3,[r3]
 cmp r3,#1
 bne scan
 push {r4,lr}
 blx setup14
 pop {r4,pc}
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
