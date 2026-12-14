"""Analyseur des écrans Glyphix (B\\xb7), écrit d'après le code du firmware (voir NOTES_format_ecrans.md)."""
import struct, sys, glob

LEN_ROLES = {4, 8, 9, 12, 20, 21, 23, 24, 26, 28, 29, 30, 35, 38, 41, 45}
U8_ROLES = {0, 1, 2, 22, 11, 15, 31, 34, 36, 37, 39, 40, 43, 44, 46}

class R:
    def __init__(s, d): s.d, s.p = d, 0
    def u8(s): v = s.d[s.p]; s.p += 1; return v
    def u16(s): v = struct.unpack_from('<H', s.d, s.p)[0]; s.p += 2; return v
    def u32(s): v = struct.unpack_from('<I', s.d, s.p)[0]; s.p += 4; return v
    def str(s): n = s.u16(); v = s.d[s.p:s.p + n].decode('utf-8', 'replace'); s.p += n; return v
    def f32(s): v = struct.unpack_from('<f', s.d, s.p)[0]; s.p += 4; return v

def length(v):
    return (v >> 28, v & 0x0fffffff)

def style_list(r):
    out = []
    for _ in range(r.u16()):
        role = r.u16()
        if role in LEN_ROLES: val = ('L', length(r.u32()))
        elif role in U8_ROLES: val = ('u8', r.u8())
        elif role in (10, 27, 13): val = ('u32', hex(r.u32()))
        elif role == 7: val = ('border', r.u8(), length(r.u32()), hex(r.u32()))
        elif role in (25, 33): val = ('box', [length(r.u32()) for _ in range(4)])
        elif role == 19: val = ('str', r.str())
        elif role == 5:   # fond : u8 0 -> couleur u32, sinon chaine (image / degrade)
            k = r.u8(); val = ('bg', hex(r.u32())) if k == 0 else ('bg', r.str())
        elif role == 32: val = ('f32', r.f32())
        elif role == 3:   # animation : duree u32, courbe u8 (+ parametres), u16 images-cles (u16 %x100, styles)
            dur = r.u32(); ease = r.u8(); nf = 4 if ease == 5 else 3 if ease == 6 else 0
            params = [r.f32() for _ in range(nf)]
            kf = [(r.u16(), style_list(r)) for _ in range(r.u16())]
            val = ('anim', dur, ease, params, kf)
        elif role == 42:  # transform : u16 n x (u8 type, f32 [, f32 si type != 1])
            t = []
            for _ in range(r.u16()):
                ty = r.u8(); a = r.f32(); t.append((ty, a) if ty == 1 else (ty, a, r.f32()))
            val = ('transform', t)
        else:
            raise ValueError(f'role {role} non géré @ {r.p - 2:#x}')
        out.append((role, val))
    return out

def parse(d, verbose=False):
    r = R(d)
    assert r.u16() == 0xb742
    ver = r.u16(); size = r.u32(); n = r.u16(); r.p += n
    assert size == len(d) - 10, (size, len(d))
    assert r.u8() == 2
    imports = [(r.str(), r.str()) for _ in range(r.u16())]
    page = r.str()
    rules = []
    for _ in range(r.u16()):
        sel = r.str(); a = r.u8(); b = r.u8()
        subs = [r.str() for _ in range(r.u16())]
        rules.append((sel, a, b, subs))
    A = r.u16(); B = r.u16()
    lists_a = [style_list(r) for _ in range(A)]
    lists_b = []
    for _ in range(B - A):
        grp = []
        for _ in range(r.u16()):
            k = r.u8(); grp.append((k, style_list(r)))
        lists_b.append(grp)
    one = r.u8()
    strings = [r.d[r.p+2:r.p+2+struct.unpack_from('<H', r.d, r.p)[0]] for _ in range(1)] and []
    for _ in range(r.u16()):
        n = r.u16(); strings.append(r.d[r.p:r.p+n]); r.p += n
    def node():
        kind = r.u8()
        if kind == 2: return dict(kind=2, text=r.u16())
        if kind == 3: return dict(kind=3, ref=r.u16())
        assert kind == 1, f'type de noeud {kind} @ {r.p-1:#x}'
        tag = r.u16(); x = r.u16(); y = r.u16()
        attrs = [(r.u16(), r.u16()) for _ in range(r.u16())]
        kids = [node() for _ in range(r.u16())]
        return dict(kind=1, tag=tag, x=x, y=y, attrs=attrs, kids=kids)
    roots = [node() for _ in range(r.u16())]
    res = dict(imports=imports, page=page, rules=rules, A=lists_a, B=lists_b, one=one, strings=strings, roots=roots, end=r.p, size=len(d))
    return res

def fmt_value(b):
    if not b: return '""'
    k = b[0] & 3
    if k == 0: return repr(b[1:].decode('utf-8','replace'))
    if k == 2:
        i = b.index(0, 1) if 0 in b[1:] else len(b)
        args = bytes(c - 1 for c in b[1:i]).decode('latin1')
        return f'{{{{ {b[i+1:].decode("utf-8","replace")} }}}}' + (f' args={args!r}' if args else '') + (' [event]' if b[0] >> 2 else '')
    return f'<kind{k}:{b!r}>'

def dump(res):
    S = res['strings']
    def go(n, ind=0):
        if n['kind'] == 2: print('  ' * ind + 'TEXTE ' + fmt_value(S[n['text']])); return
        if n['kind'] == 3: print('  ' * ind + 'REF ' + repr(S[n['ref']])); return
        tag = S[n['tag']].decode('utf-8','replace')
        at = ' '.join(f'{S[a].decode()}={fmt_value(S[v])}' for a, v in n['attrs'])
        print('  ' * ind + f'<{tag} x={n["x"]} y={n["y"]} {at}>')
        for k in n['kids']: go(k, ind + 1)
    for rt in res['roots']: go(rt)

if __name__ == '__main__':
    ok = bad = 0
    files = sys.argv[1:] or glob.glob('corpus/*/*.tpl')
    for f in files:
        d = open(f, 'rb').read()
        try:
            res = parse(d)
            if res['one'] != 1: raise ValueError(f"octet 'one' = {res['one']}")
            if res['end'] != res['size']: raise ValueError(f"fin {res['end']:#x} != taille {res['size']:#x}")
            ok += 1
            if len(files) < 5:
                print(f, 'A', len(res['A']), 'B', len(res['B'])); dump(res)
                for i, g in enumerate(res['B']): print('  B', i, g)
        except Exception as e:
            bad += 1; print('ECHEC', f, e)
    print('ok', ok, 'echecs', bad)
