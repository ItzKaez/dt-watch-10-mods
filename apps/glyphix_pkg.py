"""
Fabrication de paquets Glyphix (.pkg) pour la DT Watch 10 - outil maison.

Format (reconstitue a partir des applis d'origine) :
  'CR\\0\\0' + u32 nb_fichiers + 24 octets nuls
  table de nb x 16 octets : fnv1a32(chemin relatif), offset, taille, 0   (triee par hash)
  puis les donnees des fichiers bout a bout.
"""
import struct, zlib

def fnv1a(s: str) -> int:
    h = 0x811c9dc5
    for c in s.encode():
        h = ((h ^ c) * 0x01000193) & 0xffffffff
    return h

def build_pkg(files: dict) -> bytes:
    ents = sorted(((fnv1a(p) if isinstance(p, str) else p, d) for p, d in files.items()), key=lambda e: e[0])
    hdr = b'CR\x00\x00' + struct.pack('<I', len(ents)) + bytes(24)
    off = len(hdr) + 16 * len(ents)
    table, blob = b'', b''
    for h, d in ents:
        table += struct.pack('<IIII', h, off + len(blob), len(d), 0)
        blob += d
    return hdr + table + blob

def s16(s: str) -> bytes:
    b = s.encode('utf-8'); return struct.pack('<H', len(b)) + b

def manifest(appid, version, icon, names: dict, pages: list, entry='', flags=2):
    """names = {'': 'Nom', 'zh-CN': '...'} ; pages = [(nom, chemin, flags)] (0xc0 = page de lancement)"""
    out = bytes.fromhex('aeb56801') + bytes(4) + bytes.fromhex('01000201') + struct.pack('<I', flags)
    out += s16(appid) + b'\x00\x00' + s16(version) + s16(icon)
    nb = struct.pack('<H', len(names)) + b''.join(s16(loc) + b'\x01' + s16(n) for loc, n in names.items())
    out += struct.pack('<H', len(nb)) + nb
    pb = s16(entry) + struct.pack('<H', len(pages)) + b''.join(bytes([fl]) + s16(n) + (s16(p) if fl & 0x40 else b'') for n, p, fl in pages)
    out += struct.pack('<H', len(pb)) + b'\x00\x00' + pb if False else struct.pack('<H', len(pb)) + pb
    out += bytes.fromhex('01000000000000')
    return out

def i18n(d: dict) -> bytes:
    return struct.pack('<H', len(d)) + b''.join(s16(k) + s16(v) for k, v in d.items())

def pgf_indexed(w, h, pixels, palette):
    """pixels: liste de w*h index ; palette: liste de (r,g,b,a). Format 6 (8 bits indexes)."""
    stride = (w + 15) & ~15
    px = bytearray(stride * h)
    for y in range(h):
        px[y*stride:y*stride + w] = bytes(pixels[y*w:(y+1)*w])
    pal = b''.join(bytes((b, g, r, a)) for r, g, b, a in palette)
    data = bytes(px) + pal
    hdr = bytearray(b'PGF\x00' + bytes(0x10)) + struct.pack('<II', 1, 0x1c)
    hdr += struct.pack('<HHHH', w, h, stride, 6) + struct.pack('<HI', len(palette), len(data))
    assert len(hdr) == 0x2a
    return bytes(hdr) + data

def store_icon(img):
    """Icone du lanceur, posee dans /1:/data/files/com.dtno1.app-store/icon/<appid>.jpg (malgre l'extension, ce n'est
    pas du JPEG) : en-tete 16 octets, palette 256 x BGRA, 92x92 pixels indexes 8 bits.
    SANS ce fichier, le lanceur desinstalle l'appli a chaque demarrage. img = image PIL (redimensionnee en 92x92)."""
    from PIL import Image
    im = img.convert('RGBA').resize((92, 92), Image.LANCZOS)
    q = im.quantize(256, method=Image.Quantize.FASTOCTREE)
    pal = q.getpalette('RGBA')[:1024]
    pal += [0] * (1024 - len(pal))
    pb = b''.join(bytes((pal[i+2], pal[i+1], pal[i], pal[i+3])) for i in range(0, 1024, 4))
    return bytes.fromhex('4b0010 25005cc005' .replace(' ', '')) + bytes(8) + pb + q.tobytes()
