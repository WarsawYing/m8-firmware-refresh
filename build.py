"""Build M8 Firmware Refresh ver1.4 MENU R2 from a local Leica M8 2.014 update."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
STOCK_SHA = '99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0'
BASE_SHA = '4359b04b41dd81761730e79fde3b46a09044e908c55cdc56cd8d8add3288e905'
SELECTOR_SHA = '10db8abada124a61bd9876f2458f90a635a0448feb77b87308c509d1404b4048'
VER1_SHA = 'da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7'

R1_SHA = 'b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31'
E5_SHA = 'dbd3c8e41ae3bfd1f975c2a5743eaaa2dc3a7fec15e7b6e9651cec4b7fc59250'
RELEASE_SHA = 'f3996668cd24afc8751a0d7017134b8a6d8da77ed729bfa9fc8d3a4240e5c2ee'
SLOT_SHA = '9e260bf5fb8fc4effb4010fcf8fe4d626ea409052aaa50f664564bd7933b3904'
PROFILES = {
    'DEFAULT.LUT': '0410646d30d697cd3d6f728c9d39ae7df248c135c03d9b319356ebfe0e6c9187',
    'KODACHRM.LUT': '79c4bee2f4085c163cccbdca83bd30d39c43b9cc57d91a1dd76e4e11bc52da8c',
    'PORTRA16.LUT': 'b00a8f3f9286afd1e6f0465a3983459490ecc83778e12511a07b30443c02ac72',
}


def verify(data, expected, label):
    actual = sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f'{label}: expected SHA-256 {expected}, got {actual}')


def run_build(stock, work, output):
    # The component builders resolve several inputs relative to their source.
    # Stage them together so intermediates never depend on an earlier build.
    for directory in ('firmware_patch', 'upstream'):
        shutil.copytree(ROOT / directory, work / directory,
                        ignore=shutil.ignore_patterns('__pycache__'))
    sys.path.insert(0, str(work / 'firmware_patch'))
    import build_candidate
    import build_v3
    import build_quick
    import wb_card_trial

    build_candidate.STOCK.parent.mkdir(parents=True)
    build_candidate.STOCK.write_bytes(stock)
    base_dir = work / 'build'
    base_dir.mkdir()
    base_file = base_dir / 'upstream-base.upd'
    _, base = build_candidate.upstream.build_file(
        stock, 'dng', screen='profiles', dial=True, meta=True
    )
    verify(base, BASE_SHA, 'DNG and profile base')
    base_file.write_bytes(base)

    colour = work / 'upstream' / 'LeicaM8-mod'
    colour_stock = colour / 'firmware' / 'stock' / 'm8-2_014.upd'
    colour_stock.parent.mkdir(parents=True)
    colour_stock.write_bytes(stock)
    colour_tool = [sys.executable, '-B', str(colour / 'tools' / 'm8lut.py')]
    subprocess.run([
        *colour_tool, 'build', '--base', str(base_file),
        '--adobe', 'SFL_Kodachrome_64', '--eci', 'SFL_Portra_160_Endura',
        '--bw', 'srgb', '--raw-default', '--out', build_candidate.CURRENT.name,
    ], check=True)
    shutil.move(colour / 'build' / build_candidate.CURRENT.name, build_candidate.CURRENT)

    selector = build_candidate.build()
    verify(selector, SELECTOR_SHA, 'Profile selector and rear dial')
    build_v3.V2.write_bytes(selector)
    wb_card_trial.V3.write_bytes(build_v3.candidate())
    update, _, _ = build_quick.candidate()
    verify(update, VER1_SHA, 'M8 Firmware Refresh ver1')

    # Reuse the unchanged entry assembly with the new C implementation.
    patch_dir = work / 'refresh12'
    patch_dir.mkdir()
    for file in ('quick_controls.c', 'build12.py'):
        shutil.copyfile(ROOT / 'refresh12' / file, patch_dir / file)
    shutil.copyfile(work / 'firmware_patch/quick_entry.s', patch_dir / 'quick_entry.s')
    sys.path.insert(0, str(patch_dir))
    import build12
    update, meta = build12.build(update, stock)
    verify(update, R1_SHA, 'M8 Firmware Refresh ver1.2 R1')

    from refresh13 import build13
    from refresh13.e4 import build4
    from refresh13.e5 import build5
    update, meta = build13.build(update, meta)
    update, meta = build4.build(update, meta)
    update, meta = build5.build(update, meta)
    verify(update, E5_SHA, 'M8 Firmware Refresh ver1.3 E5')
    from refresh14 import build14
    update = build14.build(update, meta)
    verify(update, RELEASE_SHA, 'M8 Firmware Refresh ver1.4 MENU R2')

    profiles = output / 'PROFILES'
    profiles.mkdir(parents=True)
    (output / 'M8-2_014.UPD').write_bytes(update)
    (profiles / 'DEFAULT.LUT').write_bytes(wb_card_trial.base_table(None))
    for name, look in (('KODACHRM', 'SFL_Kodachrome_64'), ('PORTRA16', 'SFL_Portra_160_Endura')):
        subprocess.run([
            *colour_tool, 'lut', '--from', str(output / 'M8-2_014.UPD'),
            '--name', name, '--srgb', look,
        ], check=True)
        # Preserve fixed monochrome in the sRGB Low pair (matrix IDs 10 and 11).
        table = bytearray((colour / 'build' / 'PROFILES' / f'{name}.LUT').read_bytes())
        low = slice(0x1d0 + 10 * 18, 0x1d0 + 12 * 18)
        table[low] = (profiles / 'DEFAULT.LUT').read_bytes()[low]
        (profiles / f'{name}.LUT').write_bytes(table)

    manifest = [f'{RELEASE_SHA}  M8-2_014.UPD']
    for filename, expected in PROFILES.items():
        verify((profiles / filename).read_bytes(), expected, filename)
        manifest.append(f'{expected}  PROFILES/{filename}')
    # Blank, body-independent map records. Never write directly to an SD card.
    from struct import pack
    from zlib import crc32
    slot = pack('<4sII', b'M8P3', 1, 0) + bytes(428)
    slot += pack('<I', crc32(slot))
    verify(slot, SLOT_SHA, 'empty JPEG correction slot')
    (output / 'BlankSlots').mkdir()
    for name in ('M8PIXEL0.M13', 'M8PIXEL1.M13'):
        (output / 'BlankSlots' / name).write_bytes(slot)
        manifest.append(f'{SLOT_SHA}  BlankSlots/{name}')
    (output / 'SHA256SUMS').write_text('\n'.join(manifest) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stock', type=Path, help='local Leica M8 2.014 update file')
    parser.add_argument('--output', type=Path, default=Path('build/ver1.4'),
                        help='new directory for the update and SD card profiles')
    args = parser.parse_args()
    source = args.stock.read_bytes()
    verify(source, STOCK_SHA, 'Original Leica M8 2.014')
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        parser.error(f'output already exists: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.m8-build-', dir=output.parent) as tmp:
        work = Path(tmp)
        result = work / 'ver1.4'
        run_build(source, work, result)
        if output.exists() or output.is_symlink():
            parser.error(f'output already exists: {output}')
        result.rename(output)
    print(f'{RELEASE_SHA}  {output / "M8-2_014.UPD"}')


if __name__ == '__main__':
    main()
