"""Run four ARM walkers and counter. Model list storage, numeric keys and FS operations."""
import sys
from pathlib import Path
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_R4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'upstream/gasdevmco-v0.9.0/tools'))
import m8_emutest as em

ENTRY = 0x268f0


def exercise(pxa):
    obj,vt,base=0x900000,0x900600,0x901000
    def entry(e,o,i,_):
        assert o==obj and i<4000
        return base+min(i,99)*0xa4
    def numbers(e,o,s,d):
        e.w32(d,103);e.w32(d+4,int(e.cstr(e.u32(s))[4:8]))
    def name(e,s,d,_):
        e.uc.mem_write(e.u32(d),e.cstr(e.u32(s)).encode()+b'\0')
        e.w32(d+4,e.u32(s+4))
    stubs={0xa00100:entry,0x38768:numbers,0xb4998:'lock',0xb49a0:'unlock',0x8bf28:name}
    e=em.Emu(pxa,real=[(0x389e4,0x38f80),(0x697f8,0x699c0),(0x884a4,0x8851c),(0xb8000,0xba000),(ENTRY,ENTRY+40)],stubs=stubs,per_block=True)
    e.w32(obj,vt);e.w32(e.u32(0x699b8),obj)
    e.w32(vt+0x24,0xa00100);e.w32(vt+0x28,0xa00100)
    def record(i,s,complete=True):
        a=base+i*0xa4
        e.w32(a,a+12);e.w32(a+4,len(s));e.w32(a+8,128)
        e.uc.mem_write(a+12,s.encode()+b'\0')
        e.w32(a+0x98,3);e.w32(a+0x8c,1024*int(complete))
        e.w32(obj+24,i+1)
    for s in ('','L1031001.RAW','BIA','L1031001.BIA','L1031001.JPG','L1031001.DNG','L1031001.BIAX','x.bia','x.BiA','RA'):
        record(0,s)
        for i in range(8): e.uc.reg_write(UC_ARM_REG_R4+i,123+i)
        assert e.call(ENTRY,base,0xd6590)==s.endswith(('RAW','BIA')),s
        assert [e.uc.reg_read(UC_ARM_REG_R4+i) for i in range(8)]==list(range(123,131))
        assert e.uc.reg_read(UC_ARM_REG_SP)==em.STACK+0xf000
    def cursor(fn):
        e.call(fn,obj)
        i=e.u32(obj+44)
        return None if i==0xffffffff else e.cstr(base+164*i+12)
    def last():return cursor(0x38c38)
    for i,ext in enumerate(['BIA','RAW','JPG']):
        record(i,'L1031001.'+ext,False)
        assert last() is None
        record(i,'L1031001.'+ext)
    target=last()
    print('first long exposure ->',target)
    assert target=='L1031001.JPG'
    record(3,'L1031002.BIA'); record(4,'L1031002.RAW');record(5,'L1031002.JPG',False)
    assert last()==target
    record(5,'L1031002.JPG');record(6,'L1031003.DNG');record(7,'L1031004.JPG')
    def walk(expected):
        assert last()==expected[-1]
        assert cursor(0x389e4)==expected[0]
        for s in expected[1:]:assert cursor(0x38dac)==s
        for s in expected[-2::-1]:assert cursor(0x38f38)==s
        assert e.call(0x697f8,0,0)==len(expected)
    photos=['L1031001.JPG','L1031002.JPG','L1031003.DNG','L1031004.JPG']
    walk(photos)
    # Protected target retained, simulated deletion removes only the display entry.
    assert last()==photos[-1]
    e.w32(base+5*164+0x98,0)
    photos.pop(1);walk(photos)
    for i in (0,1,3,4): e.w32(base+i*164+0x98,0)
    walk(photos)
    print('PASS ARM walkers/count, incomplete JPG, modeled delete/rescan, ABI')
    # Native card-scan eligibility predicate (folder/file parser replaced).
    e.real.extend([(0x39170,0x39324),(0x88418,0x884a4),(0x3959c,0x39974),(0x38f80,0x39030)])
    def parse(e,o,s,d):
        numbers(e,o,s,d)
        return 1
    e.stubs[0x390c0]=parse
    e.w32(obj+0x528,103)
    e.w32(em.STACK+0xf000,1)
    e.w32(obj+0x30,0)
    for i in range(8):
        ok=e.call(0x39170,obj,base+164*i,0,1)
        assert ok==int(i in (2,5,6,7)),(i,ok)
    assert e.u32(obj+0x30)==4
    # Recreate a completed group, delete from the active cursor. Leave
    # recursive matching to Leica. Replace unlink, object cleanup and key decoding.
    for i in (0,1,3,4,5):e.w32(base+i*164+0x98,3)
    e.w32(vt+0x40,e.u32(0xebcbc));e.w32(vt+0x44,e.u32(0xebcc0))
    e.w32(obj+0x28,vt+128);e.w32(vt+128+0x14,0xa00104)
    e.stubs[0xa00104]=lambda e,s,*_:e.u32(s+4)
    e.w32(obj+0x2c,5)
    e.w32(obj+0x51c,2)
    removed=[]
    def cleanup(e,o,i,_): e.w32(base+164*i+0x98,0)
    e.stubs[0x8ccd8]=cleanup
    e.stubs[0xa6464]=lambda e,s,*_:removed.append(e.cstr(s))
    e.w32(base+5*164+0x9c,4)
    assert e.call(0x39634,obj,5)==(-16007 & 0xffffffff) and not removed and e.u32(obj+44)==5
    e.w32(base+5*164+0x9c,0)
    assert e.call(0x39634,obj,5)==0
    assert e.u32(obj+44)==6 and set(removed)=={'L1031002.'+x for x in ('BIA','RAW','JPG')},(e.u32(obj+44),removed)
    assert last()==photos[-1]
    print('PASS native rescan predicate (4/8), protected delete refusal, group unlink requests',removed,'next DNG')

    # Drive new picture, completion and PLAY on the same list. Synthetic
    # desktop already has review focus, so no separate window is allocated.
    app,ctx,settings,msg=0x1000000,0x1040000,0x1080000,0x1081000
    e.uc.mem_map(app,0x100000)
    e.real.extend([(0x43100,0x43340),(0x43c2c,0x43e68),(0x44d24,0x44e20)])
    e.w32(0xd4220,app);e.w32(0xd421c,ctx);e.w32(0xd4230,settings)
    e.w32(app+0x25608,2);e.w32(app+0x1aaf8,0x1090000)
    e.w32(vt+0x3c,0x38c38)
    e.w32(ctx+0x182a4,2)
    e.stubs.update({a:'GUI' for a in [0x8bb88,0x45dec,0x42488,0x42ec8,0x48c18,0x4308c,
        0x99eec,0x42e00,0x3685c,0x4bb84,0x4c8e8,0x40360,0x42c94,0x40d64,0x88990,0x41a08]})
    selected=[];copies=[]
    e.stubs[0x9a464]=lambda *_:app+0x17d30
    e.stubs[0x3b430]=lambda *_:0x10d0000
    e.stubs[0xb3f78]=lambda e,d,s,n:copies.append(n)
    e.stubs[0x441d8]=lambda e,a,i,_:selected.append(i)
    for auto in (0,1):
        e.uc.mem_write(settings+0x50,bytes([auto]))
        for ready in range(4):
            e.uc.mem_write(app+0x254b0,b'\0')
            copies.clear();selected.clear()
            for i in range(8):
                e.w32(base+164*i+0x98,3 if i<3 else 0)
                e.w32(base+164*i+0x8c,1024*int(i<ready))
            assert e.call(0x43100,app,msg)==0
            assert copies==([0x38400,0x8c] if auto else [])
            assert e.call(0x43c2c,app,msg)==0
            assert e.u32(obj+44)==(2 if ready==3 else 0xffffffff)
            e.call(0x44d24,app)
            assert selected==([2] if ready==3 else []),selected
    print('PASS ARM 43100 auto gate, 43C2C completion, 44D24 PLAY, 0/1/2/3 complete, auto off/on, modeled display and preview')
