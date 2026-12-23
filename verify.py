"""Run offline checks against one completed public 1.4.1 Standard build. Never rebuild."""
import argparse
from pathlib import Path
from struct import unpack_from as u, pack

import numpy as np
from build import RELEASE_SHA, SLOT_SHA, PROFILES, verify
from refresh14.verify14 import exercise
import unicorn as uc
from unicorn.arm_const import *
from itertools import product

if not __debug__:
    raise SystemExit('Tests require assertions. Disable Python optimization.')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path, nargs='?', default=Path('build/ver1.4.1'))
p = parser.parse_args().output
img = (p / 'M8-2_014.UPD').read_bytes()
verify(img, RELEASE_SHA, '1.4.1 Standard')
for slot in ('M8PIXEL0.M13', 'M8PIXEL1.M13'):
    verify((p / 'BlankSlots' / slot).read_bytes(), SLOT_SHA, slot)
from extras import EXTRAS
tables = dict(PROFILES)
for name, (_, _, digest) in EXTRAS.items():
    if (p / 'PROFILES' / name).exists():
        tables[name] = digest
for name, expected in tables.items():
    verify((p / 'PROFILES' / name).read_bytes(), expected, name)
assert img[:4] == b'PWAD' and u('<II', img, 4) == (8, 12)
wad = {name.rstrip(b'\0'): (offset, size) for offset, size, name in
       (u('<II8s', img, 12 + 16 * i) for i in range(8))}
a, n = wad[b'PXA']
for site in (0x38aac, 0x38c00, 0x38d5c, 0x38ee8, 0x69930):
    code, = u('<I', img, a + site - 0x20000)
    assert code == 0xeb000000 | (((0x268f0 - site - 8) >> 2) & 0xffffff)
exercise(img[a:a+n])
from refresh13.verify13 import check_tile, check_transfer
check_tile(img[a:a+n])
check_transfer(img[a:a+n], p / 'PROFILES', tables)

cpu=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_ARM)
cpu.ctl_set_cpu_model(UC_CPU_ARM_PXA270)
cpu.mem_map(0x20000,0xe0000,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
cpu.mem_write(0x20000,img[a:a+n])
cpu.mem_map(0x153000,4096,uc.UC_PROT_READ)
cpu.mem_map(0x200000,32768)
cpu.mem_map(0x30f000,4096)
SP=0x310000
lo=SP; mode='bia'
def hook(cpu,acc,addr,size,v,data):
 global lo
 if SP-4096<=addr<SP and addr+size<=SP:
  lo=min(lo,addr);return
 assert mode=='wb' and 0x2002cc<=addr and addr+size<=0x2002f0,(mode,hex(addr),size)
cpu.hook_add(uc.UC_HOOK_MEM_WRITE,hook)
def call(start,stop=0xdead0,r0=0x200000,r1=0xd6590):
 expected={UC_ARM_REG_R4+i:0xeeeeee00+i for i in range(8)}
 if mode=='wb':expected[UC_ARM_REG_R5]=0x200000
 expected[UC_ARM_REG_SP]=SP
 for r,v in {**expected,UC_ARM_REG_R0:r0,UC_ARM_REG_R1:r1,UC_ARM_REG_LR:stop}.items():cpu.reg_write(r,v)
 cpu.emu_start(start,stop,count=5000)
 assert cpu.reg_read(UC_ARM_REG_PC)==stop
 for r,v in expected.items():assert cpu.reg_read(r)==v,(r,v)
 return cpu.reg_read(UC_ARM_REG_R0)
for s in (b'L1234567.BIA',b'L1234567.RAW',b'L1234567.JPG',b'L1234567.DNG',b'.bia',b'L.BiA',b'L.BIAX',b'BIA',b'',b'.BI',b'RAW',b'X'*120+b'.BIA'):
 cpu.mem_write(0x200000,pack('<III',0x20000c,len(s),128)+s+b'\0')
 got=call(0x268f0)
 print(s,got)
 assert got==s.endswith((b'BIA',b'RAW'))
print('BIA + suffix max observed stack',SP-lo)
mode='wb';lo=SP
d=(p/'PROFILES/DEFAULT.LUT').read_bytes()
assert img.find(d)>0
total=0
for filename in tables:
 f = p/'PROFILES'/filename
 b=f.read_bytes();assert len(b)==31760 and b[:464]==d[:464] and b[1004:1040]==d[1004:1040]
 mat=np.frombuffer(b,dtype='<i2',offset=464,count=270).astype(np.int64).reshape(30,3,3)
 t=np.frombuffer(b,dtype='u1',offset=1040).astype(int).reshape(15,2048)
 assert np.all(np.diff(t)>=0)
 assert np.all(mat[10:12,:1]==mat[10:12]) and b[644:680]==d[644:680]
 assert np.all(mat[14].sum(axis=1)==mat[15].sum(axis=1)) and np.all(mat[14,:,0]==mat[15,:,0])
 mid=range(2048)
 for m in mat[14:16]:
  gray=t[7,np.clip((np.array(mid)[:,None]*m.sum(axis=1))>>13,0,2047)]
  assert np.max(np.ptp(gray,axis=1))==0 and np.min(np.diff(gray,axis=0))>=0
 for a1,g in product(range(-4,5),repeat=2):
  cpu.mem_write(0x200000,b)
  cpu.mem_write(0x1531fc+125,bytes([(a1&15)|((g&15)<<4),0]))
  assert call(0x268e0,0x2b5ac)==1
  x=bytes(cpu.mem_read(0x200000,31760))
  assert x[:716]==b[:716] and x[752:]==b[752:]
  if not (a1 or g):assert x==b
  m=np.frombuffer(x,dtype='<i2',offset=716,count=18).astype(np.int64).reshape(2,3,3)
  assert np.all(m[0,:,0]==m[1,:,0]) and np.all(m[0,:,1:].sum(axis=1)==m[1,:,1:].sum(axis=1))
  assert np.all(m[:,:,1]==mat[14:16,:,1])
  total+=1
 print(f.name,'81 pass')
print('WB cases',total,'max observed stack',SP-lo)
