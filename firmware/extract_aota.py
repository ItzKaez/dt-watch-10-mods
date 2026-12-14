"""Extract the parts of an Actions AOTA (OTA) firmware container. Read-only on the input."""
import struct, sys, os, zlib
src = sys.argv[1]; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
b = open(src, 'rb').read()
assert b[:4] == b'AOTA', 'not an AOTA file'
i = 0x200
while i + 32 <= len(b):
    name = b[i:i+16].split(b'\0')[0]
    if not name: break
    off, size, _, crc = struct.unpack('<IIII', b[i+16:i+32])
    data = b[off:off+size]
    open(os.path.join(out, name.decode()), 'wb').write(data)
    print(f'{name.decode():12s} off=0x{off:07x} size={size:8d} crc_hdr=0x{crc:08x} crc32=0x{zlib.crc32(data):08x} head={data[:16].hex()}')
    i += 32
