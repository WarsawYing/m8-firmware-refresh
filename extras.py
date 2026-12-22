"""Reproduce seven optional M8 profiles from locally supplied 33³ sRGB CUBEs.

Pass a directory containing the source files and the three-profile PROFILES
directory from build.py. Requires the profiles.py --fit-seed dependencies.
"""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from build import PROFILES, verify

# Source filename, source SHA-256, output SHA-256.
EXTRAS = {
    'ETERNA.LUT': ('FujiGFX50S_ETERNA_33_sRGB.cube',
        'd17e39e2795a65c477fd4b6a4300a6e6b1d64a5c52af31bae2591ec89be875ed',
        '3ba3e61aa84099906e2ca4c7508cc397950acccce05f1c14407a94ad99d47f69'),
    'FUYUNO.LUT': ('Pentax_FUYUNO_33_sRGB.cube',
        'f3ab5cb1b8f610995742d40fb76f07bab5aff44db6a897dcd8aff4c07a60a6cd',
        '55e37bd8a5f26928335681b86aafab02030fd71be755eadf6815fc9573d8b90c'),
    'HARUBENI.LUT': ('Pentax_HARUBENI_33_sRGB.cube',
        'e280cc286f93586601b8140fa2cd2e491327e8c34e352fdc11fe87b52b3cd97b',
        'c7678ca14d611c2aebb8327ae501f4c57b2cbbbccc4dbba636afafd9c48b0697'),
    'PRONEG.LUT': ('FujiGFX50S_PRO_NEG_STD_33_sRGB.cube',
        '6316874d95753bc71fb003b943eeea32f5afd493cb45647a03cb0140bedcabd4',
        'bc3f2a6e89a20ef7a24542e772314ecdde6df880f8efbcc1c3ad592f69cd80db'),
    'PROVIA.LUT': ('FujiGFX50S_PROVIA_33_sRGB.cube',
        'd276a4b01e65fb9d11d2b1ad0d53705f34c2ecf03d2eaa48b5853de135e5c5e3',
        'd9688adcb23a1a4ae7cec429169a544a584e6f99761ee505af4ec61a33458996'),
    'REALAACE.LUT': ('FujiGFX100II_REALA_ACE_33_sRGB.cube',
        '471629e8134844959f7c430d726d52c51c409730e073fd2ea999ccb4d39f079f',
        '664df37ed7f3a7bfd2c37fd190df7a531b6b47d6ad109d36e31f9c017cb919f4'),
    'VELVIA.LUT': ('FujiGFX50S_VELVIA_33_sRGB.cube',
        'a65f6a9e5323fb36ae3b0e28586e816afcdc0c5769fc62a6db215fb67e9a6e01',
        '8ec82689ab0be5aec980fc022743afbdc1d8cc3cf5cd93141b3ecdf5a2a6dad4'),
}


def generate(root, output):
    for name, digest in PROFILES.items():
        verify((output / name).read_bytes(), digest, name)
    for name in EXTRAS:
        target = output / name
        if target.exists() or target.is_symlink():
            raise FileExistsError(f'Output already exists: {target}')
    if not root.is_dir():
        raise ValueError(f'Not a CUBE directory: {root}')
    sources = {}
    names = {item[0] for item in EXTRAS.values()}
    for path in root.rglob('*.cube'):
        if path.name in names and path.is_file():
            if path.name in sources:
                raise ValueError(f'Multiple copies of {path.name} under CUBE_ROOT')
            sources[path.name] = path
    missing = sorted(names - sources.keys())
    if missing:
        raise ValueError('Missing CUBE files: ' + ', '.join(missing))

    # Use the exact checked input bytes. Complete all fits before adding any LUT.
    fitter = Path(__file__).resolve().with_name('profiles.py')
    with TemporaryDirectory(prefix='m8-profiles-') as tmp:
        work = Path(tmp)
        for name, digest, _ in EXTRAS.values():
            data = sources[name].read_bytes()
            verify(data, digest, name)
            (work / name).write_bytes(data)
        tables = {}
        for name, (source, _, expected) in EXTRAS.items():
            print(f'Fitting {source} -> {name}', flush=True)
            subprocess.run([sys.executable, '-B', fitter, work / source, work / name,
                            '--base', output / 'DEFAULT.LUT', '--fit-seed'],
                           check=True, stdout=subprocess.DEVNULL)
            tables[name] = (work / name).read_bytes()
            verify(tables[name], expected, name)

    for name, data in tables.items():
        target = output / name
        with target.open('xb') as stream:
            stream.write(data)
        verify(target.read_bytes(), EXTRAS[name][2], name)
        print(f'{EXTRAS[name][2]}  {target}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog='Required files (subdirectories allowed):\n' +
               '\n'.join(row[0] for row in EXTRAS.values()),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('cube_root', metavar='CUBE_ROOT', type=Path)
    parser.add_argument('output', metavar='OUTPUT_DIR', type=Path,
                        help='existing PROFILES directory with the three core LUTs')
    args = parser.parse_args()
    try:
        generate(args.cube_root, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
