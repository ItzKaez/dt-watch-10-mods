"""Installe une appli maison sur la montre montee en realUpan (partition systeme = F:).
    python installer.py com.example.myapp.pkg icone.png     (ou --remove com.example.myapp)
Regles trouvees : pkg dans /gui/pkgs ET /gui/apps, entree dans PKGS.DB, icone du lanceur dans
/data/FILES/com.dtno1.app-store/ICON/<id>.jpg (sinon desinstallee au demarrage)."""
import json, os, shutil, sys, re
from glyphix_pkg import store_icon
F = os.environ.get('WATCH_SYS', 'F:') + '/'
ICON = F + 'data/FILES/com.dtno1.app-store/ICON/'

def _db():
    p = F + 'gui/pkgs/PKGS.DB'; return p, json.load(open(p))

def appid_of(pkg):
    d = open(pkg, 'rb').read() if isinstance(pkg, str) else pkg
    m = re.search(rb'\x01\x00\x02\x01.{4}(..)', d, re.S)
    n = int.from_bytes(m.group(1), 'little'); return d[m.end():m.end() + n].decode()

def install(pkg_path, icon_png):
    from PIL import Image
    aid = appid_of(pkg_path)
    for d in ('gui/pkgs/', 'gui/apps/'): shutil.copy(pkg_path, F + d + aid + '.pkg')
    open(ICON + aid + '.jpg', 'wb').write(store_icon(Image.open(icon_png)))
    p, db = _db()
    db['apps'][aid] = {"path": f"/gui/pkgs/{aid}.pkg", "uri": f"pkg://{aid}"}
    open(p, 'w').write(json.dumps(db, separators=(',', ':')))
    print('installe', aid)

def remove(aid):
    for f in (F + 'gui/pkgs/' + aid + '.pkg', F + 'gui/apps/' + aid + '.pkg', ICON + aid + '.jpg'):
        if os.path.exists(f): os.remove(f)
    p, db = _db(); db['apps'].pop(aid, None)
    open(p, 'w').write(json.dumps(db, separators=(',', ':'))); print('supprime', aid)

if __name__ == '__main__':
    if sys.argv[1] == '--remove': remove(sys.argv[2])
    else: install(sys.argv[1], sys.argv[2])
