"""Lecture/ecriture d'images PGF (format 6 = 8 bits indexes + palette)."""
import struct, zlib
def read(d):
    assert d[:3] == b'PGF'
    w, h, stride, fmt = struct.unpack_from('<HHHH', d, 0x1c)
    pal_n, size = struct.unpack_from('<HI', d, 0x24)
    return w, h, stride, fmt, pal_n, size
def to_png(d, out):
    w, h, stride, fmt, pal_n, size = read(d)
    assert fmt & 0xff == 6, hex(fmt)
    off = 0x2a
    px = d[off: off + stride*h]                      # pixels (index 8 bits) d'abord
    po = off + stride*h                              # puis la palette, 4 octets B,G,R,A (premultiplie ?)
    pal = []
    for i in range(pal_n):
        b_, g_, r_, a_ = d[po+4*i:po+4*i+4]
        pal.append((r_, g_, b_, a_))
    rows = []
    for y in range(h):
        r = bytearray([0])
        for x in range(w):
            c = pal[px[y*stride + x]]
            r += bytes(c)   # ordre a verifier (RGBA / BGRA)
        rows.append(bytes(r))
    raw = b''.join(rows)
    def chunk(t, b): return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    open(out, 'wb').write(png)
if __name__ == '__main__':
    import sys
    d = open(sys.argv[1], 'rb').read(); print(read(d), len(d)); to_png(d, sys.argv[2])
