"""Trouve les appels BL/B.W (Thumb-2) vers les adresses donnees."""
import sys,struct
b=open(sys.argv[1],'rb').read(); BASE=0x10000000
targets={int(x,16) for x in sys.argv[2:]}
for o in range(0,len(b)-4,2):
    h1,h2=struct.unpack_from('<HH',b,o)
    if (h1>>11)==0x1e and (h2>>14)==3 and (h2&0x1000):
        s=(h1>>10)&1; imm10=h1&0x3ff; j1=(h2>>13)&1; j2=(h2>>11)&1; imm11=h2&0x7ff
        i1=1-(j1^s); i2=1-(j2^s)
        off=(s<<24)|(i1<<23)|(i2<<22)|(imm10<<12)|(imm11<<1)
        if s: off-=1<<25
        t=BASE+o+4+off
        if t in targets: print(hex(BASE+o),'->',hex(t), 'bl' if h2&0x4000 else 'b.w')
