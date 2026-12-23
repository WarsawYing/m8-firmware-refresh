"""Run all v1.2 PLAY assertions and exercise the installed M8-D review hook.

Only the supplied directory is read. The v1.2 fixture models the preview
surface, storage, file parsing and window manager. ARM runs the review gate,
list traversal, deletion decisions, completion handler and PLAY selector.
"""
from itertools import product
from struct import pack, unpack_from
from unittest.mock import patch
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_PC
from refresh12 import play
from refresh13.verify13 import device, run


def exercise(pxa):
    check_top(pxa)
    check_eyepiece(pxa)
    emulators = []

    class Candidate(play.em.Emu):
        def __init__(self, pxa, *args, **kwargs):
            super().__init__(pxa, *args, **kwargs)
            self.real.append((0xd5dd4, 0xd5df0))
            emulators.append(self)

    with patch.object(play.em, 'Emu', Candidate):
        play.exercise(pxa)
    e, = emulators

    # Reuse that fixture and its completed long-exposure group. The 0xC
    # message field is the independent force flag at 0x4310c and 0x43194.
    app, settings = e.u32(0xd4220), e.u32(0xd4230)
    obj, base, msg = e.u32(e.u32(0x699b8)), 0x901000, 0x1081000
    assert obj == 0x900000
    copies, selected = [], []
    e.stubs[0xb3f78] = lambda cpu, dst, src, n: copies.append(n)
    e.stubs[0x441d8] = lambda cpu, app, i, _: selected.append(i)
    # Unicorn hooks see emulated instructions only, not fixture initialization.
    writes = []
    def track(uc, access, address, size, value, user):
        writes.append((address, size, value))
    e.uc.hook_add(UC_HOOK_MEM_WRITE, track, begin=settings, end=settings+0x1c+79)
    e.uc.hook_add(UC_HOOK_MEM_WRITE, track, begin=0x154700, end=0x154727)
    cases = 0
    for mode, auto, force, ready in product((0, 1), (0, 1), (0, 1), range(4)):
        case = mode, auto, force, ready
        e.uc.mem_write(0x154700, bytes([mode]))
        e.uc.mem_write(settings+0x50, bytes([auto]))
        before = e.read(settings, 0x1c + 80)
        e.uc.mem_write(app+0x254b0, b'\0')
        e.w32(msg+12, force)
        e.w32(obj+44, 0xffffffff)
        for i in range(8):
            e.w32(base+164*i+0x98, 3 if i < 3 else 0)
            e.w32(base+164*i+0x8c, 1024*int(i < ready))
        copies.clear()
        selected.clear()
        preview = force or (auto and not mode)
        assert e.call(0x43100, app, msg) == 0, case
        assert copies == ([0x38400, 0x8c] if preview else []), (case, copies)
        assert e.read(app+0x254b0, 1) == bytes([preview]), case
        assert e.read(settings, len(before)) == before, case
        assert e.call(0x43c2c, app, msg) == 0, case
        assert e.u32(obj+44) == (2 if ready == 3 else 0xffffffff), case
        e.call(0x44d24, app)
        assert selected == ([2] if ready == 3 else []), (case, selected)
        assert e.read(settings, len(before)) == before, case
        assert e.read(0x154700, 1) == bytes([mode]), case
        assert not writes, (case, writes)
        cases += 1
    assert cases == 32
    print('PASS', cases, 'normal/D, review off/on, force off/on, 0..3 completed, settings intact')


def check_top(pxa):
    cpu = device(pxa)
    state, settings = 0x154700, 0x420000
    cpu.mem_map(0x154000, 4096)
    cpu.mem_map(settings, 4096)
    cpu.mem_write(0xd4230, pack('<I', settings))
    site = 0x3784c
    op, = unpack_from('<I', pxa, site - 0x20000)
    target = site + 8 + 4 * (op & 0xffffff)
    assert op >> 24 == 0xeb and target == 0xd63f4
    assert unpack_from('<II', pxa, 0xec180-0x20000)[0] == 0xd6fb0
    assert unpack_from('<I', pxa, 0xec150-0x20000)[0] == 0xd5db0
    sent = []

    def stub(cpu, pc, size, user):
        if pc == 0x3de58:
            sent.append(cpu.reg_read(UC_ARM_REG_R2))
        value = {0x3de58: 0, 0x2c040: settings, 0xb4764: 100}[pc]
        cpu.reg_write(UC_ARM_REG_R0, value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for addr in (0x3de58, 0x2c040, 0xb4764):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=addr, end=addr)
    for i, full in enumerate([160, 320, 640, 125, 250, 386]):
        cpu.mem_write(settings + 32, pack('<H', i))
        for mode, iso, left, bad in product((0, 1), (0, 1), (386, 0, 0xffffffff), (0, 1)):
            data = bytearray(40)
            data[0], data[1], data[37] = mode, iso, bad
            # Wheel and first-contact state no longer change the shoulder display.
            data[7:9] = bytes([1, 255])
            cpu.mem_write(state, bytes(data))
            sent.clear()
            assert run(cpu, target, 0xdead0, (0x400000, 8, left)) == 0
            expected = full if iso and left == 386 and not bad else left
            assert sent == [expected], (i, mode, iso, bad, left, sent)
    print('PASS MENU targets and 144 shoulder LCD payloads with simulated transport')


def check_eyepiece(pxa):
    """Execute C1 and the display handler. Stub time and serial transport only."""
    from unicorn.arm_const import UC_ARM_REG_R1, UC_ARM_REG_R4, UC_ARM_REG_R6
    cpu = device(pxa)
    state, app, context, msg = 0x154700, 0x400000, 0x440000, 0x470000
    cpu.mem_map(0x154000, 0x30000)
    cpu.mem_map(app, 0x80000)
    cpu.mem_write(0xd4220, pack('<I', app))
    cpu.mem_write(0x17fe40, pack('<II', app, app))
    cpu.mem_write(msg + 8, pack('<III', 8, 1, 0x443134a5))
    # An ordinary battery message can extend first contact, never invent it.
    saved = {UC_ARM_REG_R4: msg, UC_ARM_REG_R6: context}
    for prior, level, held in product(range(9), range(256), (0, 255)):
        cpu.mem_write(context + 0x17e38, pack('<I', prior))
        cpu.mem_write(msg + 12, pack('<I', level))
        cpu.mem_write(state + 8, bytes([held]))
        run(cpu, 0x33744, 0x33748, (), saved)
        expected = (prior == 0 or (prior == 5 and held == 255)) and 5 <= level <= 100
        assert cpu.mem_read(state + 8, 1)[0] == 255 * expected, (prior, level, held)
        assert cpu.reg_read(UC_ARM_REG_R2) == 8
    print('PASS 4608 first-contact cases at the installed C1 hook')

    calls = []

    def stub(cpu, pc, size, user):
        if pc == 0x3de58:
            assert cpu.reg_read(UC_ARM_REG_R0) == context + 0x50c0
            assert cpu.reg_read(UC_ARM_REG_R1) == 10  # Eyepiece, not top LCD.
            calls.append(cpu.reg_read(UC_ARM_REG_R2))
        cpu.reg_write(UC_ARM_REG_R0, 100 if pc == 0xb4764 else failure)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for addr in (0x3de58, 0xb4764):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=addr, end=addr)
    handler, = unpack_from('<I', pxa, 0xef0d8 - 0x20000)
    assert handler == 0xd675c
    cpu.mem_write(msg + 12, pack('<I', 1))
    for mode, active, expiry, failure in product((0, 1), (0, 1), (100, 101), (0, 1)):
        data = bytearray(40)
        data[0], data[9], data[10] = mode, 1, 1
        data[20:24] = pack('<I', expiry)
        cpu.mem_write(state, bytes(data))
        cpu.mem_write(app + 0x2548c, pack('<H', active))
        calls.clear()
        for _ in range(2):
            assert run(cpu, handler, 0xdead0, (context, msg)) == 0
        on = active and expiry > 100
        assert calls == ([1] if on else [])
        if on:
            assert cpu.mem_read(state + 6, 1) == (b'E' if failure else b'Y')
        cpu.mem_write(state + 9, bytes(1))
        assert run(cpu, handler, 0xdead0, (context, msg)) == 0
        assert calls == ([1] + [0] * (1 + failure) if on else [])
        assert cpu.mem_read(state + 35, 1)[0] == (failure if on else 0)
    print('PASS 16 eyepiece command cases including expiry, duplicate delivery and serial errors')
