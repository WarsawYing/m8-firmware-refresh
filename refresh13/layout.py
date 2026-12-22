"""Retired diagnostic commands and the ARM ELF linker used by the JPEG patch."""
import os
import shutil
from pathlib import Path

ROOMS = [
    (0x25a08, 540), (0x2782c, 456), (0x29ef8, 444),
    (0x25850, 440), (0x26bec, 428), (0x2529c, 368), (0x29cf0, 280),
    (0x27494, 272), (0x270ec, 268), (0x26ae4, 264), (0x296d0, 256),
    (0x27b74, 256), (0x29e08, 240), (0x25d78, 212), (0x25fc4, 208),
    (0x2953c, 192), (0x2b6e8, 188), (0x28824, 188), (0x279f4, 180),
    (0x25e4c, 180), (0x28394, 168), (0x26304, 160), (0x257b8, 152),
    (0x29420, 148), (0x25f30, 148), (0x26154, 140), (0x294b4, 136),
    (0x27c74, 136), (0x27af4, 128), (0x29104, 124), (0x2843c, 120),
    (0x295fc, 116), (0x298b0, 112), (0x27f4c, 108), (0x287bc, 104),
    (0x28040, 100), (0x29670, 96), (0x2a174, 96), (0x26284, 92),
    (0x284b4, 68), (0x26118, 60),
]
STUB = bytes.fromhex('0000a0e31eff2fe1')


def arm_linker():
    linker = os.getenv('ARM_LD') or shutil.which('ld.lld')
    if linker:
        return linker
    paths = sorted((Path.home() / '.rustup/toolchains').glob('stable-*/lib/rustlib/*/bin/gcc-ld/ld.lld'))
    if not paths:
        raise RuntimeError('Set ARM_LD to an ELF-capable ld.lld')
    return str(paths[0])
