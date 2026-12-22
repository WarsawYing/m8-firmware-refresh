"""E4, fixed ARM sites on a byte-pinned E3. No writes to existing packages."""
from pathlib import Path
import subprocess, tempfile
from ..build13 import q,layout,word,branch,check

HERE=Path(__file__).resolve().parent
SHA='a9c9d1c63febd570afe3c2ee3a67ae19c02cb9a65a2f0a4925acebd72683be3a'
PARTS=dict(info_down=0x25834,info_up=0x26384,focused=0x2914c,visible=0x261bc,
           wheel=0x25f9c,ev_label=0x2949c,iso_list=0x2c118,held_full=0x2c1a0,
           acquire=0x27a78,idle4=0x27b44,idle_tail=0x29510,post_file=0x288d0,
           header=0x27cd0,curves=0x28484,before_dsp=0x28418)
SYMS=dict(app_switch=0x44ed4,app_return=0x44f8c,e3_key=0x2b790,close_info=0x2ad4c,dispatch=0x2a57c,get_index=0x2c074,
          paint_rect=0x2c260,measure=0x99c0c,paint_text=0x2c228,try_now=0x2b404,
          file_result=0x2b5a4,free_lut=0x2b60c,transform4=0x268e0)

def assemble(tmp):
    lines=[f'{k} = {v:#x};' for k,v in SYMS.items()]+['SECTIONS {']
    for k,v in sorted(PARTS.items(),key=lambda x:x[1]):
        lines.append(f'.{k} {v:#x} : {{ *(.text.{k}) }}')
    (tmp/'e4.ld').write_text('\n'.join(lines+['}']))
    subprocess.run(['clang','--target=armv5te-none-eabi','-march=armv5te','-marm','-c',
                    HERE/'controls.s','-o','e4.o'],cwd=tmp,check=True)
    subprocess.run([layout.arm_linker(),'-T','e4.ld','--entry=info_down','--no-undefined',
                    '-o','e4.elf','e4.o'],cwd=tmp,check=True)
    pieces={}
    for name,t,flags,addr,b,_ in q.sections(tmp/'e4.elf'):
        key=name[1:]
        check(t==1 and not flags&1 and PARTS[key]==addr and len(b)%4==0,key)
        pieces[key]=b
    check(pieces.keys()==PARTS.keys(),'sections')
    return pieces

def build(old,m):
    check(q.digest(old)==SHA,'pinned E3')
    check(m['sha256']==SHA and m['labels']['idle']==0x25f38,'E3 layout')
    p=q.upstream.pxa_of(old)
    r=q.reclaim
    r.a.D,r.a.END=p,len(p)+0x20000
    off=q.upstream.find_lump(old,b'PXA')[0]-0x20000
    refs=r.scan_refs()
    out=bytearray(old)
    changes=[]
    def put(a,prior,new,name):
        hi=a+len(new)
        check(0x20000<=a<hi<=r.a.END and len(prior)==len(new) and
              out[off+a:off+hi]==prior,f'preimage {a:x}')
        check(all(hi<=x['start'] or a>=x['end'] for x in changes),'overlap')
        out[off+a:off+hi]=new
        changes.append(dict(start=a,end=hi,name=name,
                            changed=sum(i!=j for i,j in zip(prior,new))))
    rooms={c['end']:dict(m['regions'])[c['start']] for c in m['delta13'] if c['name']=='debug'}
    with tempfile.TemporaryDirectory() as tmp:
        parts=assemble(Path(tmp))
    for name,addr in PARTS.items():
        code=parts[name]
        if name=='iso_list':
            prior=p[0xc118:0xc1c4]
            check(q.digest(prior)=='b893092085295358e752f0adc49e98990b470677b628270e2058679cfaa3e53a','ISO paint')
            check(len(code)<=len(prior) and r.a.u32(0x2bb74)==branch(0x2bb74,addr,0xea000000),'ISO caller')
            ext=r.refs_into(addr,0x2c1c4,refs,set())
            check(ext.pop('branch')==[0x2bb74] and not any(ext.values()),'ISO interior')
        elif name=='held_full':
            check(PARTS['iso_list']+len(parts['iso_list'])==addr and addr+len(code)<=0x2c1c4,
                  'retired ISO paint tail')
        else:
            check(addr in rooms and addr+len(code)<=rooms[addr],f'{name} length {len(code)}')
            check(not any(r.refs_into(addr,rooms[addr],refs,set()).values()),name)
        put(addr,p[addr-0x20000:addr-0x20000+len(code)],code,name)
    for a,w,name in [(0x268d8,0xe2453069,'held_full'),(0x2a578,0xe3510077,'wheel'),(0x2b3fc,0xe59f0018,'acquire'),
                     (0x2b5a0,0xe3540000,'post_file'),(0x2b5a8,0xeaffeccc,'header')]:
        put(a,word(w),word(branch(a,PARTS[name],0xea000000)),'jump_'+name)
    for a,w,new,k in [(0x2b2c8,0x9a8f0,PARTS['info_down'],'press'),
                      (0x2b2cc,0x2b790,PARTS['info_up'],'release'),
                      (0x2a320,0xe3560075,0xe3560064,'down_from_idle'),
                      (0x2a594,0xe3510075,0xe3510064,'down_in_dialog'),
                      (0x2a364,0xe59f4098,0xe51f4ed0,'ev_foot'),
                      (0x2b604,0xa3a04001,0x53a04001,'dsp_nonnegative'),
                      (0x2b608,0xb3a04005,0x43a04005,'dsp_negative')]:
        put(a,word(w),word(new),k)
    check(0x2a364+8-0xed0==PARTS['ev_label'],'label')
    put(0x2936c,b'UP/DN: ISO   Dial: EV\0',b'UP - DOWN +  Dial ISO\0','iso_foot')
    put(0x293ac,b'2.014   Refresh 1.3   E3',b'2.014   Refresh 1.3  E4c','version4')
    check(len(out)==len(old) and sum(x['changed'] for x in changes)==sum(i!=j for i,j in zip(old,out)),'scope')
    m['delta13']+=changes
    m['sha256']=q.digest(out)
    return bytes(out),m
