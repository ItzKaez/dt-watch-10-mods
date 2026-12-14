"""Desassemble app.bin (Thumb, base 0x10000000) entre deux adresses, avec les chaines des litteraux."""
import sys,struct,re
from capstone import *
b=open(sys.argv[1],'rb').read(); BASE=0x10000000
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB); md.skipdata=True
start=int(sys.argv[2],16)-BASE; end=int(sys.argv[3],16)-BASE
def cstr(addr):
    o=addr-BASE
    if 0<=o<len(b):
        e=b.find(b'\0',o); s=b[o:e]
        if 3<len(s)<120 and all(32<=c<127 for c in s): return s.decode()
for ins in md.disasm(b[start:end],BASE+start):
    note=''
    m=re.search(r'\[pc, #(0x[0-9a-f]+|\d+)\]',ins.op_str)
    if ins.mnemonic.startswith('ldr') and m:
        lit=((ins.address+4)&~3)+int(m.group(1),0)
        if BASE<=lit<BASE+len(b)-4:
            v=struct.unpack_from('<I',b,lit-BASE)[0]; note=f' ; =0x{v:08x} {cstr(v) or ""}'
    print(f'{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}{note}')
