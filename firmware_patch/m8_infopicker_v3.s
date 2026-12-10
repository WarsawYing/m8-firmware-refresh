@ M8 INFO picker v3. Based on the MIT-licensed gasdevmco v0.9.0 picker.
@ Shooting INFO opens the list, INFO closes, RIGHT opens stats, LEFT goes back.
@ All card operations use the existing shared buffer, acquired without waiting.
@ EmFile and the DSP transport still run synchronously if their resources are slow.
@ STATE is the retired ldimg command's 128-byte RAM buffer. Bytes 0..105 are used.
@ ACT = 0 built-in, 1 confirmed file, 2 unknown after a failed DSP transfer.
@ S_MARK holds a list index, 255 if absent. The name (5..13) is independent of the cursor.
@ PAGE = 1 list, 0 stats, 2 stats unavailable. Body data is fetched on explicit entry.
    .syntax unified
    .arm
    .text

    .equ BASE,       0x0002ABD0     @ load address of `stub` (for the method tables)
    .equ MENU,       0x6F6C         @ camInfoMenu inside the application object
    .equ DIALOG,     0x138          @ BodyDebugDataDialog inside camInfoMenu
    .equ DLG_VT,     0x000ED1B8     @ the dialog's own method table
    .equ DLG_KEY,    0x00061868     @ the dialog's own key method (SET = close)
    .equ SHOW_PAGE,  0x00058FE8
    .equ SHOW,       0x00040360
    .equ RETURN,     0x00044F8C     @ application key handler epilogue
    .equ FILL,       0x00098A40     @ (x, y, w, h, [sp] colour565)
    .equ TEXT,       0x000996EC     @ (x, y, w, h, [sp] str, [sp+4] colour565, [sp+8] font)
    .equ TWIDTH,     0x00099C0C     @ (str, font) -> width + 1
    .equ SPRINTF,    0x000B94EC
    .equ BODY_DATA,  0x0003E238     @ (body link, dest) -> 0 = ok
    .equ P_CTX2,     0x000D421C
    .equ P_FILEBUF,  0x000D422C     @ -> shared file buffer object
    .equ BUF_TRY,    0x00020F18     @ (obj, 0) -> buffer, 0 = in use
    .equ BUF_FREE,   0x00020F64     @ (obj)
    .equ FOPEN,      0x000A6428     @ (name, mode) -> file, 0 = none
    .equ FSIZE,      0x000A4F6C     @ (file) -> bytes
    .equ FREAD,      0x000A6A84     @ (file, dest, n) -> bytes read
    .equ FCLOSE,     0x000A6498     @ (file)
    .equ OPENDIR,    0x000A479C     @ (path) -> dir, 0 = none
    .equ READDIR,    0x000A4804     @ (dir) -> entry, 0 = end
    .equ GETNAME,    0x000A4898     @ (entry, buf) unbounded copy: buf of 256
    .equ GETATTR,    0x000A4864     @ (entry, &u8): 0x10 directory, 2 hidden, 4 system
    .equ GETSIZE,    0x000A48D8     @ (entry) -> bytes
    .equ CLOSEDIR,   0x000A47D0     @ (dir)
    .equ BF_OPEN,    0x0009040C
    .equ BF_WRITE,   0x000905EC
    .equ BF_CLOSE,   0x00090644
    .equ CHUNK,      0x4000
    .equ GAMMA_LUT,  1
    .equ GAMMA_SIZE, 31760
    .equ STATE,      0x001531FC     @ reserved ldimg RAM
    .equ S_SEL, 0
    .equ S_ACT, 1
    .equ S_RES, 2
    .equ S_CNT, 3
    .equ S_PAGE, 4
    .equ S_NAME, 5
    .equ S_MARK, 14
    .equ S_LIST, 16
    .equ MAXP,       10             @ list entries
    .equ ENTRY,       9             @ bytes per entry: name (<= 8) + NUL
    .equ ROWH,       18
    .equ ROW0,       32
    .equ F3,         0x30000        @ font 3 (FONT1, 17 px) << 16
    .equ F4,         0x40000        @ font 4 (FONT2, 21 px) << 16
    .equ WHITE,      0xFFFF
    .equ GREY,       0x94B2         @ (150, 150, 150)
    .equ FOOT,       0x6B6D         @ (110, 110, 110)
    .equ BAR,        0x2945         @ (40, 40, 40)
    .equ SEL,        0x3186         @ (50, 50, 50) selected row
    .equ FRAME,      0xF800         @ red outline for the selected row
    .equ GREEN,      0x3E47
    .equ AMBER,      0xFD20
    .equ R_OK, 1                    @ results
    .equ R_NOFILE, 2
    .equ R_BADFILE, 3
    .equ R_BUSY, 4
    .equ R_SENDFAIL, 5

@ ARM BL uses a signed word offset from PC+8. Every callee is ARM code in the
@ same fixed 2.014 PXA image. Emit the resolved BL directly (no ELF relocation).
.macro fcall target
    .word 0xeb000000 | (((\target - BASE - (. - stub) - 8) >> 2) & 0x00ffffff)
.endm
.macro la reg, label                 @ absolute address of a label here (adr cannot reach)
    ldr     \reg, =(BASE + \label - stub)
.endm
.macro lcall label                  @ call a local routine
    mov     lr, pc
    b       \label
.endm

stub:
    mov     r0, #0
    bx      lr

info_open:                          @ r4 = GUI application
    add     r0, r4, #(MENU & 0xFF00)
    add     r0, r0, #(MENU & 0x00FF)
    mov     r1, #1
    fcall   SHOW_PAGE               @ show camInfoMenu, as 0x44F78
    add     r3, r4, #0x25400
    mov     r2, #1
    strb    r2, [r3, #0x8F]         @ app+0x2548F = 1, as 0x44F88
    add     r0, r4, #(MENU & 0xFF00)
    add     r0, r0, #(MENU & 0x00FF)
    mov     r3, #0
    strb    r3, [r0, #0x99]         @ menu+0x99 = 0, as 0x65630
    push    {r0, lr}
    lcall   open_list
    pop     {r0, lr}
    add     r0, r0, #DIALOG
    la      r1, vt_info
    str     r1, [r0]                @ the dialog paints and handles keys with our methods
    mov     r1, #1
    fcall   SHOW                    @ show it, as 0x6567C
    ldr     pc, =RETURN

on_key:
    and     r1, r1, #255
    cmp     r1, #'i'
    beq     close
    push    {r4-r6, lr}
    mov     r4, r0
    ldr     r5, =STATE
    ldrb    r6, [r5, #S_PAGE]
    cmp     r6, #1
    bne     stats_key
    cmp     r1, #'r'
    beq     read_stats
    cmp     r1, #'s'
    beq     confirm
    cmp     r1, #'c'
    moveq   r1, #'u'
    cmp     r1, #'w'
    moveq   r1, #'d'
    cmp     r1, #'u'
    cmpne   r1, #'d'
    bne     ignore
    ldrb    r3, [r5, #S_CNT]
    cmp     r3, #0
    beq     ignore
    ldrb    r2, [r5, #S_SEL]
    cmp     r1, #'u'
    subeq   r2, r2, #1
    addne   r2, r2, #1
    cmp     r2, #0
    addlt   r2, r2, r3
    cmp     r2, r3
    movge   r2, #0
    strb    r2, [r5, #S_SEL]
    mov     r2, #0
    strb    r2, [r5, #S_RES]
    b       redraw
confirm:
    ldrb    r2, [r5, #S_RES]
    cmp     r2, #R_OK               @ coalesce SET until the next navigation or reopen
    beq     ignore
    ldrb    r3, [r5, #S_CNT]
    cmp     r3, #0
    bne     apply
    cmp     r2, #0                  @ empty directory: reopen INFO to refresh
    beq     ignore
    lcall   open_list               @ retry lists only; no accidental apply
    b       redraw
apply:
    lcall   load
    b       redraw
stats_key:
    cmp     r1, #'s'
    popeq   {r4-r6, lr}
    beq     close
    cmp     r1, #'l'
    bne     ignore
    mov     r2, #1                 @ same cached list on return
    strb    r2, [r5, #S_PAGE]
    b       redraw
read_stats:
    ldr     r0, =P_CTX2
    ldr     r0, [r0]
    add     r0, r0, #0x5000
    add     r0, r0, #0xC0
    add     r1, r4, #0xB0
    fcall   BODY_DATA
    cmp     r0, #0
    movne   r0, #2
    strb    r0, [r5, #S_PAGE]
redraw:
    mov     r0, r4
    pop     {r4-r6, lr}
    ldr     r2, [r0]
    mov     r1, #'u'
    ldr     pc, [r2, #0x1C]
ignore:
    pop     {r4-r6, pc}
close:
    ldr     r2, =DLG_VT
    str     r2, [r0]
    mov     r1, #'s'
    ldr     pc, =DLG_KEY

content:                            @ (this): +0x4C, the page the state names
    ldr     ip, =STATE
    ldrb    r1, [ip, #S_PAGE]
    cmp     r1, #1
    beq     list_paint
    b       stats_paint

@ ---- helpers
text:                               @ (x, y, str, colour | font << 16), box to the right edge
    push    {r4, lr}
    sub     sp, sp, #16
    str     r2, [sp]
    mov     r4, r3, lsr #16
    str     r4, [sp, #8]
    mov     r3, r3, lsl #16
    mov     r3, r3, lsr #16
    str     r3, [sp, #4]
    rsb     r2, r0, #320
    mov     r3, #30
    fcall   TEXT
    add     sp, sp, #16
    pop     {r4, pc}

fill:                               @ (x, y, w, h), ip = colour
    push    {lr}
    sub     sp, sp, #4
    str     ip, [sp]
    fcall   FILL
    add     sp, sp, #4
    pop     {pc}

@ Show the confirmed profile even if the card or the list is unavailable.
title:
    push    {r4-r6, lr}
    ldr     r4, =STATE
    ldrb    r5, [r4, #S_PAGE]
    cmp     r5, #1
    bne     stats_title
    ldrb    r0, [r4, #S_ACT]
    la      r2, s_builtin
    cmp     r0, #1
    addeq   r2, r4, #S_NAME
    cmp     r0, #2
    bne     draw_title
    la      r2, s_unknown
    b       draw_title
stats_title:
    la      r2, s_stats
draw_title:
    mov     r0, #8
    mov     r1, #4
    ldr     r3, =(WHITE | F4)
    lcall   text
    la      r2, s_foot_s
    cmp     r5, #1
    bne     footer
    ldrb    r0, [r4, #S_RES]
    la      r1, results
    ldr     r2, [r1, r0, lsl #2]
    mov     r0, #202
    mov     r1, #4
    ldr     r3, =(AMBER | F3)
    lcall   text
    ldrb    ip, [r4, #S_CNT]
    cmp     ip, #0
    beq     empty_footer
    la      r2, s_foot_l
    b       footer
empty_footer:
    la      r2, s_foot_empty
footer:
    mov     r0, #8
    mov     r1, #216
    ldr     r3, =(GREY | F3)
    lcall   text
    pop     {r4-r6, pc}

stats_paint:
    push    {r4, lr}
    sub     sp, sp, #64
    mov     r4, r0
    ldr     r0, =STATE
    ldrb    r0, [r0, #S_PAGE]
    cmp     r0, #2
    bne     stats_values
    la      r2, s_nodata
    mov     r1, #65
    b       stats_line
stats_values:
    mov     r0, sp
    la      r1, fmt_shots
    ldr     r2, [r4, #0xE4]
    ldrb    r3, [r4, #0xC8]
    cmp     r3, #4
    movhi   r3, #5
    la      ip, batt
    ldr     r3, [ip, r3, lsl #2]
    add     r3, r3, ip
    fcall   SPRINTF
    mov     r0, #8
    mov     r1, #60
    mov     r2, sp
    ldr     r3, =(WHITE | F3)
    lcall   text
    mov     r0, sp
    la      r1, fmt_body
    ldr     r2, [r4, #0xC4]
    ldrb    r3, [r4, #0xDD]
    fcall   SPRINTF
    mov     r2, sp
    mov     r1, #102
stats_line:
    mov     r0, #8
    ldr     r3, =(WHITE | F3)
    lcall   text
    add     sp, sp, #64
    pop     {r4, pc}

take_name:                          @ (src, dst): "<1-8 letters/digits>.LUT" (any case) ->
    mov     r2, #0                  @ dst = NAME upper case + NUL; r0 = 1, else 0
1:  ldrb    r3, [r0, r2]
    cmp     r3, #'.'
    beq     2f
    cmp     r2, #8
    bhs     3f
    sub     ip, r3, #'a'
    cmp     ip, #26
    sublo   r3, r3, #32
    sub     ip, r3, #'0'
    cmp     ip, #10
    blo     4f
    sub     ip, r3, #'A'
    cmp     ip, #26
    bhs     3f
4:  strb    r3, [r1, r2]
    add     r2, r2, #1
    b       1b
2:  cmp     r2, #0
    beq     3f
    mov     ip, #0
    strb    ip, [r1, r2]
    add     r0, r0, r2
    ldrb    r3, [r0, #1]
    orr     r3, r3, #0x20
    cmp     r3, #'l'
    ldrbeq  r3, [r0, #2]
    orreq   r3, r3, #0x20
    cmpeq   r3, #'u'
    ldrbeq  r3, [r0, #3]
    orreq   r3, r3, #0x20
    cmpeq   r3, #'t'
    ldrbeq  r3, [r0, #4]
    cmpeq   r3, #0
    moveq   r0, #1
    bxeq    lr
3:  mov     r0, #0
    bx      lr

copy:                               @ (dst, src) -> r0 = dst's terminating NUL
1:  ldrb    r2, [r1], #1
    strb    r2, [r0], #1
    cmp     r2, #0
    bne     1b
    sub     r0, r0, #1
    bx      lr

    .align 2
    .ltorg
gamma_hdr:                          @ first 24 bytes of the stock GAMMA table (FINDINGS)
    .word   0x0E, 0x410, 0x1D0, 0x410, 15, 0x800
s_dir:    .asciz "\\PROFILES"
s_dirsep: .asciz "\\PROFILES\\"
s_ext:    .asciz ".LUT"
s_rb:     .asciz "rb"
    .align 2
fmt_shots:  .asciz "Shots %u   Battery %s"
s_star:     .asciz "* ON"
s_builtin:  .asciz "Built-in"
s_unknown:  .asciz "LUT unknown"
s_foot_s:   .asciz "< Profiles    INFO Exit"
s_foot_empty: .asciz "> Stats    INFO Exit"
s_foot_l:   .asciz "SET Apply    > Stats    INFO Exit"
s_none:     .asciz "No LUTs in /PROFILES"
    .align 2
@ ---- bf_memtest2 entry (0x2B0E0): kept as a stub returning 0
    .org    0x2B0E0 - BASE
    mov     r0, #0
    bx      lr

@ ---- \PROFILES listing -> r0 = entries written to (r0 = list of MAXP x ENTRY bytes)
scan:
    push    {r4-r7, lr}
    sub     sp, sp, #260            @ name buffer (256) + attribute byte
    mov     r4, r0
    mov     r5, #0
    la      r0, s_dir
    fcall   OPENDIR
    movs    r6, r0
    mvneq   r5, #0                 @ directory unavailable
    beq     9f
1:  cmp     r5, #MAXP
    bhs     8f
    mov     r0, r6
    fcall   READDIR
    movs    r7, r0
    beq     8f
    mov     r1, sp
    fcall   GETNAME
    mov     r0, r7
    add     r1, sp, #256
    fcall   GETATTR
    ldrb    r0, [sp, #256]
    tst     r0, #0x16               @ directory, hidden, system: skip
    bne     1b
    mov     r0, r7
    fcall   GETSIZE
    ldr     r1, =GAMMA_SIZE
    cmp     r0, r1
    bne     1b
    mov     r0, sp
    mov     r1, #ENTRY
    mul     r1, r5, r1
    add     r1, r4, r1
    lcall   take_name
    cmp     r0, #0
    addne   r5, r5, #1
    b       1b
8:  mov     r0, r6
    fcall   CLOSEDIR
9:  mov     r0, r5
    add     sp, sp, #260
    pop     {r4-r7, pc}

@ ---- Picture profile content (+0x4C)
list_paint:                         @ (this)
    push    {r4-r8, lr}
    ldr     r6, =STATE
    ldrb    r5, [r6, #S_CNT]
    ldrb    r7, [r6, #S_SEL]
    add     r6, r6, #S_LIST
    cmp     r5, #0
    bne     1f
    mov     r0, #12
    mov     r1, #90
    la      r2, s_none
    ldrb    ip, [r6, #(S_RES-S_LIST)]
    cmp     ip, #0
    beq     empty_text
    la      r2, s_retry
empty_text:
    ldr     r3, =(WHITE | F3)
    lcall   text
    b       9f
1:  mov     r8, #0
2:  mov     r4, #ROWH
    mul     r4, r8, r4
    add     r4, r4, #ROW0           @ y of this row
    cmp     r8, r7
    bne     3f
    ldr     ip, =FRAME
    mov     r0, #2
    mov     r1, r4
    mov     r2, #316
    mov     r3, #ROWH
    lcall   fill
    ldr     ip, =SEL
    mov     r0, #4
    add     r1, r4, #2
    mov     r2, #312
    mov     r3, #(ROWH - 4)
    lcall   fill
3:  mov     r0, #ENTRY
    mul     r0, r8, r0
    add     r2, r6, r0
    mov     r0, #16
    mov     r1, r4
    ldr     r3, =(WHITE | F3)
    lcall   text
    ldrb    ip, [r6, #(S_MARK-S_LIST)]
    cmp     ip, r8
    bne     5f
    mov     r0, #264
    mov     r1, r4
    la      r2, s_star
    ldr     r3, =(GREEN | F3)
    lcall   text
5:  add     r8, r8, #1
    cmp     r8, r5
    blo     2b
9:  pop     {r4-r8, pc}


    .align  2
    .ltorg

    .align  2
vt_info:                            @ copy of 0xED1B8 with keys / title / content replaced
    .word   0xCD34C, 0xCD354, 0xCD35C, 0xCD364, 0x9A8D0, 0xD1E6C, 0xD1EB4, 0x9A47C
    .word   0xCD36C, 0x605AC, 0x9A8F0, BASE + (on_key - stub), 0x9ACD8, 0x9AD68, 0x9AD6C, 0x40360
    .word   0xCD370, 0xCD374, BASE + (title - stub), BASE + (content - stub), 0, 0

    .align  2
    .align 2
s_stats:    .asciz "Camera stats"
    .align 2
    .org    0x2B338 - BASE
    mov     r0, #0
    bx      lr

open_list:
    push    {r4-r6, lr}
    ldr     r4, =STATE
    mov     r0, #1
    strb    r0, [r4, #S_PAGE]
    mov     r5, #0
    strb    r5, [r4, #S_CNT]
    strb    r5, [r4, #S_SEL]
    strb    r5, [r4, #S_RES]
    mvn     r0, #0
    strb    r0, [r4, #S_MARK]
    lcall   buffer_try
    cmp     r0, #0
    moveq   r0, #R_BUSY
    beq     list_error
    add     r0, r4, #S_LIST
    lcall   scan
    mov     r6, r0
    lcall   buffer_free
    cmp     r6, #0
    movlt   r0, #R_NOFILE
    blt     list_error
    strb    r6, [r4, #S_CNT]
    ldrb    r0, [r4, #S_ACT]
    cmp     r0, #1
    popne   {r4-r6, pc}
    add     r2, r4, #S_LIST
find_active:
    cmp     r5, r6
    pophs   {r4-r6, pc}
    mov     r0, r2
    add     r1, r4, #S_NAME
compare_char:
    ldrb    r3, [r0], #1
    ldrb    ip, [r1], #1
    cmp     r3, ip
    bne     next_name
    cmp     r3, #0
    bne     compare_char
    strb    r5, [r4, #S_SEL]
    strb    r5, [r4, #S_MARK]
    pop     {r4-r6, pc}
next_name:
    add     r5, r5, #1
    add     r2, r2, #ENTRY
    b       find_active
list_error:
    strb    r0, [r4, #S_RES]
    pop     {r4-r6, pc}

buffer_try:
    ldr     r0, =P_FILEBUF
    ldr     r0, [r0]
    mov     r1, #0
    ldr     pc, =BUF_TRY
buffer_free:
    ldr     r0, =P_FILEBUF
    ldr     r0, [r0]
    ldr     pc, =BUF_FREE
    .ltorg
batt:
    .word   b0 - batt, b1 - batt, b2 - batt, b3 - batt, b4 - batt, b5 - batt

b0:       .asciz "Empty"
b1:       .asciz "Almost empty"
b2:       .asciz "Half"
b3:       .asciz "Almost full"
b4:       .asciz "Full"
b5:       .asciz "Unknown"
    .align  2

    .align  2
s_retry:    .asciz "Press SET to retry"
s_nodata:   .asciz "Body data unavailable"
    .align 2
@ ---- bf_checktrans entry (0x2B4B0): kept as a stub returning 0
    .org    0x2B4B0 - BASE
    mov     r0, #0
    bx      lr

@ ---- load the selected entry into the Blackfin's GAMMA table; result -> STATE+S_RES
load:
    push    {r4-r9, lr}
    sub     sp, sp, #36
    ldr     r8, =STATE
    ldrb    r9, [r8, #S_SEL]
    ldrb    r0, [r8, #S_CNT]
    cmp     r9, r0
    movhs   r4, #R_NOFILE
    bhs     10f
    mov     r0, #ENTRY
    mul     r1, r9, r0
    add     r9, r8, #S_LIST
    add     r9, r9, r1              @ the name shown when the menu was opened
    mov     r0, sp                  @ path: \PROFILES\NAME.LUT
    la      r1, s_dirsep
    lcall   copy
    mov     r1, r9
    lcall   copy
    la      r1, s_ext
    lcall   copy
    lcall   buffer_try
    movs    r5, r0
    moveq   r4, #R_BUSY
    beq     10f
    mov     r0, sp
    la      r1, s_rb
    fcall   FOPEN
    movs    r6, r0
    moveq   r4, #R_NOFILE
    beq     9f
    fcall   FSIZE
    ldr     r7, =GAMMA_SIZE
    cmp     r0, r7
    movne   r4, #R_BADFILE
    bne     8f
    mov     r0, r6
    mov     r1, r5
    mov     r2, r7
    fcall   FREAD
    cmp     r0, r7
    movne   r4, #R_BADFILE
    bne     8f
    la      r0, gamma_hdr           @ header check
    mov     r1, #0
1:  ldr     r2, [r0, r1]
    ldr     r3, [r5, r1]
    cmp     r2, r3
    movne   r4, #R_BADFILE
    bne     8f
    add     r1, r1, #4
    cmp     r1, #24
    blo     1b
    mov     r4, #0                  @ file ok: send after closing it
8:  mov     r0, r6
    fcall   FCLOSE
    cmp     r4, #0
    bne     9f
    @ Same open and two offset writes as the stock GAMMA upload. Its wrapper
    @ discards the close result. Keep both the write status and the close status.
    mov     r0, #GAMMA_LUT
    mov     r1, #1
    mov     r2, r7
    mov     r3, r5
    fcall   BF_OPEN
    movs    r6, r0
    movmi   r4, #R_SENDFAIL
    bmi     9f
    mov     r1, r5
    mov     r2, #0
    mov     r3, #CHUNK
    fcall   BF_WRITE
    cmp     r0, #0
    blt     finish_transfer
    mov     r0, r6
    add     r1, r5, #CHUNK
    mov     r2, #CHUNK
    sub     r3, r7, #CHUNK
    fcall   BF_WRITE
finish_transfer:
    mov     r4, r0
    mov     r0, r6
    fcall   BF_CLOSE
    orrs    r0, r0, r4              @ either negative result invalidates the active mark
    movge   r4, #R_OK
    movlt   r4, #R_SENDFAIL
9:  ldr     r0, =P_FILEBUF
    ldr     r0, [r0]
    fcall   BUF_FREE
10: strb    r4, [r8, #S_RES]
    cmp     r4, #R_SENDFAIL
    moveq   r0, #2
    strbeq  r0, [r8, #S_ACT]
    mvneq   r0, #0
    strbeq  r0, [r8, #S_MARK]
    cmp     r4, #R_OK
    bne     11f
    ldrb    r0, [r8, #S_SEL]
    strb    r0, [r8, #S_MARK]
    mov     r0, #1
    strb    r0, [r8, #S_ACT]
    add     r0, r8, #S_NAME
    mov     r1, r9
    lcall   copy                    @ <= 8 characters + NUL into the 11-byte field
11: add     sp, sp, #36
    pop     {r4-r9, pc}

    .align  2
    .ltorg

fmt_body:   .asciz "Temp %d C   Lens code %u"
    .align 2
results:                            @ result -> text (absolute addresses), 0 unused
    .word   BASE + (s_hint - stub), BASE + (r_ok - stub), BASE + (r_nofile - stub), BASE + (r_badfile - stub)
    .word   BASE + (r_busy - stub), BASE + (r_sendfail - stub)
s_hint:     .asciz "Profiles"
r_ok:       .asciz "Applied"
r_nofile:   .asciz "Not found"
r_badfile:  .asciz "Bad file"
r_busy:     .asciz "Busy"
r_sendfail: .asciz "Retry SET"

    .align 2
