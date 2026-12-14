"""
Actions AOTA OTA container + 'LZMA' block chains + ACTHHTCA app image checksums.
Reverse-engineered from the official DT Watch 10 (C182/T66) OTA V1.55.13.
Rebuilding the untouched official file with these functions gives it back byte for byte.
"""
import lzma, re, struct, zlib

BASE = 0x10000000          # app.bin load address (Thumb code)
OFFICIAL_SHA256 = 'f7bb3ab4094b8c9f2a4b70af2c7a6164b23d6ca856c029321ee57d70c8052ba7'
OFFICIAL_URL = 'https://assets2.dt1pro.cn/fw/25/05/21/1747797177664.bin'

# ---------- conteneur AOTA ----------
def aota_parse(b):
    assert b[:4] == b'AOTA'
    ents = []; i = 0x200
    while b[i:i+16].strip(b'\0'):
        name = b[i:i+16].split(b'\0')[0].decode()
        off, size, _, crc = struct.unpack_from('<IIII', b, i + 16)
        assert zlib.crc32(b[off:off+size]) == crc, name
        ents.append([name, b[off:off+size], off]); i += 32
    return b[:0x200], ents, len(b)

def aota_build(hdr, ents, align, total, changed={}, bump=None):
    """Garde les offsets d'origine ; decale les suivants (aligne) seulement si une entree grossit."""
    xml_name, xml, _ = ents[0]; assert xml_name == 'ota.xml'
    xml = xml.decode()
    if bump:  # nouvelle version pour que la montre accepte une nouvelle mise a jour
        xml = xml.replace('<version_code>0x10000</version_code>', '<version_code>%#x</version_code>' % bump[0])
        xml = xml.replace('<version_name>1.00_2505171200</version_name>', '<version_name>%s</version_name>' % bump[1])
    # ota.xml : on ne met a jour que les entrees modifiees (changed = {nom: valeurs})
    # - TEMP / app.bin (stockes tels quels) : file_size = orig_size = taille, checksum = crc32(donnees)
    for name, data, _ in ents[1:]:
        if name not in changed: continue
        size, orig, cks = changed[name]
        blk = re.compile(r'(<file_name>' + re.escape(name) + r'</file_name>\s*<file_size>)0x[0-9a-f]+(</file_size>\s*<orig_size>)0x[0-9a-f]+(</orig_size>\s*<checksum>)0x[0-9a-f]+(</checksum>)', re.S)
        xml, n = blk.subn(lambda m: f'{m.group(1)}{size:#x}{m.group(2)}{orig:#x}{m.group(3)}{cks:#010x}{m.group(4)}', xml, count=1)
        assert n == 1, name
    ents = [[xml_name, xml.encode(), ents[0][2]]] + ents[1:]
    out = bytearray(hdr) + bytearray(0x200)        # 0x000-0x3ff : en-tete + table
    tbl = 0x200; shift = 0
    up = lambda x: x + (-x) % align
    for name, data, orig_off in ents:
        off = orig_off + shift
        if off < len(out):
            off = up(len(out)); shift = off - orig_off
        out += bytes(off - len(out))
        out += data
        struct.pack_into('<16sIIII', out, tbl, name.encode(), off, len(data), 0, zlib.crc32(data)); tbl += 32
    out += bytes(max(up(len(out)), total + shift) - len(out))
    struct.pack_into('<I', out, 0x14, len(out))
    struct.pack_into('<I', out, 0x18, zlib.crc32(out[0x400:]))
    struct.pack_into('<I', out, 0x04, zlib.crc32(out[8:0x400]))
    return bytes(out)

# ---------- blocs LZMA (XZ) ----------
def lzma_unpack(b):
    out = bytearray(); i = 0
    while i < len(b):
        _, h, c, u = struct.unpack_from('<4sIII', b, i)
        out += lzma.decompress(b[i+h:i+h+c], format=lzma.FORMAT_XZ); i += h + c
    return bytes(out)

def lzma_pack(raw, blk=0x8000):
    out = bytearray()
    for i in range(0, len(raw), blk):
        u = raw[i:i+blk]
        c = lzma.compress(u, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64,
                          filters=[{'id': lzma.FILTER_LZMA2, 'preset': 6, 'dict_size': 8 << 20}])
        out += struct.pack('<4sIII', b'LZMA', 16, len(c), len(u)) + c
    return bytes(out)

# ---------- image app (en-tete ACTHHTCA) ----------
def app_fix_sums(app):
    app = bytearray(app)
    size = struct.unpack_from('<I', app, 0x18)[0]
    body = app[0x200:0x200+size]
    struct.pack_into('<I', app, 0x1c, (~sum(struct.unpack_from(f'<{len(body)//4}I', body))) & 0xffffffff)
    w = list(struct.unpack_from('<128I', app, 0)); w[8] = 0
    struct.pack_into('<I', app, 0x20, (~sum(w)) & 0xffffffff)
    return bytes(app)
