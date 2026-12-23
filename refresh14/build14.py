"""Build the M8-D and native MENU changes on a freshly generated 1.3 E5."""
from pathlib import Path
import subprocess
import tempfile

from refresh13.build13 import q, layout, check, word, FILE

HERE = Path(__file__).resolve().parent
BASE = 0x20000  # PXA load address
INPUT_SHA = 'dbd3c8e41ae3bfd1f975c2a5743eaaa2dc3a7fec15e7b6e9651cec4b7fc59250'
OUTPUT_SHA = 'b24197fa1342300a1d6537543301cdbc977e1425ca3b3eb2123d54631597a5f0'
# SHA-256 of the concatenated 2.014 spans below, in ascending address order.
RETIRED_SHA = '768cae6d2911fc83319b3ea98801f4b4535965dbbbe4cc6db9d40ae16db19bc5'

FLAGS=['--target=armv5te-none-eabi','-march=armv5te']
CFLAGS=['-mthumb','-std=c11','-Oz','-ffreestanding','-fno-builtin','-fno-strict-aliasing',
        '-ffunction-sections','-fdata-sections','-fno-jump-tables','-fno-unwind-tables',
        '-fno-stack-protector','-Wall','-Wextra','-Werror','-fstack-usage']


# 2.014 literals referenced only by retired diagnostic code. These are PXA
# load addresses (not offsets in the UPD), all below the BSS. Preserve the
# complete offsets of live printf formats and any shared suffixes.
RETIRED = (
    (0xd59f0, 0xd5a40),
    (0xd5a68, 0xd5a88),
    (0xd5aa0, 0xd5ae8),
    (0xd5b78, 0xd5df0),
    (0xd5e28, 0xd5e68),
    (0xd5e70, 0xd5f58),
    (0xd5fd8, 0xd6008),
    (0xd6090, 0xd60b0),
    (0xd6148, 0xd6160),
    (0xd6290, 0xd6350),
    (0xd6380, 0xd6400),
    (0xd6428, 0xd6528),
    (0xd6598, 0xd6638),
    (0xd6640, 0xd6768),
    (0xd6780, 0xd67f0),
    (0xd6aa0, 0xd6bf0),
    (0xd6c30, 0xd6c48),
    (0xd6c48, 0xd6c88),
    (0xd6c90, 0xd6d88),
    (0xd6d98, 0xd6da8),
    (0xd6e58, 0xd6f40),
    (0xd6f40, 0xd6fc0),
    (0xd6fc0, 0xd71c8),
    (0xd71d8, 0xd7208),
    (0xd7220, 0xd7378),
    (0xd7398, 0xd73b8),
    (0xd73b8, 0xd73e8),
    (0xd7438, 0xd74b8),
    (0xd74f8, 0xd75c4),
    (0xd75dc, 0xd7950),
)

NATIVE = dict(
    stamp=0x8e190,
    early_next=0x44e7c,
    normal_keys=0x268bc,
    finish=0x44f8c,
    release_next=0x44544,
    review_next=0x4318c,
    applied_next=0x35500,
    scan=0x2b340,
    oldtitle=0x26084,
    oldcontent=0x288c0,
    oldkey=0x26384,
    oldtimer=0x2c608,
    gate=0x403f0,
    draw=0x2ad70,
    repaint=0x2c5c0,
    alarm14=0x8bd10,
    stop=0x8bb88,
    now=0xb4764,
    lock=0xb40e4,
    unlock=0xb4148,
    alloc=0x8b838,
    post=0x8b6f4,
    body=0x3de58,
    native_body=0x35f0c,
    evstep=0x65954,
    profile=0x2c040,
    readbody=0x3e238,
    panel=0x26844,
    bodyev=0x3e034,
    stockevdown=0x28a8c,
    stockevup=0x2a490,
    c1next=0x33748,
    prepare_stock=0x52518,
    choose_stock=0x52470,
    row_ctor=0x5631c,
    relayout=0x5955c,
    update_stock=0x530f8,
)

B, BL = 0xea000000, 0xeb000000
HOOKS = [
    (0x35368, 0xeb0022ba, 'isorc', BL),
    (0x3546c, 0xeb0022f0, 'evrc', BL),
    (0x44e78, 0xe3a03b95, 'early', B),
    (0x44ed0, 0xeaff8679, 'late', B),
    (0x44710, 0xfaff86dd, 'down', BL),
    (0x445cc, 0xeaffffdc, 'released', B),
    (0x43188, 0xe5d13034, 'review', B),
    (0x3784c, 0xeb001981, 'top', BL),
    (0x354fc, 0xe3a00000, 'applied', B),
    (0xef2b4, 0x2c608, 'timer', 0),
    (0xef0d8, 0x35f0c, 'body', 0),
    (0x2b2cc, 0x26384, 'info', 0),
    (0x2b2e8, 0x26084, 'title', 0),
    (0x2b2ec, 0x288c0, 'content', 0),
    (0x2c850, 0x28a8c, 'evclose', 0),
    (0x2c854, 0x2a490, 'evup', 0),
    (0x33744, 0xe5942008, 'c1', B),
    (0xec180, 0x52518, 'menu', 0),
    (0xec150, 0x52470, 'choose', 0),
    (0x45c40, 0xeb00352c, 'restrictions', BL),
]

# Fixed PXA section addresses keep the tested branch and literal ranges.
PLACEMENT = {
    '.text.title14': 0xd59f0,
    '.rodata.lcd_choices': 0xd5a34,
    '.text.restricted': 0xd5a68,
    '.text.value': 0xd5aa0,
    '.rodata.value.norm': 0xd5adc,
    '.text.attach14': 0xd5b78,
    '.rodata.str1.1': 0xd5cc0,
    '.text.choose_entry': 0xd5db0,
    '.text.review_entry': 0xd5dd4,
    '.text.room': 0xd5e28,
    '.text.wheel14': 0xd5e70,
    '.text.idle': 0xd5f40,
    '.text.evclose_entry': 0xd5f4c,
    '.text.valid': 0xd5fd8,
    '.text.set_hidden': 0xd5ffc,
    '.text.applied14': 0xd6090,
    '.text.released_entry': 0xd6148,
    '.text.ready': 0xd6290,
    '.text.title_entry': 0xd6338,
    '.text.timer_entry': 0xd6344,
    '.text.early_entry': 0xd6380,
    '.rodata.dark_choices': 0xd63e8,
    '.text.top_entry': 0xd63f4,
    '.text.metering': 0xd6428,
    '.text.info_entry': 0xd651c,
    '.text.cancel14': 0xd6598,
    '.text.select14': 0xd6640,
    '.text.make_row': 0xd6734,
    '.text.body_entry': 0xd675c,
    '.text.update': 0xd6780,
    '.text.available': 0xd67cc,
    '.text.info14': 0xd6aa0,
    '.text.main_menu': 0xd6b94,
    '.text.evup_entry': 0xd6bcc,
    '.text.restrictions_entry': 0xd6c30,
    '.text.c1_entry': 0xd6c48,
    '.text.evclose14': 0xd6c90,
    '.text.late_entry': 0xd6d3c,
    '.text.reset': 0xd6d98,
    '.text.request14': 0xd6e58,
    '.text.later': 0xd6ec4,
    '.text.isorc_entry': 0xd6f10,
    '.text.content_entry': 0xd6f34,
    '.text.release14': 0xd6f40,
    '.text.menu_entry': 0xd6fb0,
    '.text.content14': 0xd6fc0,
    '.text.evrc_entry': 0xd7180,
    '.text.down_entry': 0xd71a4,
    '.text.currentEV': 0xd71d8,
    '.text.notify14': 0xd71fc,
    '.text.down14': 0xd7220,
    '.text.bias': 0xd735c,
    '.text.desk': 0xd7398,
    '.text.contact_event': 0xd73b8,
    '.text.sync14': 0xd7438,
    '.text.chord14': 0xd7484,
    '.text.guard14': 0xd74f8,
    '.text.top14': 0xd757c,
    '.text.applied_entry': 0xd75b4,
    '.text.body14': 0xd75dc,
    '.text.timer14': 0xd77c4,
    '.text.setup14': 0xd78fc,
    '.text.iso': 0xd7928,
}


def branch(site, target, opcode):
    offset = target - site - 8
    check(not ((site | target) & 3) and -(1 << 25) <= offset < (1 << 25), 'ARM branch')
    return opcode | ((offset >> 2) & 0xffffff)


def link(tmp):
    # ARM function types let the linker choose BLX for Thumb callers.
    asm = tmp / 'native.s'
    asm.write_text('.syntax unified\n.arm\n' + ''.join(
        f'.global {k}\n.type {k},%function\n.set {k}, {v:#x}\n'
        for k, v in NATIVE.items()))
    objects, pieces = [], []
    for src in (asm, HERE / 'entry.s', HERE / 'mode.c'):
        obj = tmp / (src.stem + '.o')
        flags = ['-marm'] if src.suffix == '.s' else CFLAGS
        subprocess.run(['clang', *FLAGS, *flags, '-c', src, '-o', obj.name],
                       cwd=tmp, check=True)
        objects.append(obj.name)
        for name, kind, attrs, _, data, align in q.sections(obj):
            if name.startswith('.ARM.exidx'):
                continue
            check(kind == 1 and not attrs & 1 and align <= 4, name)
            size = len(data)
            if name == '.rodata.str1.1':
                size = sum((len(x) + 4) & ~3 for x in data[:-1].split(b'\0'))
            pieces.append(((size + 3) & ~3, obj.name, name))

    check(len(pieces) == len(PLACEMENT) == len(set(PLACEMENT.values())), 'layout')
    used = {}
    for size, obj, name in pieces:
        a = PLACEMENT[name]
        check(a % 4 == 0 and any(lo <= a < a + size <= hi for lo, hi in RETIRED), name)
        check(all(a + size <= k or k + v[0] <= a for k, v in used.items()), name)
        used[a] = (size, obj, name)

    lines = ['SECTIONS {']
    for a, (_, obj, name) in sorted(used.items()):
        lines.append(f'.d_{a:x} {a:#x} : SUBALIGN(4) {{ {obj}({name}) }}')
    lines += ['/DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) } }']
    (tmp / 'link.ld').write_text('\n'.join(lines))
    subprocess.run([layout.arm_linker(), '-T', 'link.ld', '--no-undefined',
                    '--entry=top_entry', '-o', 'p.elf', *objects], cwd=tmp, check=True)
    elf = tmp / 'p.elf'
    rows = subprocess.check_output(['xcrun', 'llvm-nm', str(elf)], text=True)
    symbols = {r[2]: int(r[0], 16) for line in rows.splitlines()
               if len(r := line.split()) == 3 and r[1] in ('t', 'T', 'R', 'r', 'A')}
    check(all(symbols.get(k) == v for k, v in NATIVE.items()), 'native links')
    segments = {}
    for name, kind, flags, a, data, _ in q.sections(elf):
        check(name == f'.d_{a:x}' and kind == 1 and not flags & 1, name)
        check(a in used and a not in segments and len(data) <= used[a][0], name)
        segments[a] = data
    check(segments.keys() == used.keys(), 'linked sections')
    return symbols, segments, used


def build(data: bytes, meta: dict) -> bytes:
    """Return the standard 1.4.1 image. Inputs are never modified."""
    check(q.digest(data) == INPUT_SHA == meta['sha256'], f'{FILE} E5 input')
    pos, length = q.upstream.find_lump(data, b'PXA')
    check((pos, length) == (186900, 859056), 'PXA extent')
    pxa = data[pos:pos + length]
    original = b''.join(pxa[a - BASE:b - BASE] for a, b in RETIRED)
    check(q.digest(original) == RETIRED_SHA, 'retired 2.014 literals')
    r = q.reclaim
    r.a.D, r.a.END = pxa, BASE + length
    refs = r.scan_refs()
    for lo, hi in [(0x154700, 0x154760), (0x154800, 0x1549c0)]:
        check(not any(r.refs_into(lo, hi, refs, set()).values()), f'RAM {lo:#x}')
    for addr in (0x2683c, 0x26d98):
        check(pxa[addr-BASE:addr-BASE+8] == word(0xe3a00000) + word(0xe12fff1e),
              'encoder retirement')

    out = bytearray(data)
    spans = []

    def put(a, old, new, label):
        end = a + len(new)
        start = pos + a - BASE
        check(BASE <= a < end <= BASE + length and len(old) == len(new)
              and data[start:start+len(new)] == old, f'{label} preimage {a:#x}')
        check(all(end <= lo or a >= hi for lo, hi in spans), f'{label} overlap')
        out[start:start+len(new)] = new
        spans.append((a, end))

    with tempfile.TemporaryDirectory() as folder:
        symbols, segments, used = link(Path(folder))
    title = b'M8-D     Refresh 1.4\0'
    check(sum(x.count(title) for x in segments.values()) == 1, 'setup title')
    for a, body in sorted(segments.items()):
        end = a + len(body)
        label = used[a][2]
        if title in body:
            check(label.startswith('.rodata'), 'title pool')
        check(any(lo <= a < end <= hi for lo, hi in RETIRED), label)
        check(not any(r.refs_into(a, end, refs, set()).values()), f'reference {a:#x}')
        check(all(end <= lo or hi <= a for lo, hi in meta['regions']), 'E5 overlap')
        put(a, pxa[a-BASE:end-BASE], body, label)
    for site, old, key, op in HOOKS:
        target = symbols[key + '_entry']
        check(target in segments and not target & 3 and
              used[target][2] == '.text.' + key + '_entry', key)
        put(site, word(old), word(branch(site, target, op) if op else target), key)
    # The E5 stats label has a one-byte nonzero alignment fill after its NUL.
    for site, old, new in [
        (0x293ac, b'2.014   Refresh 1.3   E5\0', b'2.014   Refresh 1.4.1  D'),
        (0x2b2f8, b'Camera stats\0\0\0\xa0' + bytes(15), b'M8  |  Camera stats'),
        (0x2b06c, b'< Profiles    INFO Exit\0', b'< Looks   UP M8-D'),
    ]:
        check(len(new) < len(old), 'label width')
        put(site, old, new.ljust(len(old), b'\0'), 'text')
    check(len(out) == len(data) and len(spans) == 86, '1.4.1 patch extent')
    check(q.digest(out) == OUTPUT_SHA, '1.4.1 output')
    return bytes(out)
