"""Example app 'Counter' (com.example.counter): safe margins, centering, click events, data binding,
if/else and for loops, @system.vibrate.
    python build.py   ->  com.example.counter.pkg + icon.png
    python ../../installer.py com.example.counter.pkg icon.png      (watch system partition mounted, see docs)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import glyphix_pkg as g
from ui import E, T, expr, ev, compile_page, Screen, DP, PCT, CENTER, TEXT_CENTER

PAGE_JS = """import vibrator from "@system.vibrate"
export default {
  data: { count: 0, hist: [] },
  onInit() { console.info("compteur v2 onInit") },
  inc() {
    this.count++
    try { vibrator.vibrate({ mode: "short" }) } catch (e) { console.error("vib " + e) }
  },
  reset() {
    if (this.count > 0) {
      const h = this.hist.slice(0, 2)
      h.unshift(this.count)
      this.hist = h
    }
    this.count = 0
  }
}
"""

APP_JS = """export default {
  onCreate() { console.info('compteur onCreate') },
  onDestroy() { console.info('compteur onDestroy') }
}
"""

def bouton(txt, handler, couleur):
    return E('Div', {'click': ev(handler)},
             style=dict(width=PCT(80), height=DP(36), backgroundColor=couleur, borderRadius=DP(18),
                        margin=[DP(4), DP(0), DP(4), DP(0)], alignItems=CENTER, justifyContent=CENTER),
             kids=[E('Text', style=dict(color=0xffffffff, fontSize=DP(20), textAlign=TEXT_CENTER), kids=[T(txt)])])

def page():
    return Screen(bg=0xff101820, kids=[
        E('Text', style=dict(color=0xffb0bec5, fontSize=DP(16), textAlign=TEXT_CENTER), kids=[T('Compteur')]),
        E('Text', style=dict(color=0xff40e0ff, fontSize=DP(56), textAlign=TEXT_CENTER), kids=[T(expr('this.count'))]),
        # condition : message a partir de 10
        E('Text', if_='this.count >= 10', style=dict(color=0xffffd54f, fontSize=DP(14), textAlign=TEXT_CENTER),
          kids=[T('Bravo !')]),
        E('Text', else_=True, style=dict(color=0xff607d8b, fontSize=DP(14), textAlign=TEXT_CENTER),
          kids=[T('Touche +1')]),
        bouton('+1', 'this.inc', 0xff2e7d32),
        bouton('Remise a zero', 'this.reset', 0xff8e2424),
        # liste : 3 derniers scores
        # flexDirection 33 = ligne (valeur la plus frequente du corpus, a confirmer)
        E('Div', style=dict(flexDirection=33), kids=[
            E('Text', for_=('this.hist', 'v'), style=dict(color=0xff90a4ae, fontSize=DP(14),
                                                         margin=[DP(0), DP(6), DP(0), DP(6)]),
              kids=[T(expr('v'))]),
        ]),
    ])

def main():
    files = {
        'manifest.json': g.manifest('com.example.counter', '2.0.0', '/assets/images/icon.png',
                                    {'': 'Compteur', 'zh-CN': 'Compteur'},
                                    [('Opening', '/pages/loading/Opening', 0xc0)], entry='Opening', flags=0x16),
        'app.js': APP_JS.encode(),
        'pages/loading/Opening.js': PAGE_JS.encode(),
        0xf5b65073: compile_page(page(), 'Opening.js'),
        'i18n/default': g.i18n({'app_name': 'Compteur'}),
    }
    from PIL import Image, ImageDraw
    big = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.ellipse((8, 8, 248, 248), fill=(46, 125, 50, 255))
    d.rectangle((112, 60, 144, 196), fill=(255, 255, 255, 255)); d.rectangle((60, 112, 196, 144), fill=(255, 255, 255, 255))
    big.save(os.path.join(HERE, 'icon.png'))       # launcher icon for installer.py
    im = big.resize((64, 64), Image.LANCZOS)
    q = im.quantize(255, method=Image.Quantize.FASTOCTREE)
    pal = q.getpalette('RGBA')[:255 * 4]
    files['assets/images/icon.png'] = g.pgf_indexed(64, 64, list(q.tobytes()),
                                                     [tuple(pal[i:i + 4]) for i in range(0, len(pal), 4)])
    out = os.path.join(HERE, 'com.example.counter.pkg')
    open(out, 'wb').write(g.build_pkg(files))
    print('OK', out)

if __name__ == '__main__':
    main()
