"""Rebuild the INFO picker against the verified v2 release."""

from build_candidate import ROOT, build, digest, upstream
from pathlib import Path

SOURCE = Path(__file__).with_name('m8_infopicker_v3.s')
V2 = ROOT / 'build/m8-2_014-dng14-film-lut-ev-iso-v2.upd'
OUT = ROOT / 'build/v3-check'
CANDIDATE = OUT / 'candidate.bin'


def candidate():
    base = V2.read_bytes()
    if digest(base) != '10db8abada124a61bd9876f2458f90a635a0448feb77b87308c509d1404b4048':
        raise ValueError('Unexpected v2 image')
    data = build(SOURCE)
    pos, size = upstream.find_lump(base, b'PXA')
    if len(base) != len(data) or upstream.region_violations(base, data, pos, size, {'bfmem'}):
        raise ValueError('Changes outside the picker')
    return data


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    data = candidate()
    if CANDIDATE.exists() and data != CANDIDATE.read_bytes():
        raise SystemExit('A different test build exists')
    if not CANDIDATE.exists():
        with CANDIDATE.open('xb') as out:
            out.write(data)
    print(digest(data), CANDIDATE)
