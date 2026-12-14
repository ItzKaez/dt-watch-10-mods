"""Analyse des paquets Glyphix (.pkg, magie 'CR\0\0') - lecture seule."""
import struct, sys
def parse(b):
    assert b[:4] == b'CR\x00\x00', b[:4]
    n = struct.unpack_from('<I', b, 4)[0]
    ents = []
    for i in range(n):
        h, off, size, z = struct.unpack_from('<IIII', b, 0x20 + 16 * i)
        ents.append((h, off, size, z))
    return n, ents
if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    n, ents = parse(b)
    print('entries', n, 'header', b[:0x20].hex())
    for h, off, size, z in ents:
        d = b[off:off+size]
        kind = 'txt' if all(32 <= c < 127 or c in (9, 10, 13) for c in d[:200]) else 'bin'
        print(f'{h:08x} off={off:#07x} size={size:6d} z={z} {kind} {d[:60]!r}')
