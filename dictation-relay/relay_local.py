"""Relais de dictee : la montre envoie l'audio, le relais le transcrit avec Whisper (Groq) et renvoie le texte.

    python relais.py [port]          (defaut 8787)

Requete (depuis la montre, via fetch) :
    POST /transcrire   {"audio": "<mp3 en base64>", "format": "mp3", "langue": "fr"}
Reponse :
    {"ok": true, "texte": "..."}   ou   {"ok": false, "erreur": "..."}

Jeton optionnel : si DICTEE_TOKEN est defini (env ou .env), la montre doit envoyer l'en-tete X-Dictee-Token.
La cle API est lue dans la variable d'environnement GROQ_API_KEY ou dans le fichier .env
a cote de ce script (ignore par git). Elle n'est jamais envoyee a la montre ni ecrite dans les logs.
Uniquement la bibliotheque standard de Python.
"""
import base64, json, os, sys, time, uuid, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODELE = os.environ.get("WHISPER_MODEL", "whisper-large-v3-turbo")
MAX_AUDIO = 5 * 1024 * 1024


def charger_cle():
    cle = os.environ.get("GROQ_API_KEY")
    env = os.path.join(HERE, ".env")
    if not cle and os.path.exists(env):
        for ligne in open(env, encoding="utf-8"):
            if ligne.strip().startswith("GROQ_API_KEY="):
                cle = ligne.split("=", 1)[1].strip()
    if not cle:
        sys.exit("GROQ_API_KEY manquante (variable d'environnement ou fichier .env)")
    return cle


CLE = charger_cle()
JETON = os.environ.get("DICTEE_TOKEN", "")
if not JETON and os.path.exists(os.path.join(HERE, ".env")):
    for _l in open(os.path.join(HERE, ".env"), encoding="utf-8"):
        if _l.strip().startswith("DICTEE_TOKEN="):
            JETON = _l.split("=", 1)[1].strip()


def transcrire(audio: bytes, fmt: str, langue: str) -> str:
    limite = "----dictee" + uuid.uuid4().hex
    champs = [("model", MODELE), ("response_format", "json"), ("temperature", "0")]
    if langue:
        champs.append(("language", langue))
    corps = b""
    for nom, val in champs:
        corps += (f"--{limite}\r\nContent-Disposition: form-data; name=\"{nom}\"\r\n\r\n{val}\r\n").encode()
    corps += (f"--{limite}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"dictee.{fmt}\"\r\n"
              f"Content-Type: audio/{'mpeg' if fmt == 'mp3' else fmt}\r\n\r\n").encode() + audio + b"\r\n"
    corps += f"--{limite}--\r\n".encode()
    req = urllib.request.Request(GROQ_URL, data=corps, method="POST", headers={
        "Authorization": "Bearer " + CLE,
        "Content-Type": "multipart/form-data; boundary=" + limite,
        "User-Agent": "dictee-relais/1.0",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8")).get("text", "").strip()


class Relais(BaseHTTPRequestHandler):
    def _repondre(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._repondre(200, {"ok": True, "service": "relais dictee", "modele": MODELE})

    def do_POST(self):
        if self.path.rstrip("/") != "/transcrire":
            return self._repondre(404, {"ok": False, "erreur": "chemin inconnu"})
        if JETON and self.headers.get("X-Dictee-Token", "") != JETON:
            return self._repondre(403, {"ok": False, "erreur": "jeton invalide"})
        t0 = time.time()
        try:
            n = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            audio = base64.b64decode(req.get("audio", ""))
            if not audio:
                return self._repondre(400, {"ok": False, "erreur": "audio vide"})
            if len(audio) > MAX_AUDIO:
                return self._repondre(413, {"ok": False, "erreur": "audio trop long"})
            fmt = req.get("format", "mp3")
            if fmt not in ("mp3", "wav", "opus", "ogg", "m4a", "webm", "flac"):
                fmt = "mp3"
            texte = transcrire(audio, fmt, req.get("langue", "fr"))
            print(f"[{time.strftime('%H:%M:%S')}] {len(audio)} o audio -> {len(texte)} caracteres en {time.time() - t0:.1f} s")
            self._repondre(200, {"ok": True, "texte": texte})
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            print(f"[{time.strftime('%H:%M:%S')}] erreur Groq {e.code}: {msg}")
            self._repondre(502, {"ok": False, "erreur": f"Groq {e.code}"})
        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] erreur: {e!r}")
            self._repondre(500, {"ok": False, "erreur": str(e)[:200]})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    print(f"Relais dictee sur le port {port} (modele {MODELE})")
    ThreadingHTTPServer(("0.0.0.0", port), Relais).serve_forever()
