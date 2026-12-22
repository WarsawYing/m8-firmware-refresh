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
    emulators = []

    class Candidate(play.em.Emu):
        def __init__(self, pxa, *args, **kwargs):
            super().__init__(pxa, *args, **kwargs)
            self.real.append((0xd7824, 0xd7840))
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
    assert op >> 24 == 0xeb and target == 0xd784c
    assert unpack_from('<II', pxa, 0xec180-0x20000)[0] == 0xd6d98
    assert unpack_from('<I', pxa, 0xec150-0x20000)[0] == 0xd7800
    sent = []

    def stub(cpu, pc, size, user):
        if pc == 0x3de58:
            sent.append(cpu.reg_read(UC_ARM_REG_R2))
        value = {0x3de58: 0, 0x2c040: settings, 0xb4764: 100}[pc]
        cpu.reg_write(UC_ARM_REG_R0, value)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for addr in (0x3de58, 0x2c040, 0xb4764):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=addr, end=addr)
    for i, (full, hint) in enumerate(zip([160, 320, 640, 125, 250, 386],
                                          [16, 32, 64, 12, 25, 386])):
        cpu.mem_write(settings + 32, pack('<H', i))
        for mode, iso, flash, peek, left, expected in [
                (0, 0, 0, 0, 386, 386), (0, 1, 0, 0, 386, full),
                (1, 1, 1, 0, 386, hint), (1, 1, 0, 1, 386, 386),
                (1, 0, 0, 1, 386, full), (1, 1, 0, 0, 0, 0)]:
            data = bytearray(40)
            data[0], data[1], data[7], data[8] = mode, iso, flash, peek
            data[20:24] = pack('<I', 500)
            cpu.mem_write(state, bytes(data))
            sent.clear()
            assert run(cpu, target, 0xdead0, (0x400000, 8, left)) == 0
            assert sent == [expected], (i, mode, iso, flash, peek, sent)
    print('PASS MENU targets and 36 LCD payloads with simulated profile, clock and transport')
