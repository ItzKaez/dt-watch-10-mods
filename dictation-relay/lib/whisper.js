// Prepare l'audio de la montre et le transcrit avec Whisper (Groq). Partage par /api/transcrire et /api/hermes.
const { paquetsBruts, enOgg } = require("./opus.js");
const FORMATS = ["mp3", "wav", "opus", "ogg", "m4a", "webm", "flac"];
const MODELE = process.env.WHISPER_MODEL || "whisper-large-v3";

function enWav(pcm, taux, canaux) {
  const h = Buffer.alloc(44);
  h.write("RIFF", 0); h.writeUInt32LE(36 + pcm.length, 4); h.write("WAVEfmt ", 8);
  h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(canaux, 22); h.writeUInt32LE(taux, 24);
  h.writeUInt32LE(taux * canaux * 2, 28); h.writeUInt16LE(canaux * 2, 32); h.writeUInt16LE(16, 34);
  h.write("data", 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}

class ErreurRelais extends Error { constructor(code, msg) { super(msg); this.code = code; } }

// corps = {audio: base64, format, langue} -> texte
async function transcrire(corps) {
  if (!process.env.GROQ_API_KEY) throw new ErreurRelais(500, "cle Groq absente");
  let audio = Buffer.from(corps.audio || "", "base64");
  if (!audio.length) throw new ErreurRelais(400, "audio vide");
  let fmt = FORMATS.includes(corps.format) || corps.format === "pcm" ? corps.format : "mp3";
  console.log("recu", audio.length, "octets", fmt, "debut", audio.subarray(0, 16).toString("hex"));
  if (fmt === "pcm") { audio = enWav(audio, 16000, 1); fmt = "wav"; }      // PCM brut 16 bits -> WAV
  else if (fmt === "opus") {
    if (audio.subarray(0, 4).toString() === "OggS") fmt = "ogg";
    else {                                   // Opus brut de la montre -> conteneur Ogg
      const p = paquetsBruts(audio);
      if (!p) throw new ErreurRelais(400, "opus illisible");
      audio = enOgg(p, 16000); fmt = "ogg";
    }
  }
  const fd = new FormData();
  fd.append("model", MODELE);
  fd.append("response_format", "json");
  fd.append("temperature", "0");
  // Contexte : aide Whisper a mettre la ponctuation et les accents (surcharge possible via WHISPER_PROMPT)
  fd.append("prompt", process.env.WHISPER_PROMPT ||
    "Dictée en français, avec une ponctuation correcte : points, virgules, majuscules et accents.");
  if (corps.langue !== "") fd.append("language", corps.langue || "fr");
  fd.append("file", new Blob([audio], { type: fmt === "mp3" ? "audio/mpeg" : "audio/" + fmt }), "dictee." + fmt);
  const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
    method: "POST", headers: { Authorization: "Bearer " + process.env.GROQ_API_KEY }, body: fd,
  });
  if (!r.ok) {
    console.error("Groq", r.status, (await r.text()).slice(0, 300));
    throw new ErreurRelais(502, "Groq " + r.status);
  }
  const texte = ((await r.json()).text || "").trim();
  console.log("audio", audio.length, "octets,", fmt, "->", texte.length, "caracteres");
  return texte;
}

// Verifie le jeton partage ; renvoie false (et repond 403) s'il est faux
function jetonOk(req, res) {
  const jeton = process.env.DICTEE_TOKEN || "";
  if (jeton && req.headers["x-dictee-token"] !== jeton) { res.status(403).json({ ok: false, erreur: "jeton invalide" }); return false; }
  return true;
}

function corpsJson(req) { return typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {}); }

module.exports = { transcrire, jetonOk, corpsJson, ErreurRelais, MODELE };
