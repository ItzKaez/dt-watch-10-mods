// Relais de dictee pour la montre : recoit {audio: base64, format, langue}, transcrit avec Whisper (Groq), renvoie {ok, texte}.
// Variables d'environnement (a definir dans Vercel, jamais dans le code) :
//   GROQ_API_KEY  (obligatoire)   DICTEE_TOKEN (optionnel : la montre doit envoyer l'en-tete X-Dictee-Token)
const { paquetsBruts, enOgg } = require("../lib/opus.js");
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

module.exports = async (req, res) => {
  if (req.method === "GET") return res.status(200).json({ ok: true, service: "relais dictee", modele: MODELE });
  if (req.method !== "POST") return res.status(405).json({ ok: false, erreur: "methode" });
  const jeton = process.env.DICTEE_TOKEN || "";
  if (jeton && req.headers["x-dictee-token"] !== jeton) return res.status(403).json({ ok: false, erreur: "jeton invalide" });
  if (!process.env.GROQ_API_KEY) return res.status(500).json({ ok: false, erreur: "cle Groq absente" });
  try {
    const corps = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    let audio = Buffer.from(corps.audio || "", "base64");
    if (!audio.length) return res.status(400).json({ ok: false, erreur: "audio vide" });
    let fmt = FORMATS.includes(corps.format) || corps.format === "pcm" ? corps.format : "mp3";
    console.log("recu", audio.length, "octets", fmt, "debut", audio.subarray(0, 16).toString("hex"));
    if (fmt === "pcm") { audio = enWav(audio, 16000, 1); fmt = "wav"; }      // PCM brut 16 bits -> WAV
    else if (fmt === "opus") {
      if (audio.subarray(0, 4).toString() === "OggS") fmt = "ogg";
      else {                                   // Opus brut de la montre -> conteneur Ogg
        const p = paquetsBruts(audio);
        if (!p) return res.status(400).json({ ok: false, erreur: "opus illisible" });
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
      return res.status(502).json({ ok: false, erreur: "Groq " + r.status });
    }
    const j = await r.json();
    console.log("audio", audio.length, "octets,", fmt, "->", (j.text || "").length, "caracteres");
    return res.status(200).json({ ok: true, texte: (j.text || "").trim() });
  } catch (e) {
    console.error(e);
    return res.status(500).json({ ok: false, erreur: String(e.message || e).slice(0, 200) });
  }
};
