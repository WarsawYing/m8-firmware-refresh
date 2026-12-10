.syntax unified
.arm
.section .text.shortcut_entry,"ax",%progbits
.global shortcut_entry
shortcut_entry:
    push {r0-r3,ip,lr}
    mov r0,r4
    mov r1,r5
    bl shortcut
    cmp r0,#0
    pop {r0-r3,ip,lr}
    bne app_return
    sub r3,r5,#0x69
    b app_switch

.section .text.load_name,"ax",%progbits
.global load_name
load_name:
    push {r4-r9,lr}
    sub sp,sp,#36
    ldr r8,=0x1531fc
    mov r9,r0
    b load_path

.section .text.transform_entry,"ax",%progbits
.global transform_entry
transform_entry:
    mov r0,r5
    bl transform
    mov r0,#1
    b send_gamma

.section .text.timer_check,"ax",%progbits
.global timer_check
timer_check:
    push {ip,lr}
    mov r0,ip
    bl grid_timer
    cmp r0,#0
    pop {ip,lr}
    movne r0,#0
    bxne lr
    push {lr}
    b timer_continue
