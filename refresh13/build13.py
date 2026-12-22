"""Link against frozen v1.2 R1. Never write to an input or an existing directory."""
from pathlib import Path
import subprocess, tempfile
from build12 import q,check,word,branch
from . import layout

HERE=Path(__file__).resolve().parent
FILE='M8-2_014.UPD'
SHA='b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31'
HOOKS=[(0x3c868,0xeb00dfad,'encode_entry',0xeb000000),
       (0x74534,0xe3a0945d,'tile_entry',0xea000000),
       (0x2b2cc,0x288e8,'key_entry',0),(0x2b2e8,0x2adbc,'title_entry',0),
       (0x2b2ec,0x26920,'content_entry',0),(0x2c7f0,0x43b64,'timer_entry',0)]
NATIVE=dict(file_open=0xa6428, file_size=0xa4f6c, file_read=0xa6a84,
            file_write=0xa83d4, file_close=0xa6498, stock_encode=0x74724,
            redraw=0x2c5c0, draw_text=0x2ad70, fill_box=0x98a40, edit_format=0xb94ec)
NATIVE.update(queue_count=0x3ae28,tick=0x8bd10,old_key=0x288e8,old_content=0x26920,old_title=0x2adbc,
              fallback_timer=0x43b64,try_buffer=0x20f18,free_buffer=0x20f64)
def link(tmp):
    asm=tmp/'native.s'
    asm.write_text('.syntax unified\n.arm\n'+''.join(
        f'.section .text.{k},"ax",%progbits\n.global {k}\n.type {k},%function\n{k}: b native_{k}\n'
        for k in NATIVE))
    objs=[]; chunks=[]
    for src in [asm,HERE/'entry.s']+[HERE/(n+'.c') for n in ('runtime','repair','ui','scan','archive')]:
        o=tmp/(src.stem+'.o')
        flags=['-marm'] if src.suffix=='.s' else ['-mthumb','-Oz','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-fno-jump-tables','-fno-unwind-tables','-fno-stack-protector','-Wall','-Wextra','-Werror','-fstack-usage']
        subprocess.run(['clang','--target=armv5te-none-eabi','-march=armv5te',*flags,'-c',str(src),'-o',str(o)],check=True)
        objs.append(o.name)
        for name,t,attrs,_,data,alignment in q.sections(o):
            if name.startswith('.ARM.exidx'):continue
            check(t==1 and not attrs&1 and alignment<=4,name)
            size=len(data)
            if name=='.rodata.str1.1':
                size=sum((len(s)+4)&~3 for s in data[:-1].split(b'\0'))
            chunks.append(((size+3)&~3,o.name,name))
    rooms=layout.ROOMS
    free=[[a,n-8,[],a+n] for a,n in rooms]
    for size,obj,name in sorted(chunks,reverse=True):
        target=next((r for r in free if r[1]>=size),None)
        check(target is not None,f'No space {obj} {name} {size} total={sum(x[0] for x in chunks)}')
        target[1]-=size
        target[2].append(f'{obj}({name})')
    lines=[f'native_{k} = {v:#x};' for k,v in NATIVE.items()]+['resume_dct = 0x74538;','SECTIONS {']
    used={}
    for a,_,parts,end in sorted(free):
        if not parts: continue
        name=f'.pix{a:x}'
        lines.append(f'{name} {a+8:#x} : SUBALIGN(4) {{ {" ".join(parts)} }}')
        used[name]=(a,end)
    lines+=['/DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) } }']
    (tmp/'p.ld').write_text('\n'.join(lines))
    subprocess.run([layout.arm_linker(),'-T','p.ld','--no-undefined','--entry=encode_entry','-o','p.elf',*objs],cwd=tmp,check=True)
    elf=tmp/'p.elf'
    rows=subprocess.check_output(['xcrun','llvm-nm',str(elf)],text=True)
    labels={r[2]:int(r[0],16) for line in rows.splitlines() if len(r:=line.split())==3 and r[1] in ('t','T','R','r')}
    spans=[]
    for name,t,attrs,va,b,_ in q.sections(elf):
        check(name in used and t==1 and not attrs&1,name)
        lo,hi=used[name]
        check(va==lo+8 and va+len(b)<=hi,f'overflow {name} {len(b)}')
        spans.append((lo,hi,b))
    return labels,spans

def build(data,m):
    check(q.digest(data)==m['sha256']==SHA,'v1.2 R1')
    p=q.upstream.pxa_of(data)
    stock=q.upstream.pxa_of(q.STOCK.read_bytes())
    r=q.reclaim
    r.a.D,r.a.END=p,len(p)+0x20000
    refs=r.scan_refs()
    check([(a,b) for a,b in refs[1] if 0x153700<=b<0x157868]==[(0x2df4c,0x153700)],'scratch')
    for a in (0x2683c,0x26d98):check(p[a-0x20000:a-0x20000+8]==layout.STUB,'live test encoder')
    with tempfile.TemporaryDirectory() as tmp: labels,spans=link(Path(tmp))
    off=q.upstream.find_lump(data,b'PXA')[0]-0x20000
    out=bytearray(data)
    changes=[]
    def put(a,old,new,name):
        hi=a+len(new)
        check(0x20000<=a<hi<=r.a.END and len(old)==len(new) and out[a+off:hi+off]==old,f'preimage {a:x}')
        check(all(hi<=s['start'] or a>=s['end'] for s in changes),'overlap')
        changes.append(dict(start=a,end=hi,name=name,changed=sum(x!=y for x,y in zip(old,new))))
        out[a+off:hi+off]=new
    for lo,hi,b in spans:
        reg={i for i in range(r.INIT,r.INIT_END,4) if r.a.u32(i)==lo}
        ext=r.refs_into(lo,hi,refs,reg)
        check(reg and r.func_end(lo)>=hi and not any(v for k,v in ext.items() if k!='reg'),f'xrefs {lo:x} {ext}')
        check(stock[lo-0x20000:hi-0x20000]==p[lo-0x20000:hi-0x20000],'non-stock room')
        put(lo,stock[lo-0x20000:lo-0x20000+8+len(b)],layout.STUB+b,'debug')
        m['regions'].append([lo,hi])
    for a,w,k,op in HOOKS:
        addr=labels[k]
        check(not addr%4 and any(lo+8<=addr<lo+8+len(b) for lo,hi,b in spans),'target')
        put(a,word(w),word(branch(a,addr,op) if op else addr),k)
    put(0x293ac,b'2.014   Refresh 1.2   R1',b'2.014   Refresh 1.3   E3','version')
    check(sum(c['changed'] for c in changes)==sum(x!=y for x,y in zip(data,out)),'scope')
    m.update(sha256=q.digest(out),delta13=changes)
    m['labels'].update(labels)
    return bytes(out),m
