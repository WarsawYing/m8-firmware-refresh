"""Exercise the linked JPEG tile and guarded LUT path without a camera."""
from itertools import product
from struct import pack
import unicorn as uc
from unicorn.arm_const import (
    UC_CPU_ARM_PXA270, UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R5,
    UC_ARM_REG_R11, UC_ARM_REG_LR, UC_ARM_REG_SP, UC_ARM_REG_PC,
)
from profiles import shift, LOW, STANDARD

SP = 0x310000
TILE = 0x5d000000


def device(pxa):
    cpu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_PXA270)
    cpu.mem_map(0x20000, 0xe0000, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    cpu.mem_write(0x20000, pxa)
    cpu.mem_map(SP - 4096, 4096)
    cpu.mem_map(0x153000, 4096, uc.UC_PROT_READ)
    return cpu


def run(cpu, start, stop, args, saved=None):
    regs = {i: i * 333 for i in range(UC_ARM_REG_R4, UC_ARM_REG_R11 + 1)}
    regs.update(saved or {})
    regs[UC_ARM_REG_SP] = SP
    for key, val in regs.items():
        cpu.reg_write(key, val)
    for i, arg in enumerate(args):
        cpu.reg_write(UC_ARM_REG_R0 + i, arg)
    cpu.reg_write(UC_ARM_REG_LR, stop)
    cpu.emu_start(start, stop, count=22000)
    assert cpu.reg_read(UC_ARM_REG_PC) == stop
    assert all(cpu.reg_read(k) == v for k, v in regs.items())
    return cpu.reg_read(UC_ARM_REG_R0)


def check_tile(pxa):
    cpu = device(pxa)
    strip, context = 0x400000, 0x500000
    cpu.mem_map(strip, 0x20000, uc.UC_PROT_READ)
    cpu.mem_map(context, 0x2000, uc.UC_PROT_READ)
    cpu.mem_map(TILE, 4096)
    cpu.mem_write(strip, bytes([160, 160, 128, 128]) * (3936 * 8))
    # Synthetic point (5, 3), vertical line at x=5, and a mismatched stripe.
    for kind in ('empty', 'point', 'line', 'wrong stripe'):
        state = bytearray(512)
        state[:4] = pack('<I', strip)
        if kind == 'line':
            state[44:56] = pack('<III', 1, 0, 1)
            state[440:448] = pack('<4H', 5, 0, 31, 0)
        elif kind != 'empty':
            state[44:60] = pack('<IIIHH', 1, 1, 0, 5, 3)
        cpu.mem_write(0x153800, bytes(state))
        cpu.mem_write(TILE, bytes([99]) * 4096)
        run(cpu, 0x252a5, 0xdead0, (context, strip + int(kind == 'wrong stripe'), 0))
        expected = bytearray([99]) * 4096
        for row in (range(8) if kind == 'line' else [3] if kind == 'point' else []):
            for sample, value in [(5, 32), (130, 0), (194, 0)]:
                pos = (sample + row * 8) * 2
                expected[pos:pos+2] = pack('<h', value)
        assert cpu.mem_read(TILE, 4096) == expected, kind
    print('PASS JPEG point, line, empty map and wrong stripe')


def check_transfer(pxa, folder, tables):
    import numpy as np
    cpu = device(pxa)
    buf = 0x200000
    cpu.mem_map(buf, 32768)
    cpu.mem_map(0x400000, 0x60000, uc.UC_PROT_READ)
    cpu.mem_write(0xd421c, pack('<II', 0x400000, 0x420000))
    cpu.mem_map(0x178000, 4096, uc.UC_PROT_READ)
    cpu.mem_write(0x178a48, pack('<I', 1))

    def watch(cpu, access, addr, size, value, data):
        assert (SP-512 <= addr <= SP-size or
                buf+STANDARD.start <= addr <= buf+STANDARD.stop-size), hex(addr)
    cpu.hook_add(uc.UC_HOOK_MEM_WRITE, watch)
    default = (folder / 'DEFAULT.LUT').read_bytes()
    for name in tables:
        data = (folder / name).read_bytes()
        pair = np.frombuffer(data[STANDARD], '<i2').reshape(2, 3, 3)
        for a, g, mono in product(range(-4, 5), range(-4, 5), (0, 2)):
            cpu.mem_write(0x1531fc+125, bytes([(a & 15) | ((g & 15) << 4), mono, 0]))
            cpu.mem_write(buf, data)
            # After successful file read r4 is zero. Stop before the DSP call.
            assert run(cpu, 0x2b5a8, 0x2b5ac, (), {UC_ARM_REG_R4: 0, UC_ARM_REG_R5: buf}) == 1
            expected = bytearray(data)
            expected[STANDARD] = default[LOW] if mono else shift(pair, a, g).astype('<i2').tobytes()
            assert cpu.mem_read(buf, len(data)) == expected
    print('PASS', len(tables)*162, 'guarded colour and monochrome payloads')
