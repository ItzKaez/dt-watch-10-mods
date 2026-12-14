"""List / extract Actions 'sdfs' resource filesystems. Usage: sdfs_tool.py list|extract <sdfs> [outdir]"""
import struct, sys, os
def parse(b):
    assert b[:8] == b'sdfs.bin'
    n, total = struct.unpack('<II', b[12:20])
    ents = []
    for k in range(n):
        e = b[32 + 32*k: 64 + 32*k]
        name = e[:12].split(b'\0')[0].decode('latin1')
        off, size = struct.unpack('<II', e[12:20]); cks = e[28:32].hex()
        ents.append((name, off, size, cks))
    return n, total, ents
mode, src = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read(); n, total, ents = parse(b)
print(f'{src}: {n} files, total={total} (file len {len(b)})')
for name, off, size, cks in ents:
    print(f'  {name:14s} off=0x{off:06x} size={size:8d} {b[off:off+8].hex()}')
    if mode == 'extract':
        os.makedirs(sys.argv[3], exist_ok=True)
        open(os.path.join(sys.argv[3], name), 'wb').write(b[off:off+size])
