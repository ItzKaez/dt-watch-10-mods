"""Example app 'Torch' (com.example.torch): full-screen white page, brightness forced to max and screen kept on,
previous brightness restored on exit (@system.brightness).
    python build.py   ->  com.example.torch.pkg + icon.png
    python ../../installer.py com.example.torch.pkg icon.png
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import glyphix_pkg as g
from ui import E, compile_page, PCT

APP_JS = """export default {
  onCreate() { console.info('torch onCreate') },
  onDestroy() { console.info('torch onDestroy') }
}
"""

PAGE_JS = """import brightness from "@system.brightness"

export default {
  data: {},
  onInit() {
    try {
      brightness.getValue({ success: (d) => { this.oldValue = d.value } })
      brightness.getMode({ success: (d) => { this.oldMode = d.mode } })
      brightness.setMode({ mode: 0 })
      brightness.setValue({ value: 255 })
      brightness.setKeepScreenOn({ keepScreenOn: true })
    } catch (e) { console.error('torch brightness ' + e) }
  },
  onDestroy() {
    try {
      brightness.setKeepScreenOn({ keepScreenOn: false })
      if (this.oldValue !== undefined) brightness.setValue({ value: this.oldValue })
      if (this.oldMode !== undefined) brightness.setMode({ mode: this.oldMode })
    } catch (e) { console.error('torch restore ' + e) }
  }
}
"""

def page():
    # a plain white full-screen Div
    return E('Div', style=dict(width=PCT(100), height=PCT(100), backgroundColor=0xffffffff))

def icon(size):
    pal = [(0, 0, 0, 0), (255, 214, 10, 255), (255, 245, 180, 255)]
    px, c = [], (size - 1) / 2
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c)
            px.append(2 if r < size * 0.22 else 1 if r < size * 0.46 else 0)
    return px, pal

def main():
    px, pal = icon(64)
    files = {
        'manifest.json': g.manifest('com.example.torch', '1.0.0', '/assets/images/icon.png',
                                    {'': 'Torch', 'zh-CN': 'Torch'},
                                    [('Opening', '/pages/loading/Opening', 0xc0)], entry='Opening', flags=0x16),
        'app.js': APP_JS.encode(),
        'pages/loading/Opening.js': PAGE_JS.encode(),
        0xf5b65073: compile_page(page(), 'Opening.js'),   # compiled template of the Opening page
        'assets/images/icon.png': g.pgf_indexed(64, 64, px, pal),
        'i18n/default': g.i18n({'app_name': 'Torch'}),
    }
    out = os.path.join(HERE, 'com.example.torch.pkg')
    open(out, 'wb').write(g.build_pkg(files))
    from PIL import Image
    px, pal = icon(256)
    im = Image.new('RGBA', (256, 256)); im.putdata([pal[i] for i in px]); im.save(os.path.join(HERE, 'icon.png'))
    print('OK', out)

if __name__ == '__main__':
    main()
