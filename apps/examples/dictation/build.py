"""Example app 'Dictation' (com.example.dictation): tap, speak (up to 30 s), tap again -> the text appears.
The watch records MP3 (16 kHz mono, @system.media createAudioRecord), base64-encodes it and POSTs it through
Wear Pro's network bridge to your own relay (dictation-relay/), which calls Whisper (Groq) and returns the text.
Last 10 results are kept (Historique). Tap the 'Format' line to switch opus (default, best) / mp3 / pcm
(raw, best quality but the watch runs out of memory past ~3 s, so it is capped at 3 s).
    python build.py https://<your-relay>.vercel.app/api/transcrire <DICTEE_TOKEN>  ->  com.example.dictation.pkg
    python ../../installer.py com.example.dictation.pkg icon_source.png
Never publish a .pkg built with your token. UI strings are in French; edit PAGE_JS/page() to translate.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import glyphix_pkg as g
from ui import E, T, expr, ev, compile_page, Screen, DP, PCT, CENTER, TEXT_CENTER

URL = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('DICTEE_URL', '')
if not URL:
    sys.exit('usage: python build.py <relay URL> [token]')
JETON = sys.argv[2] if len(sys.argv) > 2 else os.environ.get('DICTEE_TOKEN', '')

PAGE_JS = r"""import media from "@system.media"
import file from "@system.file"
import fetch from "@system.fetch"
import network from "@system.network"
import storage from "@system.storage"
import vibrator from "@system.vibrate"
const RELAIS = __URL__
const JETON = __JETON__
const DUREE_MAX = 30
// file.read ne rend qu'un bloc de 4096 octets a la fois : on lit tout le fichier par morceaux
function enOctets(d) {
  if (!d) return new Uint8Array(0)
  if (d instanceof ArrayBuffer) return new Uint8Array(d)
  if (d.buffer instanceof ArrayBuffer) return new Uint8Array(d.buffer, d.byteOffset || 0, d.byteLength)
  if (typeof d == "string") { const u = new Uint8Array(d.length); for (let i = 0; i < d.length; i++) u[i] = d.charCodeAt(i) & 255; return u }
  return new Uint8Array(d)
}
async function lireTout(uri) {
  const morceaux = []; let pos = 0; let premier = null
  for (let i = 0; i < 4000; i++) {
    const u = enOctets(await file.read({ uri: uri, position: pos, length: 4096 }))
    if (!u.length) break
    if (i == 1 && premier && u.length == premier.length && u[0] == premier[0] && u[7] == premier[7] && u[u.length - 1] == premier[premier.length - 1]) break
    if (i == 0) premier = u
    morceaux.push(u); pos += u.length
    if (u.length < 4096) break
  }
  const tout = new Uint8Array(pos); let o = 0
  for (const m of morceaux) { tout.set(m, o); o += m.length }
  console.info("dictee fichier " + pos + " octets")
  return tout
}
const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
function enBase64(u) {
  const out = []; let i = 0
  for (; i + 2 < u.length; i += 3) {
    const n = (u[i] << 16) | (u[i + 1] << 8) | u[i + 2]
    out.push(B64[n >> 18] + B64[(n >> 12) & 63] + B64[(n >> 6) & 63] + B64[n & 63])
  }
  if (i < u.length) {
    const n = (u[i] << 16) | ((i + 1 < u.length ? u[i + 1] : 0) << 8)
    out.push(B64[n >> 18] + B64[(n >> 12) & 63] + (i + 1 < u.length ? B64[(n >> 6) & 63] : "=") + "=")
  }
  return out.join("")
}
function vib() { try { vibrator.vibrate({ mode: "short" }) } catch (e) {} }
export default {
  data: { etat: "pret", texte: "Touche le bouton et parle", reste: 0, histo: [], voirHisto: false, fmt: "opus", infoFmt: "Format opus" },
  rec: null, uri: "", minuteur: null, debut: 0, max: 30,
  onInit() {
    try { this.rec = media.createAudioRecord() } catch (e) { this.texte = "Micro indisponible" }
    storage.get({ key: "dictee.fmt", success: (v) => { if (v == "mp3" || v == "opus" || v == "pcm") { this.fmt = v; this.infoFmt = "Format " + v } } })
    storage.get({ key: "dictee.histo", success: (v) => { try { this.histo = JSON.parse(v) || [] } catch (e) {} } })
  },
  onDestroy() { if (this.etat == "ecoute") { try { this.rec.stop() } catch (e) {} } },
  bouton() {
    if (this.etat == "pret") this.demarrer()
    else if (this.etat == "ecoute") this.arreter()
  },
  demarrer() {
    if (!this.rec) return
    this.uri = "internal://tmp/dictee_" + Date.now() + "." + this.fmt
    const that = this
    this.rec.start({ sample: 16000, channel: 1, uri: this.uri,
      success: () => {
        vib()
        that.etat = "ecoute"; that.debut = Date.now(); that.max = that.fmt == "pcm" ? 3 : DUREE_MAX; that.reste = that.max; that.texte = "J'ecoute..."
        that.minuteur = setInterval(() => {
          that.reste = that.max - Math.floor((Date.now() - that.debut) / 1000)
          if (that.reste <= 0) that.arreter()
        }, 500)
      },
      fail: () => { that.texte = "Erreur micro, reessaie" },
      complete: () => {} })
  },
  arreter() {
    if (this.minuteur) { clearInterval(this.minuteur); this.minuteur = null }
    try { this.rec.stop() } catch (e) {}
    vib()
    if (Date.now() - this.debut < 1000) { this.etat = "pret"; this.texte = "Trop court"; return }
    this.etat = "envoi"; this.texte = "Transcription..."
    setTimeout(() => this.envoyer(), 900)
  },
  async envoyer() {
    try {
      if (!(await network.getType()).online) { this.fin("Pas de reseau (Wear Pro ouvert ?)"); return }
      const octets = await lireTout(this.uri)
      if (octets.length < 2000) { this.fin("Enregistrement vide"); return }
      const b64 = enBase64(octets)
      const t0 = Date.now()
      const entetes = { "Content-Type": "application/json" }
      if (JETON) entetes["X-Dictee-Token"] = JETON
      const r = await fetch.fetch({ url: RELAIS, method: "POST", header: entetes,
        data: JSON.stringify({ audio: b64, format: this.fmt, langue: "fr" }) })
      this.infoFmt = this.fmt + " " + Math.round(octets.length / 1024) + " Ko, " + ((Date.now() - t0) / 1000).toFixed(1) + " s"
      let res = null
      try { res = JSON.parse(r.data) } catch (e) {}
      if (r.code == 200 && res && res.ok) {
        const t = res.texte || "(rien entendu)"
        const h = this.histo.slice(0, 9); h.unshift(t); this.histo = h
        storage.set({ key: "dictee.histo", value: JSON.stringify(h) })
        vib(); this.fin(t)
      } else {
        this.fin("Erreur " + r.code + (res && res.erreur ? " : " + res.erreur : ""))
      }
    } catch (e) {
      console.error("dictee " + e)
      // fetch rejette aussi les reponses 4xx/5xx : on affiche le code s'il y en a un
      const code = e && (e.code || e.status)
      this.fin(code ? "Erreur relais " + code : "Relais injoignable")
    }
    try { file.remove({ uri: this.uri }) } catch (e) {}
  },
  changerFormat() {
    if (this.etat != "pret") return
    const l = ["opus", "mp3", "pcm"]
    this.fmt = l[(l.indexOf(this.fmt) + 1) % l.length]
    this.infoFmt = "Format " + this.fmt
    storage.set({ key: "dictee.fmt", value: this.fmt })
  },
  fin(t) { this.texte = t; this.etat = "pret" },
  histoOuvrir() { if (this.etat == "pret") this.voirHisto = true },
  histoFermer() { this.voirHisto = false }
}
""".replace('__URL__', json.dumps(URL)).replace('__JETON__', json.dumps(JETON))

APP_JS = """export default {
  onCreate() { console.info('dictee onCreate') },
  onDestroy() { console.info('dictee onDestroy') }
}
"""

def bouton(contenu, handler, couleur, h=40, **kw):
    return E('Div', {'click': ev(handler)},
             style=dict(width=PCT(80), height=DP(h), backgroundColor=couleur, borderRadius=DP(h / 2),
                        margin=[DP(4), DP(0), DP(4), DP(0)], alignItems=CENTER, justifyContent=CENTER),
             kids=[E('Text', style=dict(color=0xffffffff, fontSize=DP(18), textAlign=TEXT_CENTER), kids=[contenu])], **kw)

def page():
    principal = E('Div', if_='!this.voirHisto', style=dict(width=PCT(100), alignItems=CENTER), kids=[
        E('Text', style=dict(color=0xffeceff1, fontSize=DP(16), textAlign=TEXT_CENTER, width=PCT(100),
                             margin=[DP(0), DP(0), DP(6), DP(0)]), kids=[T(expr('this.texte'))]),
        E('Div', {'click': ev('this.bouton')}, if_="this.etat == 'pret'",
          style=dict(width=DP(84), height=DP(84), borderRadius=DP(42), backgroundColor=0xffc62828,
                     alignItems=CENTER, justifyContent=CENTER),
          kids=[E('Text', style=dict(color=0xffffffff, fontSize=DP(18), textAlign=TEXT_CENTER), kids=[T('Parler')])]),
        E('Div', {'click': ev('this.bouton')}, elif_="this.etat == 'ecoute'",
          style=dict(width=DP(84), height=DP(84), borderRadius=DP(42), backgroundColor=0xff2e7d32,
                     alignItems=CENTER, justifyContent=CENTER),
          kids=[E('Text', style=dict(color=0xffffffff, fontSize=DP(24), textAlign=TEXT_CENTER),
                  kids=[T(expr('this.reste'))])]),
        E('Div', else_=True,
          style=dict(width=DP(84), height=DP(84), borderRadius=DP(42), backgroundColor=0xff455a64,
                     alignItems=CENTER, justifyContent=CENTER),
          kids=[E('Text', style=dict(color=0xffffffff, fontSize=DP(28), textAlign=TEXT_CENTER), kids=[T('...')])]),
        E('Text', {'click': ev('this.changerFormat')},
          style=dict(color=0xff607d8b, fontSize=DP(12), textAlign=TEXT_CENTER, margin=[DP(6), DP(0), DP(0), DP(0)]),
          kids=[T(expr("this.infoFmt"))]),
        E('Text', {'click': ev('this.histoOuvrir')},
          style=dict(color=0xff90a4ae, fontSize=DP(14), textAlign=TEXT_CENTER, margin=[DP(4), DP(0), DP(0), DP(0)]),
          kids=[T('Historique')]),
    ])
    histo = E('Div', else_=True, style=dict(width=PCT(100), alignItems=CENTER), kids=[
        E('Text', for_=('this.histo', 't'),
          style=dict(color=0xffcfd8dc, fontSize=DP(13), width=PCT(100), margin=[DP(2), DP(0), DP(2), DP(0)]),
          kids=[T(expr('t'))]),
        bouton(T('Retour'), 'this.histoFermer', 0xff37474f, h=32),
    ])
    return Screen(bg=0xff101820, kids=[principal, histo])

def main():
    files = {
        'manifest.json': g.manifest('com.example.dictation', '1.0.0', '/assets/images/icon.png',
                                    {'': 'Dictee', 'zh-CN': 'Dictee'},
                                    [('Opening', '/pages/loading/Opening', 0xc0)], entry='Opening', flags=0x16),
        'app.js': APP_JS.encode(),
        'pages/loading/Opening.js': PAGE_JS.encode(),
        0xf5b65073: compile_page(page(), 'Opening.js'),
        'i18n/default': g.i18n({'app_name': 'Dictee'}),
    }
    from PIL import Image
    im = Image.open(os.path.join(HERE, 'icon_source.png')).convert('RGBA').resize((64, 64))
    q = im.quantize(255, method=Image.Quantize.FASTOCTREE)
    pal = q.getpalette('RGBA')[:255 * 4]
    files['assets/images/icon.png'] = g.pgf_indexed(64, 64, list(q.tobytes()),
                                                     [tuple(pal[i:i + 4]) for i in range(0, len(pal), 4)])
    out = os.path.join(HERE, 'com.example.dictation.pkg')
    open(out, 'wb').write(g.build_pkg(files))
    print('OK', out, '->', URL)

if __name__ == '__main__':
    main()
