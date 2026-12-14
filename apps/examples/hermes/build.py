"""Example app 'Hermes' (com.example.hermes): talk to your own AI agent from the watch.
The app starts listening as soon as it is shown; tap to send. The relay (dictation-relay/api/hermes.js) transcribes
the audio with Whisper, sends it to Hermes Agent's OpenAI-compatible API server (or any /v1/chat/completions
endpoint) with the last 8 messages, and the reply is shown in pages (tap = next page, then tap = speak again).
If the screen turns off while listening, the recording is discarded. 'Nouvelle conversation' clears the context.
    python build.py https://<your-relay>.vercel.app/api/hermes <DICTEE_TOKEN>  ->  com.example.hermes.pkg
    python ../../installer.py com.example.hermes.pkg icon_source.png
Never publish a .pkg built with your token. UI strings are in French; edit PAGE_JS/page() to translate.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import glyphix_pkg as g
from ui import E, T, expr, ev, compile_page, Screen, DP, PCT, CENTER, TEXT_CENTER

URL = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('HERMES_RELAY_URL', '')
if not URL:
    sys.exit('usage: python build.py <relay URL> [token]')
JETON = sys.argv[2] if len(sys.argv) > 2 else os.environ.get('DICTEE_TOKEN', '')

PAGE_JS = r"""import media from "@system.media"
import file from "@system.file"
import fetch from "@system.fetch"
import network from "@system.network"
import storage from "@system.storage"
import vibrator from "@system.vibrate"
const RELAIS = __URL__.replace("/api/transcrire", "/api/hermes")
const JETON = __JETON__
const DUREE_MAX = 30
const PAGE = 110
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
  data: { etat: "pret", texte: "Touche pour parler a Hermes", page: 0, nbPages: 1, indic: "" },
  rec: null, uri: "", minuteur: null, debut: 0, reponse: "", histo: [], visible: false,
  onInit() {
    try { this.rec = media.createAudioRecord() } catch (e) { this.texte = "Micro indisponible" }
    storage.get({ key: "hermes.histo", success: (v) => { try { this.histo = JSON.parse(v) || [] } catch (e) {} } })
  },
  onShow() {                       // ecran rallume sur l'appli -> on ecoute directement
    console.info("hermes onShow")
    this.visible = true
    if (this.etat == "pret") setTimeout(() => { if (this.visible && this.etat == "pret") this.demarrer() }, 300)
  },
  onHide() {                       // ecran eteint ou appli quittee avant l'envoi -> on jette l'enregistrement
    console.info("hermes onHide")
    this.visible = false
    if (this.etat == "ecoute") this.annuler()
  },
  onDestroy() { if (this.etat == "ecoute") this.annuler() },
  toucher() {
    if (this.etat == "ecoute") this.arreter()
    else if (this.etat == "reponse" && this.page + 1 < this.nbPages) this.afficherPage(this.page + 1)
    else if (this.etat == "pret" || this.etat == "reponse") this.demarrer()
  },
  nouveau() { this.histo = []; storage.set({ key: "hermes.histo", value: "[]" }); this.etat = "pret"; this.texte = "Nouvelle conversation"; this.indic = "" },
  demarrer() {
    if (!this.rec) return
    this.uri = "internal://tmp/hermes_" + Date.now() + ".opus"
    const that = this
    this.rec.start({ sample: 16000, channel: 1, uri: this.uri,
      success: () => {
        vib()
        that.etat = "ecoute"; that.debut = Date.now(); that.texte = "Je t'ecoute... touche pour envoyer"; that.indic = ""
        that.minuteur = setInterval(() => {
          const s = Math.floor((Date.now() - that.debut) / 1000)
          that.indic = (DUREE_MAX - s) + " s"
          if (s >= DUREE_MAX) that.annuler()
        }, 500)
      },
      fail: () => { that.texte = "Erreur micro" },
      complete: () => {} })
  },
  stopper() {
    if (this.minuteur) { clearInterval(this.minuteur); this.minuteur = null }
    try { this.rec.stop() } catch (e) {}
  },
  annuler() {
    this.stopper()
    try { file.remove({ uri: this.uri }) } catch (e) {}
    this.etat = "pret"; this.texte = "Touche pour parler a Hermes"; this.indic = ""
  },
  arreter() {
    this.stopper(); vib()
    if (Date.now() - this.debut < 1000) { this.annuler(); return }
    this.etat = "envoi"; this.texte = "Hermes reflechit..."; this.indic = ""
    setTimeout(() => this.envoyer(), 900)
  },
  async envoyer() {
    try {
      if (!(await network.getType()).online) { this.montrer("Pas de reseau (Wear Pro ouvert ?)"); return }
      const octets = await lireTout(this.uri)
      if (octets.length < 2000) { this.montrer("Enregistrement vide"); return }
      const entetes = { "Content-Type": "application/json" }
      if (JETON) entetes["X-Dictee-Token"] = JETON
      const r = await fetch.fetch({ url: RELAIS, method: "POST", header: entetes,
        data: JSON.stringify({ audio: enBase64(octets), format: "opus", langue: "fr", historique: this.histo }) })
      let res = null
      try { res = JSON.parse(r.data) } catch (e) {}
      if (r.code == 200 && res && res.ok) {
        if (res.question) {
          const h = this.histo.concat([{ role: "user", content: res.question }, { role: "assistant", content: res.reponse }])
          this.histo = h.slice(-8)
          storage.set({ key: "hermes.histo", value: JSON.stringify(this.histo) })
        }
        vib(); this.montrer(res.reponse || "(pas de reponse)")
      } else {
        this.montrer("Erreur " + r.code + (res && res.erreur ? " : " + res.erreur : ""))
      }
    } catch (e) {
      console.error("hermes " + e)
      const code = e && (e.code || e.status)
      this.montrer(code ? "Erreur relais " + code : "Relais injoignable")
    }
    try { file.remove({ uri: this.uri }) } catch (e) {}
  },
  montrer(t) {
    this.reponse = t
    this.nbPages = Math.max(1, Math.ceil(t.length / PAGE))
    this.etat = "reponse"
    this.afficherPage(0)
  },
  afficherPage(n) {
    // coupe aux espaces pour ne pas casser les mots
    let debut = 0
    for (let i = 0; i < n; i++) { let f = Math.min(this.reponse.length, debut + PAGE); const sp = this.reponse.lastIndexOf(" ", f); if (f < this.reponse.length && sp > debut + 40) f = sp; debut = f + 1 }
    let fin = Math.min(this.reponse.length, debut + PAGE); const sp = this.reponse.lastIndexOf(" ", fin)
    if (fin < this.reponse.length && sp > debut + 40) fin = sp
    this.page = n
    this.texte = this.reponse.slice(debut, fin)
    this.indic = this.nbPages > 1 ? (n + 1) + "/" + this.nbPages + (n + 1 < this.nbPages ? "  touche = suite" : "  touche = parler") : "touche = parler"
  }
}
""".replace('__URL__', json.dumps(URL)).replace('__JETON__', json.dumps(JETON))

APP_JS = """export default {
  onCreate() { console.info('hermes onCreate') },
  onDestroy() { console.info('hermes onDestroy') }
}
"""

def page():
    return Screen(bg=0xff0b1020, kids=[
        E('Div', {'click': ev('this.toucher')}, style=dict(width=PCT(100), alignItems=CENTER), kids=[
            E('Text', if_="this.etat == 'ecoute'", style=dict(color=0xffef5350, fontSize=DP(14), textAlign=TEXT_CENTER),
              kids=[T('REC')]),
            E('Text', style=dict(color=0xffeceff1, fontSize=DP(17), textAlign=TEXT_CENTER, width=PCT(100),
                                 margin=[DP(4), DP(0), DP(4), DP(0)]), kids=[T(expr('this.texte'))]),
            E('Text', style=dict(color=0xff78909c, fontSize=DP(12), textAlign=TEXT_CENTER), kids=[T(expr('this.indic'))]),
        ]),
        E('Text', {'click': ev('this.nouveau')}, if_="this.etat == 'reponse' || this.etat == 'pret'",
          style=dict(color=0xff546e7a, fontSize=DP(12), textAlign=TEXT_CENTER, margin=[DP(10), DP(0), DP(0), DP(0)]),
          kids=[T('Nouvelle conversation')]),
    ])

def main():
    files = {
        'manifest.json': g.manifest('com.example.hermes', '1.0.0', '/assets/images/icon.png',
                                    {'': 'Hermes', 'zh-CN': 'Hermes'},
                                    [('Opening', '/pages/loading/Opening', 0xc0)], entry='Opening', flags=0x16),
        'app.js': APP_JS.encode(),
        'pages/loading/Opening.js': PAGE_JS.encode(),
        0xf5b65073: compile_page(page(), 'Opening.js'),
        'i18n/default': g.i18n({'app_name': 'Hermes'}),
    }
    from PIL import Image
    im = Image.open(os.path.join(HERE, 'icon_source.png')).convert('RGBA').resize((64, 64))
    q = im.quantize(255, method=Image.Quantize.FASTOCTREE)
    pal = q.getpalette('RGBA')[:255 * 4]
    files['assets/images/icon.png'] = g.pgf_indexed(64, 64, list(q.tobytes()),
                                                     [tuple(pal[i:i + 4]) for i in range(0, len(pal), 4)])
    out = os.path.join(HERE, 'com.example.hermes.pkg')
    open(out, 'wb').write(g.build_pkg(files))
    print('OK', out, '->', URL)

if __name__ == '__main__':
    main()
