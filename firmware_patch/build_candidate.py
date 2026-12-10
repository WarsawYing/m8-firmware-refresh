"""Build the M8 2.014 picker and EV/ISO update from verified local inputs."""

from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'upstream/gasdevmco-v0.9.0'
sys.path.insert(0, str(UPSTREAM / 'tools'))

import m8_asm
import m8_dngpatch as upstream

STOCK = ROOT / 'firmware/stock/m8-2_014.upd'
CURRENT = ROOT / 'build/m8-2_014-dng14-kodachrome-portra-bw.upd'
CURRENT_SHA = 'fd40a6f080ec8704ffe047e571b1605ff7f16bbc4d57c276a863a3c7ecfc0f91'
ISO_BASE_SHA = 'cf965505725f1f82077772bcd09d23c517d0293cfdd64290cae2e4da003986b1'
PICKER_SOURCE = Path(__file__).with_name('m8_infopicker.s')
CHECK_DIR = ROOT / 'build/firmware-v2-check'
DIAL_REGIONS = ('eviso', 'evkey', 'evheld', 'evtimer')


def digest(data):
    return sha256(data).hexdigest()


def build(picker_source=PICKER_SOURCE):
    current = CURRENT.read_bytes()
    if digest(current) != CURRENT_SHA:
        raise SystemExit('Unexpected current firmware SHA-256')
    _, iso_base = upstream.build_file(
        STOCK.read_bytes(), 'dng', screen='profiles', dial='iso', meta=True
    )
    if digest(iso_base) != ISO_BASE_SHA:
        raise SystemExit(f'Unexpected EV/ISO base SHA-256: {digest(iso_base)}')
    pos, size = upstream.find_lump(current, b'PXA')
    if (pos, size) != upstream.find_lump(iso_base, b'PXA'):
        raise SystemExit('The firmware files have different PXA layouts')

    def span(name):
        lo, hi = upstream.REGIONS[name]
        return pos + lo - upstream.PXA_BASE, pos + hi - upstream.PXA_BASE

    candidate = bytearray(current)
    for region in DIAL_REGIONS:
        lo, hi = span(region)
        candidate[lo:hi] = iso_base[lo:hi]

    picker = m8_asm.assemble(str(picker_source))
    lo, hi = span('bfmem')
    room = hi - lo - len(picker)
    if room < 0 or room % len(upstream.UDF):
        raise SystemExit('New LUT selector does not fit its firmware region')
    for va in (0x2ABD0, 0x2B0E0, 0x2B338, 0x2B4B0):
        offset = va - upstream.REGIONS['bfmem'][0]
        if picker[offset:offset + 8] != bytes.fromhex('0000a0e31eff2fe1'):
            raise SystemExit(f'Expected debug command stub at {va:#x}')
    candidate[lo:hi] = picker + upstream.UDF * (room // len(upstream.UDF))

    allowed = {*DIAL_REGIONS, 'bfmem'}
    errors = upstream.region_violations(current, candidate, pos, size, allowed)
    if errors:
        raise SystemExit(f'Unexpected firmware changes: {errors}')
    return bytes(candidate)


if __name__ == '__main__':
    output = Path(sys.argv[1]) if len(sys.argv) == 2 else CHECK_DIR / 'candidate.upd'
    output.parent.mkdir(parents=True, exist_ok=True)
    data = build()
    with output.open('xb') as handle:
        handle.write(data)
    print(f'{digest(data)}  {output}')
