"""Fixed E4c overlay. No in-place output. ARMv5TE direct BLX interworking."""
from pathlib import Path
import subprocess, tempfile
from ..build13 import q,layout,word,branch,check

HERE=Path(__file__).resolve().parent
SHA='bda6d701010cce6edae2623e359f3e17e4fa304f9e8d68afd72bbb77e0967c14'
ROOMS={'up':(0x295fc,116),'take':(0x298b0,112),'calibration':(0x27f4c,108),
       'page':(0x287bc,104),'verify':(0x28040,100),'curve':(0x29670,96),'hint':(0x2a174,96),'down':(0x26284,92)}
PARTS={k:a+8 for k,(a,n) in ROOMS.items()}
PARTS.update(cancel=0x25ed0,std_hint=0x29528,checkbus=0x29678+44)
SYMS=dict(old_key=0x2b790,unload=0x2b60c,before_dsp=0x28418,profile=0x2c040,
          native_try=0xb487c)
def assemble(tmp):
    abi = ('#include "state.h"\n'
           '_Static_assert(sizeof(State)==3772,"E3 pixel state changed");\n'
           '_Static_assert(0x153800+sizeof(State)<=0x1547c0 && '
           '0x1547c0+22<=0x154800,"key state overlap");\n')
    subprocess.run(['clang','--target=armv5te-none-eabi','-march=armv5te','-I',HERE.parent,
                    '-fsyntax-only','-x','c','-'],input=abi,text=True,check=True)
    lines=[f'{k} = {v:#x};' for k,v in SYMS.items()]+['SECTIONS {']
    for k,a in sorted(PARTS.items(),key=lambda item:item[1]):
        lines.append(f'.{k} {a:#x} : {{ *(.text.{k}) }}')
    (tmp/'link.ld').write_text('\n'.join(lines+['}']))
    subprocess.run(['clang','--target=armv5te-none-eabi','-march=armv5te','-c',HERE/'e5.s','-o','e.o'],cwd=tmp,check=True)
    subprocess.run([layout.arm_linker(),'-T','link.ld','--entry=take','--no-undefined','-o','e.elf','e.o'],cwd=tmp,check=True)
    pieces={}
    for name,t,f,a,b,_ in q.sections(tmp/'e.elf'):
        k=name[1:]
        check(t==1 and not f&1 and PARTS[k]==a and len(b)%4==0 and k not in pieces,k)
        pieces[k]=b
    check(pieces.keys()==PARTS.keys(),'sections')
    return pieces
def build(data,m):
    check(q.digest(data)==SHA,'pinned E4c')
    off=q.upstream.find_lump(data,b'PXA')[0]-0x20000
    p=q.upstream.pxa_of(data)
    check(off==186900-0x20000 and m['sha256']==SHA,'image')
    stock=q.upstream.pxa_of(q.STOCK.read_bytes())
    r=q.reclaim
    r.a.D,r.a.END=p,len(p)+0x20000
    refs=r.scan_refs()
    check(not any(r.refs_into(0x1547c0,0x1547d8,refs,set()).values()),'key state')
    out=bytearray(data)
    changes=[]
    def put(a,old,b,k):
        end=a+len(b)
        check(0x20000<=a<end<=r.a.END and len(old)==len(b) and data[a+off:end+off]==old,f'{k} preimage {a:x}')
        check(all(end<=x['start'] or a>=x['end'] for x in changes),k+' overlap')
        out[a+off:end+off]=b
        changes.append(dict(start=a,end=end,name=k,changed=sum(i!=j for i,j in zip(old,b))))
    with tempfile.TemporaryDirectory() as d:pieces=assemble(Path(d))
    for k,(a,n) in ROOMS.items():
        end=a+n
        reg={x for x in range(r.INIT,r.INIT_END,4) if r.a.u32(x)==a}
        ext=r.refs_into(a,end,refs,reg)
        check(len(reg)==1 and r.func_end(a)>=end and not any(v for j,v in ext.items() if j!='reg'),f'room {a:x} {ext}')
        check(all(end<=lo or hi<=a for lo,hi in m['regions']),k)
        check(p[a-0x20000:end-0x20000]==stock[a-0x20000:end-0x20000],k+' original')
        b=layout.STUB+pieces[k]
        if k=='curve':
            check(len(b)==52,'curve length')
            b+=pieces['checkbus']
        check(len(b)<=n,k+' overflow')
        put(a,stock[a-0x20000:a-0x20000+len(b)],b,k)
        m['regions'].append([a,end])
    for k,end in [('cancel',0x25f00),('std_hint',0x2953c)]:
        a=PARTS[k]
        check(any(lo<a and hi==end for lo,hi in m['regions']) and
              max(x['end'] for x in m['delta13'] if x['start']<end)==a,'retired tail')
        check(not any(r.refs_into(a,end,refs,set()).values()) and a+len(pieces[k])<=end,k)
        put(a,data[a+off:a+off+len(pieces[k])],pieces[k],k)
    for a,old,k,opcode in [
        (0x44710,0xe1a01007,'down',0xfa000000),(0x44574,0xeb0157ba,'up',0xfa000000),
        (0x26390,0x1a0014fe,'calibration',0x1a000000),(0x2ae40,0xe59f219c,'hint',0xfa000000),
        (0x284b0,0xeaffffd8,'verify',0xea000000),(0x25c20,0xeaffecbc,'take',0xea000000)]:
        put(a,word(old),word(branch(a,PARTS[k],opcode)),'hook_'+k)
    # All six original nonblocking review callers use the same object, pass
    # a null generation out-pointer and have their own busy/error returns.
    for a in [0x463f0,0x499e0,0x49e28,0x49f2c,0x4a044,0x4a1f8]:
        put(a,word(branch(a,0x20f18,0xeb000000)),word(branch(a,PARTS['take'],0xeb000000)),'review take')
    put(0x2b420,word(0x20f18),word(PARTS['take']),'LUT take')
    for a,old,new in [(0x2b6b9,'Applied','Sent OK'),(0x2b052,'* ON','Last'),
                       (0x2b099,'SET A   < B   > Stats   INFO Exit','SET A  < B  > Stats  sRGB Std'),
                       (0x29321,'Picture profile','Look for sRGB'),
                       (0x293ac,'2.014   Refresh 1.3  E4c','2.014   Refresh 1.3   E5')]:
        put(a,old.encode()+b'\0',new.encode().ljust(len(old)+1,b'\0'),'text '+old)
    check(len(out)==len(data) and sum(x['changed'] for x in changes)==sum(a!=b for a,b in zip(out,data)),'extent')
    m['delta13']+=changes
    m['sha256']=q.digest(out)
    return bytes(out),m
