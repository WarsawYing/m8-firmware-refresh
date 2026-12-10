"""Link shooting shortcuts into verified debug-command space of the non-OVF v3."""
import argparse
from functools import lru_cache
from pathlib import Path
import os
import shutil
import struct
import subprocess
import tempfile

from build_candidate import ROOT, STOCK, digest, upstream
from wb_card_trial import V3, V3_SHA, base_table
import m8_reclaim as reclaim

HERE = Path(__file__).resolve().parent
RELEASE = ROOT / 'build/quick-v4/M8-2_014.UPD'
# Audited by upstream's registration and cross-reference scan. Only used
# command bodies are retired, keeping their registered entry a return-0 stub.
ROOMS = [(0x2bae4,828), (0x2a488,724), (0x29180,672), (0x2a1d4,668),
         (0x2683c,556), (0x25a08,540), (0x288e0,460), (0x29ef8,444),
         (0x25850,440), (0x26bec,428)]
NATIVE = dict(iso_step=0x2c09c, close_dialog=0x2c5f8, restart_timer=0x2c528,
              redraw=0x2c5c0, iso_paint=0x2c118, show_menu=0x58fe8, show_window=0x40360,
              show_set=0x4e440, stock_popup_key=0x5c9ec, stock_info_key=0x2ac2c,
              load_index=0x2b4b8, load_path=0x2b4e8, ev_step=0x65954, edit_format=0xb94ec,
              gate=0x403f0, draw_text=0x2ad70, fill_box=0x98a40, copy_name=0x2af98,
              result_text=0x2b698, app_return=0x44f8c, app_switch=0x44ed4,
              send_gamma=0x2b5ac, timer_continue=0x2c630)
# (VA, original word, new symbol, instruction prefix or zero for pointer)
HOOKS = [(0x44ed0,0xe2453069,'shortcut_entry',0xea000000),
         (0x2b5a8,0xe3a00001,'transform_entry',0xea000000),
         (0x2ace8,0xea0001f2,'apply_info',0xea000000),
         (0x2b2cc,0x2ac2c,'info_key',0),
         (0xecdbc,0x5c9ec,'popup_key',0),
         (0x2c62c,0xe52de004,'timer_check',0xea000000),
         (0x2c850,0x9a8f0,'quick_press',0),(0x2c8a8,0x9a8f0,'quick_press',0),
         (0x2c854,0x2c560,'quick_key',0),(0x2c8ac,0x2c560,'quick_key',0),
         (0x2c870,0x2c2fc,'quick_title',0),(0x2c8c8,0x2c2fc,'quick_title',0),
         (0x2c8cc,0x2c118,'quick_paint',0)]
# The former OVF hooks must still be the original v3 ARM words.
OVF_BASE = {0x2c4c8:0xe2840c6f, 0xef224:0x4460c, 0xef234:0x444d8,
            0xef2b4:0x2c608, 0xef0d8:0x35f0c}


def sections(path):
    data = path.read_bytes()
    if data[:6] != b'\x7fELF\x01\x01':
        raise ValueError('Expected an ELF32 little-endian file')
    start, = struct.unpack_from('<I',data,32)
    stride, count, names = struct.unpack_from('<3H',data,46)
    rows = [struct.unpack_from('<10I',data,start+i*stride) for i in range(count)]
    for name, typ, flags, va, off, size, _, _, align, _ in rows:
        label = data[rows[names][4]+name:].split(b'\0',1)[0].decode()
        if size and flags & 2:
            yield label, typ, flags, va, data[off:off+size], align


def link(t):
    linker = os.getenv('ARM_LD') or shutil.which('ld.lld')
    if not linker:
        paths = sorted((Path.home()/'.rustup/toolchains').glob('stable-*/lib/rustlib/*/bin/gcc-ld/ld.lld'))
        if not paths:
            raise RuntimeError('Set ARM_LD to an ELF-capable ld.lld')
        linker = str(paths[0])
    base = base_table(None)
    (t/'mono.c').write_text('const short mono_rows[18]={' + ','.join(map(str,
        struct.unpack_from('<18h',base,0x1d0+10*18))) + '};\n')
    flags = ['--target=armv5te-none-eabi','-march=armv5te','-marm','-Oz','-ffreestanding',
             '-fno-builtin','-ffunction-sections','-fdata-sections','-fno-jump-tables',
             '-fno-unwind-tables','-fno-stack-protector','-Wall','-Werror']
    objects, chunks = [], []
    for i, source in enumerate([HERE/'quick_controls.c', HERE/'quick_entry.s', t/'mono.c']):
        obj = t/f'p{i}.o'
        subprocess.run(['clang',*(flags[:3] if source.suffix=='.s' else flags),'-c',str(source),'-o',str(obj)],check=True)
        objects.append(obj.name)
        for name, typ, attrs, _, body, align in sections(obj):
            if name.startswith('.ARM.exidx'): continue
            if typ!=1 or attrs & 1 or align>4: raise ValueError(f'Unexpected allocatable section {name}')
            chunks.append((len(body),obj.name,name))
    rooms = [[start+8, start+length, []] for start,length in ROOMS]
    for size, obj, name in sorted(chunks,reverse=True):
        for room in rooms:
            if room[0]+size<=room[1]:
                room[2].append(f'{obj}({name})')
                room[0]=(room[0]+size+3)&~3
                break
        else: raise ValueError(f'No code room for {name} ({size})')
    layout = [f'{name} = {va:#x};' for name,va in NATIVE.items()] + ['SECTIONS {']
    selected = {}
    for i,((start,length),(_,end,parts)) in enumerate(sorted(zip(ROOMS,rooms))):
        if parts:
            section=f'.quick{i}'
            layout.append(f'{section} {start+8:#x} : {{ {" ".join(parts)} }}')
            selected[section]=(start,end)
    layout.append('/DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) } }')
    (t/'patch.ld').write_text('\n'.join(layout))
    subprocess.run([linker,'-T','patch.ld','--entry=shortcut_entry','--no-undefined',
                    '-o','patch.elf',*objects],cwd=t,check=True)
    elf=t/'patch.elf'
    nm=subprocess.check_output(['xcrun','llvm-nm',str(elf)],text=True)
    labels={r[2]:int(r[0],16) for line in nm.splitlines()
            if len(r:=line.split())==3 and r[1] in ('T','t','R','r')}
    spans=[]
    for name,typ,_,va,body,_ in sections(elf):
        if name not in selected or typ!=1: raise ValueError(f'Unplaced {name}')
        lo,hi=selected[name]
        if va!=lo+8 or va+len(body)>hi: raise ValueError(f'Overflow in {name}')
        spans.append((lo,hi,body))
    return spans, labels


@lru_cache(maxsize=1)
def candidate():
    base=V3.read_bytes()
    if digest(base)!=V3_SHA: raise ValueError('Expected non-OVF v3')
    pxa=upstream.pxa_of(base)
    stock=upstream.pxa_of(STOCK.read_bytes())
    offset=upstream.find_lump(base,b'PXA')[0]-upstream.PXA_BASE
    data=bytearray(base)
    with tempfile.TemporaryDirectory() as tmp:
        spans,labels=link(Path(tmp))
    a=reclaim.a
    a.D,a.END=pxa,a.BASE+len(pxa)
    refs=reclaim.scan_refs()
    for lo,hi,body in spans:
        registered={i for i in range(reclaim.INIT,reclaim.INIT_END,4) if a.u32(i)==lo}
        external=reclaim.refs_into(lo,hi,refs,registered)
        if not registered or any(val for k,val in external.items() if k!='reg'):
            raise ValueError(f'Non-debug reference to {lo:#x}: {external}')
        if reclaim.func_end(lo)<hi or pxa[lo-a.BASE:hi-a.BASE]!=stock[lo-a.BASE:hi-a.BASE]:
            raise ValueError(f'Occupied v3 function at {lo:#x}')
        stub=bytes.fromhex('0000a0e31eff2fe1')
        data[offset+lo:offset+lo+len(stub)+len(body)]=stub+body
    for addr,original,name,branch in HOOKS:
        if a.u32(addr)!=original: raise ValueError(f'Unexpected v3 word at {addr:#x}')
        value=labels[name]
        if branch: value=branch | (((value-addr-8)//4)&0xffffff)
        struct.pack_into('<I',data,offset+addr,value)
    hint_va=offset+0x2b099
    old_hint=b'SET Apply    > Stats    INFO Exit\0'
    new_hint=b'SET A   < B   > Stats   INFO Exit\0'
    if len(new_hint)!=len(old_hint) or data[hint_va:hint_va+len(old_hint)]!=old_hint:
        raise ValueError('Unexpected INFO footer')
    data[hint_va:hint_va+len(old_hint)]=new_hint
    for addr,word in OVF_BASE.items():
        if struct.unpack_from('<I',data,offset+addr)[0]!=word: raise ValueError('OVF baseline changed')
    return bytes(data), labels, [(lo,hi) for lo,hi,_ in spans]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    image,_,rooms=candidate()
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        if args.output.exists() and args.output.read_bytes()!=image: raise SystemExit('Output differs')
        if not args.output.exists():
            with args.output.open('xb') as f: f.write(image)
    print(digest(image),len(image),len(rooms),'debug command bodies')
