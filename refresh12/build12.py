"""Apply guarded ARM deltas to the exact published ver1, never modify an input."""
from pathlib import Path
import build_quick as q
from unittest.mock import patch
import struct, tempfile
HERE=Path(__file__).resolve().parent
BASE='da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7'
STOCK='99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0'
SITES=(0x38aac,0x38c00,0x38d5c,0x38ee8,0x69930)
ENTRY=0x268f0
# gasdevmco v0.11.0 tools/asm/m8_biaskip.s, MIT (see upstream/gasdevmco-v0.9.0/LICENSE).
# PC-relative literal loads are local. Drop the retired command stub only.
CODE=bytes.fromhex('0000a0e31eff2fe110402de90040a0e10fe0a0e114f09fe5ff0010e31080bd180400a0e108109fe51040bde804f01fe5a4840800d87c0d00')
def check(x,msg):
    if not x: raise ValueError(msg)
def word(x):return struct.pack('<I',x)
def branch(a,t,op=0xeb000000):
    d=t-a-8
    check(not ((a|t)&3) and -(1<<25)<=d<1<<25 and 0x20000<=t<0xd0000,'ARM branch')
    return op|((d>>2)&0xffffff)
def build(ver, stock):
    check(q.digest(stock)==STOCK and q.digest(ver)==BASE,'input')
    rebuilt,old,regions=q.candidate()
    check(rebuilt==ver and old['quick_key']==0x2a490,'ver1 rebuild')
    p=q.upstream.pxa_of(ver)
    r=q.reclaim
    r.a.D,r.a.END=p,len(p)+0x20000
    refs=r.scan_refs()
    with tempfile.TemporaryDirectory() as t: orig,_=q.link(Path(t))
    check(next(a+8+len(b) for a,_,b in orig if a==0x2683c)==0x268ee and r.a.u32(0x268c8)==branch(0x268c8,0x44ed4,0xea000000),'fallthrough')
    check(not any(r.refs_into(ENTRY,0x26a68,refs,set()).values()),'tail references')
    check(q.digest(CODE)=='a8cdad1946327c38f2d26b91a4270b772d5fcf9333564f221975b8ca2e53c680','helper')
    check(p[0x68f0:0x6a68]==q.upstream.pxa_of(stock)[0x68f0:0x6a68],'encode tail')
    check(p[0xb7cd8:0xb7cdc]==b'BIA\0' and p[0xb6590:0xb6594]==b'RAW\0','suffix')
    off=q.upstream.find_lump(ver,b'PXA')[0]-0x20000
    out=bytearray(ver)
    changes=[]
    def put(a,before,after,name):
        end=a+len(after)
        check(len(before)==len(after)>0 and 0x20000<=a<end<=r.a.END and out[off+a:off+end]==before,f'preimage {a:x}')
        check(all(end<=x['start'] or a>=x['end'] for x in changes),'overlap')
        changes.append(dict(start=a,end=end,name=name,changed=sum(i!=j for i,j in zip(before,after))))
        out[off+a:off+end]=after
    put(ENTRY,p[0x68f0:0x6920],CODE[8:],'skip_raw_bia')
    for a in SITES:
        ldr=r.a.u32(a-4)
        check(ldr>>12==0xe59f1 and r.a.u32(a+4+(ldr&4095))==0xd6590,'RAW argument')
        put(a,word(branch(a,0x884a4)),word(branch(a,ENTRY)),'BL skip_raw_bia')
    labels,regions=controls(put,p,old,regions)
    check(len(out)==len(ver) and sum(c['changed'] for c in changes)==sum(i!=j for i,j in zip(ver,out))==3398,'scope')
    return bytes(out), dict(sha256=q.digest(out),labels=labels,regions=regions)


def controls(put,p,old,regions):
    # link() always starts 8 bytes past a command stub. For the tail use
    # a virtual origin at helper_end-8 and never emit a stub there.
    tail=ENTRY+40
    rooms=q.ROOMS[:4]+[(0x2683c,180),(tail,0x26a68-tail),(0x288e0,460)]
    with patch.multiple(q,HERE=HERE,ROOMS=rooms,NATIVE=dict(q.NATIVE,native_content=0x2ad5c)),tempfile.TemporaryDirectory() as t:
        spans,labels=q.link(Path(t))
    r=q.reclaim
    refs=r.scan_refs()
    stock=q.upstream.pxa_of(q.STOCK.read_bytes())
    regions=list(regions)
    for lo,hi,body in spans:
        addr=lo+8
        if lo!=tail and not any(a==lo for a,b in regions):
            registered={i for i in range(r.INIT,r.INIT_END,4) if r.a.u32(i)==lo}
            ext=r.refs_into(lo,hi,refs,registered)
            check(registered and not any(v for k,v in ext.items() if k!='reg') and r.func_end(lo)>=hi,'debug refs')
            check(p[lo-0x20000:hi-0x20000]==stock[lo-0x20000:hi-0x20000],'not stock')
            regions.append((lo,hi))
            addr=lo
            body=CODE[:8]+body
        put(addr,p[addr-0x20000:addr-0x20000+len(body)],body,'controls')
    for addr,_,name,op in q.HOOKS:
        encode=lambda target:word(branch(addr,target,op) if op else target)
        put(addr,encode(old[name]),encode(labels[name]),name)
    put(0x2b2ec,word(0x2ad5c),word(labels['info_content']),'info_content')
    put(0x2b244,word(branch(0x2b244,0x2ad70,0xea000000)),word(branch(0x2b244,labels['row_label'],0xea000000)),'row_label')
    put(0x2b698,word(0x2b6b0),word(0x2b6b8),'empty hint before WB')
    put(0x2b6d9,b'Retry SET\0',b'DSP error\0','page-neutral error')
    return labels,regions
