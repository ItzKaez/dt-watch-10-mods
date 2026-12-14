"""Decompress Actions 'LZMA' block-chained parts (each block: 'LZMA', hdr_size, comp_size, raw_size, then an XZ stream)."""
import struct, sys, lzma, os
for src in sys.argv[1:]:
    b = open(src, 'rb').read(); i = 0; out = bytearray(); n = 0
    while i + 16 <= len(b) and b[i:i+4] == b'LZMA':
        _, h, c, u = struct.unpack('<4sIII', b[i:i+16])
        blk = lzma.decompress(b[i+h:i+h+c], format=lzma.FORMAT_XZ)
        assert len(blk) == u, (src, n, len(blk), u)
        out += blk; i += h + c; n += 1
    dst = os.path.splitext(src)[0] + '.raw'
    open(dst, 'wb').write(out)
    print(f'{os.path.basename(src):12s} blocks={n:3d} -> {len(out):8d} bytes, leftover={len(b)-i}')
