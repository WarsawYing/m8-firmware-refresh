"""Generate a reversible matrix-reload test for the v3 INFO profile picker."""

import argparse
from hashlib import sha256
from pathlib import Path
import struct
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'upstream/LeicaM8-mod/tools'))
import m8lut

V3 = ROOT / 'build/m8-2_014-dng14-film-lut-ev-iso-v3.upd'
V3_SHA = '1cc8710f7e7a1c0222d40fbc4be424ed6c6a117be03964a6e2a4d92ab9965396'
TRIALS = {'ZERO': (0, 0), 'AMBER4': (4, 0), 'BLUE4': (-4, 0),
          'GREEN4': (0, 4), 'MAGENTA4': (0, -4)}


def base_table(profile):
    firmware = V3.read_bytes()
    if sha256(firmware).hexdigest() != V3_SHA:
        raise ValueError('Unexpected v3 image')
    luts, _ = m8lut.wad(firmware)['LUTS']
    start, size = m8lut.wad(firmware, luts)['GAMMA']
    base = firmware[start:start + size]
    if profile is None:
        return base
    data = profile.read_bytes()
    if len(data) != len(base) or data[:m8lut.MAT_OFF] != base[:m8lut.MAT_OFF]:
        raise ValueError('Unexpected M8 GAMMA header or length')
    return data


def shifted(base, amber, green):
    # Only the two sRGB Standard colour variants change. B&W and curves keep
    # the original look, so brightness curves cannot explain a hue difference.
    out = bytearray(base)
    gains = (2 ** ((amber - green) / 32), 1, 2 ** ((-amber - green) / 32))
    for index in (14, 15):
        off = m8lut.MAT_OFF + 18 * index
        values = struct.unpack_from('<9h', base, off)
        result = [round(v * gains[i % 3]) for i, v in enumerate(values)]
        if not all(-32768 <= v <= 32767 for v in result):
            raise ValueError('Shift exceeds the M8 Q13 matrix range')
        struct.pack_into('<9h', out, off, *result)
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--profile', type=Path, help='Use an existing card look as the zero point')
    args = parser.parse_args()
    base = base_table(args.profile)
    # Build all entries before opening the destination.
    tables = {k: shifted(base, *v) for k, v in TRIALS.items()}
    with ZipFile(args.output, 'x') as archive:
        for name, data in tables.items():
            entry = ZipInfo(f'PROFILES/{name}.LUT', (2026, 1, 1, 0, 0, 0))
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    print(args.output)


if __name__ == '__main__':
    main()
