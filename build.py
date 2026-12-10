"""Build M8 Firmware Refresh ver1 from a local Leica M8 2.014 update."""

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
RELEASE_SHA = 'da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7'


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
    verify(update, RELEASE_SHA, 'M8 Firmware Refresh ver1')

    profiles = output / 'PROFILES'
    profiles.mkdir(parents=True)
    (output / 'M8-2_014.UPD').write_bytes(update)
    (profiles / 'DEFAULT.LUT').write_bytes(wb_card_trial.base_table(None))
    for name, look in (('KODACHRM', 'SFL_Kodachrome_64'), ('PORTRA16', 'SFL_Portra_160_Endura')):
        subprocess.run([
            *colour_tool, 'lut', '--from', str(output / 'M8-2_014.UPD'),
            '--name', name, '--srgb', look,
        ], check=True)
        shutil.move(colour / 'build' / 'PROFILES' / f'{name}.LUT', profiles / f'{name}.LUT')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stock', type=Path, help='local Leica M8 2.014 update file')
    parser.add_argument('--output', type=Path, default=Path('build/ver1'),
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
        result = work / 'ver1'
        run_build(source, work, result)
        if output.exists() or output.is_symlink():
            parser.error(f'output already exists: {output}')
        result.rename(output)
    print(f'{RELEASE_SHA}  {output / "M8-2_014.UPD"}')


if __name__ == '__main__':
    main()
