"""Example app 'Hermes' (com.example.hermes): talk to your own AI agent from the watch.
The app starts listening as soon as it is shown and sends by itself after ~1 s of silence (tap to send earlier). The relay (dictation-relay/api/hermes.js) transcribes
the audio with Whisper, sends it to Hermes Agent's OpenAI-compatible API server (or any /v1/chat/completions
endpoint) with the last 8 messages. The reply scrolls on screen and is read aloud (relay /api/voix, free Microsoft
Edge neural voice), then the app listens again. 'Voix : oui/non' turns the voice off.
End of speech: the watch's Opus encoder is constant bitrate (40-byte SILK packets), but each packet carries SILK's
VAD flag (top bit of the byte after the TOC); the app reads the growing recording file and watches that flag.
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
import brightness from "@system.brightness"
import request from "@system.request"
const RELAIS = __URL__.replace("/api/transcrire", "/api/hermes")
const JETON = __JETON__
const DUREE_MAX = 30
const VOIX = RELAIS.replace("/api/hermes", "/api/voix")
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
function ecranAllume(oui) {
  try { const r = brightness.setKeepScreenOn(oui); console.info("hermes ecran allume " + oui + " -> " + r) }
  catch (e) { console.info("hermes ecran erreur " + e) }
}
// Lecteur audio cree une seule fois pour toute l'appli (comme les applis d'origine) : s'il appartenait a la page,
// un evenement du lecteur arrivant apres la fermeture de la page plantait la montre.
let LECTEUR = null, PAGE = null
function lecteur() {
  if (!LECTEUR) {
    LECTEUR = media.createAudioPlayer()
    LECTEUR.onended = () => { console.info("hermes voix fin"); if (PAGE) PAGE.finVoix(true) }
    LECTEUR.onerror = () => { console.info("hermes voix erreur"); if (PAGE) { PAGE.indic = "voix indisponible"; PAGE.finVoix(false) } }
  }
  return LECTEUR
}
function vib() { try { vibrator.vibrate({ mode: "short" }) } catch (e) {} }
// L'encodeur Opus (SILK) de la montre est a debit constant (paquets de 40 octets), mais chaque paquet porte le
// drapeau VAD de SILK : bit de poids fort du 1er octet apres l'octet TOC (1 = voix detectee, 0 = silence).
const FIN_SILENCE = 40           // 40 paquets de 20 ms sans voix = 0,8 s de silence apres avoir parle -> envoi
const ATTENTE_MAX = 8            // secondes sans parole -> on arrete d'ecouter
export default {
  data: { etat: "pret", statut: "Touche pour parler", texte: "", indic: "", voix: true, libVoix: "Voix : oui" },
  rec: null, lecteur: null, uri: "", minuteur: null, sonde: null, debut: 0, histo: [], visible: false,
  vad: null, file: [], collecte: [],
  onInit() {
    try { this.rec = media.createAudioRecord() } catch (e) { this.statut = "Micro indisponible" }
    ecranAllume(true)
    PAGE = this
    try { this.lecteur = lecteur() } catch (e) { this.lecteur = null }
    storage.get({ key: "hermes.histo", success: (v) => { try { this.histo = JSON.parse(v) || [] } catch (e) {} } })
    storage.get({ key: "hermes.voix", success: (v) => { if (v === "non") { this.voix = false; this.libVoix = "Voix : non" } } })
  },
  onShow() {                       // appli ouverte -> on ecoute directement
    this.visible = true
    ecranAllume(true)
    if (this.etat == "pret") setTimeout(() => { if (this.visible && this.etat == "pret") this.demarrer() }, 300)
  },
  onHide() {                       // ecran eteint ou appli quittee -> on jette l'enregistrement, on coupe la voix
    this.visible = false
    ecranAllume(false)
    this.couperVoix()
    if (this.etat == "ecoute") this.annuler("Touche pour parler")
  },
  onDestroy() { PAGE = null; ecranAllume(false); this.couperVoix(); if (this.etat == "ecoute") this.annuler("") },
  toucher() {
    if (this.etat == "ecoute") this.arreter()
    else if (this.etat == "parle") { this.couperVoix(); this.demarrer() }
    else if (this.etat == "pret" || this.etat == "reponse") this.demarrer()
  },
  basculerVoix() {
    this.voix = !this.voix
    this.libVoix = this.voix ? "Voix : oui" : "Voix : non"
    storage.set({ key: "hermes.voix", value: this.voix ? "oui" : "non" })
    if (!this.voix) this.couperVoix()
  },
  nouveau() {
    this.couperVoix()
    this.histo = []; storage.set({ key: "hermes.histo", value: "[]" })
    if (this.etat == "ecoute") this.annuler("")
    this.etat = "pret"; this.statut = "Nouvelle conversation"; this.texte = ""; this.indic = ""
  },
  demarrer(simple) {
    if (!this.rec) return
    this.uri = "internal://tmp/hermes_" + Date.now() + ".opus"
    this.collecte = []
    const that = this
    const opts = { sample: 16000, channel: 1, uri: this.uri,
      success: () => {
        vib()
        that.etat = "ecoute"; that.debut = Date.now(); that.statut = "REC  je t'ecoute..."; that.indic = ""
        that.vad = { pos: 0, reste: [], parole: 0, silence: 0, octets: 0, ok: true, tailles: [],
                     a: { n: 0, octets: 0, reste: [], parole: 0, silence: 0, ok: true } }
        that.minuteur = setInterval(() => {
          const s = Math.floor((Date.now() - that.debut) / 1000)
          const v = that.vad
          const p = Math.max(v.parole, v.a.parole), si = Math.max(v.silence, v.a.silence)
          that.statut = "REC " + (DUREE_MAX - s) + "s " + (p >= 8 ? (si > 10 ? "silence" : "voix") : "...") +
            " " + Math.round(v.octets / 100) / 10 + "K" + (v.ok ? "" : "!")
          if (s >= DUREE_MAX) that.arreter()
          else if (p < 8 && s >= ATTENTE_MAX) that.annuler("Je n'ai rien entendu. Touche pour parler")
        }, 500)
        that.sonde = setInterval(() => { that.ecouterFichier() }, 300)
      },
      fail: () => { that.statut = "Erreur micro" },
      complete: () => {} }
    this.rec.start(opts)
  },
  // Donnees livrees pendant l'enregistrement (evenement onavailable) : meme analyse que le fichier
  recu(d) {
    const v = this.vad
    if (!v || this.etat != "ecoute") return
    let u = null
    try { u = enOctets(d && (d.data || d.buffer || d.value || d)) } catch (e) { return }
    if (!u || !u.length) return
    this.collecte.push(u)
    const a = v.a
    a.n++; a.octets += u.length
    if (a.ok) this.analyser(a, u)
    this.verifierFin()
  },
  analyser(v, u) {
    const b = v.reste.concat(Array.from(u)); let o = 0
    while (o + 8 <= b.length) {
      const n = (b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]
      if (n <= 0 || n > 1275) { v.ok = false; break }
      if (o + 8 + n > b.length) break
      const voix = n > 1 && (b[o + 9] & 0x80)
      if (voix) { v.parole++; v.silence = 0 } else v.silence++
      if (v.tailles && v.tailles.length < 50) v.tailles.push(voix ? 1 : 0)
      o += 8 + n
    }
    v.reste = b.slice(o)
  },
  verifierFin() {
    const v = this.vad
    if (!v || this.etat != "ecoute") return
    const fin = (x) => x.parole >= 8 && x.silence >= FIN_SILENCE
    if ((v.ok && fin(v)) || fin(v.a)) this.arreter()
  },
  // Detection de fin de parole : on relit le fichier en cours d'ecriture et on regarde la taille des paquets Opus
  async ecouterFichier() {
    const v = this.vad
    if (!v || !v.ok || v.occupe || this.etat != "ecoute") return
    v.occupe = true
    try {
      const u = enOctets(await file.read({ uri: this.uri, position: v.pos, length: 4096 }))
      if (u.length) {
        v.pos += u.length; v.octets += u.length; this.analyser(v, u)
        console.info("hermes vad lu " + u.length + " total " + v.octets + " parole " + v.parole + " silence " + v.silence + " ok " + v.ok + " vad " + v.tailles.join(""))
        v.tailles = []
        this.verifierFin()
      }
    } catch (e) {}
    v.occupe = false
  },
  stopper() {
    if (this.minuteur) { clearInterval(this.minuteur); this.minuteur = null }
    if (this.sonde) { clearInterval(this.sonde); this.sonde = null }
    try { this.rec.stop() } catch (e) {}
  },
  annuler(msg) {
    this.stopper()
    try { file.remove({ uri: this.uri }) } catch (e) {}
    this.etat = "pret"; this.statut = msg; this.indic = ""
  },
  arreter() {
    this.stopper(); vib()
    if (Date.now() - this.debut < 1000) { this.annuler("Touche pour parler"); return }
    this.etat = "envoi"; this.statut = "Hermes reflechit..."; this.indic = ""
    setTimeout(() => this.envoyer(), 900)
  },
  async envoyer() {
    try {
      if (!(await network.getType()).online) { this.montrer("Pas de reseau (Wear Pro ouvert ?)", false); return }
      let octets = await lireTout(this.uri)
      if (octets.length < 2000 && this.collecte.length) {
        let n = 0; for (const c of this.collecte) n += c.length
        const t = new Uint8Array(n); let o = 0
        for (const c of this.collecte) { t.set(c, o); o += c.length }
        if (n > octets.length) octets = t
      }
      if (octets.length < 2000) { this.montrer("Enregistrement vide", false); return }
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
        vib(); this.montrer(res.reponse || "(pas de reponse)", !!res.question)
      } else {
        this.montrer("Erreur " + r.code + (res && res.erreur ? " : " + res.erreur : ""), false)
      }
    } catch (e) {
      console.error("hermes " + e)
      const code = e && (e.code || e.status)
      this.montrer(code ? "Erreur relais " + code : "Relais injoignable", false)
    }
    try { file.remove({ uri: this.uri }) } catch (e) {}
  },
  montrer(t, parler) {
    this.texte = t
    this.etat = "reponse"; this.statut = "Touche pour repondre"; this.indic = ""
    setTimeout(() => { try { const z = this.$element("zone"); z && z.scrollTo({ top: 0 }) } catch (e) {} }, 1)
    if (parler && this.voix && this.lecteur && this.visible) {
      try {
        this.coupe = false
        this.parler(VOIX + "?k=" + encodeURIComponent(JETON) + "&t=" + encodeURIComponent(t.slice(0, 600)) + "&f=voix.mp3")
        this.etat = "parle"; this.statut = "Hermes parle... touche pour couper"
      } catch (e) { this.indic = "voix indisponible" }
    }
  },
  // On telecharge d'abord le MP3 en une seule requete : en lecture directe depuis l'URL, le lecteur fait 5 requetes
  // (fin du fichier, debut, ...) qui passent chacune par le telephone en Bluetooth (~6 s au total).
  async parler(url) {
    const local = "internal://tmp/hermes_voix_" + Date.now() + ".mp3"
    const t0 = Date.now()
    let ok = false
    try {
      ok = await request.download({ url: url, filename: local }).complete.then(() => true, (e) => { console.info("hermes voix dl erreur " + JSON.stringify(e)); return false })
    } catch (e) { console.info("hermes voix dl exception " + e) }
    console.info("hermes voix telechargee " + ok + " en " + (Date.now() - t0) + " ms")
    if (this.coupe || this.etat != "parle" || PAGE !== this) { try { file.remove({ uri: local }) } catch (e) {} return }
    try {
      if (this.voixLocale) { const ancien = this.voixLocale; setTimeout(() => { try { file.remove({ uri: ancien }) } catch (e) {} }, 1000) }
      this.voixLocale = ok ? local : ""
      this.lecteur.src = ok ? local : url
      this.lecteur.play()
    } catch (e) { this.indic = "voix indisponible"; this.finVoix(false) }
  },
  suiteVoix() {
    if (this.coupe || !this.file.length || !this.lecteur) return false
    const morceau = this.file.shift()
    try {
      this.lecteur.src = VOIX + "?k=" + encodeURIComponent(JETON) + "&t=" + encodeURIComponent(morceau)
      this.lecteur.play()
      return true
    } catch (e) { this.file = []; return false }
  },
  finVoix(relancer) {
    if (this.etat != "parle") return
    this.etat = "reponse"; this.statut = "Touche pour repondre"
    if (relancer && !this.coupe && this.visible) setTimeout(() => { if (this.visible && this.etat == "reponse") this.demarrer() }, 400)
  },
  couperVoix() {
    this.coupe = true
    this.file = []
    if (this.lecteur) { try { this.lecteur.stop() } catch (e) {} }
    if (this.etat == "parle") { this.etat = "reponse"; this.statut = "Touche pour repondre" }
  }
}
""".replace('__URL__', json.dumps(URL)).replace('__JETON__', json.dumps(JETON))

APP_JS = """export default {
  onCreate() { console.info('hermes onCreate') },
  onDestroy() { console.info('hermes onDestroy') }
}
"""



def page():
    lien = lambda txt, fn: E('Text', {'click': ev(fn)}, style=dict(color=0xff78909c, fontSize=DP(13), textAlign=TEXT_CENTER,
                                                                  margin=[DP(0), DP(10), DP(0), DP(10)]), kids=[T(txt)])
    return Screen(bg=0xff0b1020, kids=[
        E('Text', {'click': ev('this.toucher')}, style=dict(color=0xff4fc3f7, fontSize=DP(15), textAlign=TEXT_CENTER, width=PCT(100)),
          kids=[T(expr('this.statut'))]),
        E('Scroll', {'id': 'zone'}, style=dict(width=PCT(100), height=PCT(62), margin=[DP(4), DP(0), DP(4), DP(0)]), kids=[
            E('Div', {'click': ev('this.toucher')}, style=dict(width=PCT(100)), kids=[
                E('P', style=dict(color=0xffeceff1, fontSize=DP(17), width=PCT(100)), kids=[T(expr('this.texte'))]),
            ]),
        ]),
        E('Text', style=dict(color=0xff78909c, fontSize=DP(12), textAlign=TEXT_CENTER), kids=[T(expr('this.indic'))]),
        E('Div', style=dict(flexDirection=33, justifyContent=CENTER, width=PCT(100), margin=[DP(4), DP(0), DP(0), DP(0)]), kids=[
            lien(expr('this.libVoix'), 'this.basculerVoix'),
            lien('Nouveau', 'this.nouveau'),
        ]),
    ])

def main():
    files = {
        'manifest.json': g.manifest('com.example.hermes', '1.5.0', '/assets/images/icon.png',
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
