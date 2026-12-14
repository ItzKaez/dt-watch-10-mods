"""
Mini-compilateur d'écrans Glyphix : on décrit l'écran en Python, on obtient le binaire B\\xb7.

    E('Div', {'class': 'window'}, style={'backgroundColor': 0xff000000}, kids=[
        E('P', kids=[T('Bonjour')]),
        E('Image', {'src': '/assets/images/x.png', 'click': ev('this.onTap')}),
        E('P', kids=[T(expr('this.score'))]),
    ])
"""
import struct
from tpl_build import build

# rôles (hypothèse : ordre alphabétique étendu, voir NOTES_format_ecrans.md)
ROLE = dict(alignContent=0, alignItems=1, alignSelf=2, animation=3, backdropFilter=4, backgroundColor=5,
            border=7, borderRadius=8, bottom=9, color=10, display=11, flex=13, flexDirection=15, fontFamily=19,
            fontSize=20, height=21, justifyContent=22, left=23, lineHeight=24, margin=25, maxHeight=26,
            maxLines=27, maxWidth=28, minHeight=29, minWidth=30, objectFit=31, opacity=32, padding=33,
            position=34, right=35, scrollSnapAlign=36, scrollSnapType=37, strokeWidth=38, textAlign=39,
            textOverflow=40, top=41, transform=42, visibility=43, width=45, zIndex=46)
LEN = {ROLE[k] for k in ('backdropFilter', 'borderRadius', 'bottom', 'fontSize', 'height', 'left', 'lineHeight',
                         'maxHeight', 'maxWidth', 'minHeight', 'minWidth', 'right', 'strokeWidth', 'top', 'width')}
U8 = {ROLE[k] for k in ('alignContent', 'alignItems', 'alignSelf', 'display', 'flexDirection', 'justifyContent',
                        'objectFit', 'position', 'scrollSnapAlign', 'scrollSnapType', 'textAlign', 'textOverflow',
                        'visibility', 'zIndex')}

class expr(str): pass          # valeur liée : {{ ... }}
class ev(str): pass            # gestionnaire d'événement

def E(tag, attrs=None, style=None, kids=None, if_=None, elif_=None, else_=False, for_=None):
    """if_/elif_ = expression JS ; else_=True ; for_ = ('this.liste', 'item') ou ('this.liste', 'item', 'i')"""
    return dict(kind=1, tag=tag, attrs=attrs or {}, style=style or {}, kids=kids or [],
                if_=if_, elif_=elif_, else_=else_, for_=for_)
def T(text):
    return dict(kind=2, text=text)

def _args(scope):
    """Variables de boucle visibles : octets (index+1), 0, noms separes par ',', 0."""
    if not scope: return b'\x00'
    return bytes(i + 1 for i in range(len(scope))) + b'\x00' + ','.join(scope).encode() + b'\x00'

def _val_bytes(v, scope=()):
    if isinstance(v, ev): return b'\x06' + _args(scope) + v.encode()
    if isinstance(v, expr): return b'\x02' + _args(scope) + v.encode()
    return b'\x00' + str(v).encode()

def _style(style):
    out = []
    for name, v in sorted(style.items(), key=lambda kv: ROLE[kv[0]]):
        r = ROLE[name]
        if r in LEN: out.append((r, ('L', v)))            # v = (unité, valeur)
        elif r in U8: out.append((r, ('u8', v)))
        elif r == ROLE['backgroundColor']: out.append((r, ('bg', hex(v))))
        elif r == ROLE['color']: out.append((r, ('u32', hex(v))))
        elif r == ROLE['opacity']: out.append((r, ('f32', v)))
        elif r in (ROLE['margin'], ROLE['padding']): out.append((r, ('box', v)))
        elif r == ROLE['fontFamily']: out.append((r, ('str', v)))
        else: raise ValueError(name)
    return out

def compile_page(root, page_js='index.js'):
    strings, idx = [], {}
    def S(b):
        if b not in idx: idx[b] = len(strings); strings.append(b)
        return idx[b]
    S(b'')
    B = []
    def conv(n, scope=()):
        if n['kind'] == 2: return dict(kind=2, text=S(_val_bytes(n['text'], scope)))
        y = 0xffff
        if n['style']:
            B.append([(0, _style(n['style']))]); y = len(B) - 1
        attrs = []
        if n.get('if_'): attrs.append((S(b''), S(b'\x02' + _args(scope) + n['if_'].encode())))
        if n.get('elif_'): attrs.append((S(b''), S(b'\x06' + _args(scope) + n['elif_'].encode())))
        if n.get('else_'): attrs.append((S(b''), S(b'\x08')))
        inner = scope
        if n.get('for_'):
            lst, *names = n['for_']
            attrs.append((S(b''), S(b'\x0e' + _args(scope) + lst.encode())))
            inner = tuple(scope) + tuple(names)
        attrs += [(S(k.encode()), S(_val_bytes(v, inner))) for k, v in n['attrs'].items()]
        return dict(kind=1, tag=S(n['tag'].encode()), x=0, y=y, attrs=attrs, kids=[conv(k, inner) for k in n['kids']])
    roots = [conv(root)]
    res = dict(imports=[], page=page_js, rules=[], A=[], B=B, strings=strings, roots=roots)
    return build(res)

# --- Valeurs d'enum deduites du corpus (les plus frequentes), a confirmer sur la montre ---
CENTER = 4            # alignItems / justifyContent : centre
TEXT_CENTER = 0x44    # textAlign : centre horizontal + vertical
DP = lambda v: (2, int(v * 100))
PCT = lambda v: (3, int(v * 100))

def Screen(kids, bg=0xff000000, marge_h=16, marge_v=22, **kw):
    """Ecran plein avec marges de securite (coins arrondis de la montre) et contenu centre.
    padding = (haut, droite, bas, gauche) en dp."""
    style = dict(width=PCT(100), height=PCT(100), backgroundColor=bg,
                 padding=[DP(marge_v), DP(marge_h), DP(marge_v), DP(marge_h)],
                 alignItems=CENTER, justifyContent=CENTER)
    style.update(kw.pop('style', {}))
    return E('Div', kw.pop('attrs', {}), style=style, kids=kids, **kw)
