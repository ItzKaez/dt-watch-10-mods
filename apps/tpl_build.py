"""Écriture des écrans Glyphix (B\\xb7) à partir de la structure produite par tpl_parse.parse()."""
import struct
from tpl_parse import LEN_ROLES, U8_ROLES

class W:
    def __init__(s): s.b = bytearray()
    def u8(s, v): s.b += bytes([v])
    def u16(s, v): s.b += struct.pack('<H', v)
    def u32(s, v): s.b += struct.pack('<I', v)
    def f32(s, v): s.b += struct.pack('<f', v)
    def str(s, v): e = v.encode('utf-8') if isinstance(v, str) else v; s.u16(len(e)); s.b += e

def L(w, unit_val): unit, val = unit_val; w.u32((unit << 28) | val)

def style_list(w, lst):
    w.u16(len(lst))
    for role, val in lst:
        w.u16(role)
        kind = val[0]
        if kind == 'L': L(w, val[1])
        elif kind == 'u8': w.u8(val[1])
        elif kind == 'u32': w.u32(int(val[1], 16))
        elif kind == 'border': w.u8(val[1]); L(w, val[2]); w.u32(int(val[3], 16))
        elif kind == 'box': [L(w, x) for x in val[1]]
        elif kind == 'str': w.str(val[1])
        elif kind == 'bg':
            if isinstance(val[1], str) and val[1].startswith('0x'): w.u8(0); w.u32(int(val[1], 16))
            else: w.u8(1); w.str(val[1])
        elif kind == 'f32': w.f32(val[1])
        elif kind == 'anim':
            _, dur, ease, params, kf = val
            w.u32(dur); w.u8(ease); [w.f32(p) for p in params]
            w.u16(len(kf))
            for pct, sl in kf: w.u16(pct); style_list(w, sl)
        elif kind == 'transform':
            w.u16(len(val[1]))
            for t in val[1]:
                w.u8(t[0]); w.f32(t[1])
                if t[0] != 1: w.f32(t[2])
        else: raise ValueError(kind)

def node(w, n):
    w.u8(n['kind'])
    if n['kind'] == 2: w.u16(n['text']); return
    if n['kind'] == 3: w.u16(n['ref']); return
    w.u16(n['tag']); w.u16(n['x']); w.u16(n['y'])
    w.u16(len(n['attrs']))
    for a, v in n['attrs']: w.u16(a); w.u16(v)
    w.u16(len(n['kids']))
    for k in n['kids']: node(w, k)

def build(res, header_extra=b''):
    w = W()
    w.u8(2)
    w.u16(len(res['imports']))
    for a, b in res['imports']: w.str(a); w.str(b)
    w.str(res['page'])
    w.u16(len(res['rules']))
    for sel, a, b, subs in res['rules']:
        w.str(sel); w.u8(a); w.u8(b); w.u16(len(subs)); [w.str(x) for x in subs]
    A = len(res['A']); w.u16(A); w.u16(A + len(res['B']))
    for sl in res['A']: style_list(w, sl)
    for grp in res['B']:
        w.u16(len(grp))
        for k, sl in grp: w.u8(k); style_list(w, sl)
    w.u8(1)
    w.u16(len(res['strings']))
    for s in res['strings']: w.str(s)
    w.u16(len(res['roots']))
    for r in res['roots']: node(w, r)
    body = bytes(w.b)
    head = struct.pack('<HHIH', 0xb742, 0, len(header_extra) + 2 + len(body) - 0, len(header_extra)) + header_extra
    # taille = longueur totale - 10
    total = 10 + len(header_extra) + len(body)
    head = struct.pack('<HHIH', 0xb742, 0, total - 10, len(header_extra)) + header_extra
    return head + body

if __name__ == '__main__':
    import glob, sys
    from tpl_parse import parse
    ok = bad = 0
    for f in glob.glob('corpus/*/*.tpl'):
        d = open(f, 'rb').read()
        res = parse(d)
        n = struct.unpack_from('<H', d, 8)[0]
        out = build(res, d[10:10 + n])
        if out == d: ok += 1
        else:
            bad += 1
            i = next((i for i in range(min(len(out), len(d))) if out[i] != d[i]), None)
            print('DIFF', f, len(out), len(d), 'premier ecart', i)
    print('identiques', ok, 'differents', bad)
