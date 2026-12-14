// Relais de dictee pour la montre : recoit {audio: base64, format, langue}, transcrit avec Whisper (Groq), renvoie {ok, texte}.
// Variables d'environnement (a definir dans Vercel, jamais dans le code) :
//   GROQ_API_KEY  (obligatoire)   DICTEE_TOKEN (optionnel : la montre doit envoyer l'en-tete X-Dictee-Token)
const { transcrire, jetonOk, corpsJson, MODELE } = require("../lib/whisper.js");

module.exports = async (req, res) => {
  if (req.method === "GET") return res.status(200).json({ ok: true, service: "relais dictee", modele: MODELE });
  if (req.method !== "POST") return res.status(405).json({ ok: false, erreur: "methode" });
  if (!jetonOk(req, res)) return;
  try {
    const texte = await transcrire(corpsJson(req));
    return res.status(200).json({ ok: true, texte });
  } catch (e) {
    console.error(e);
    return res.status(e.code || 500).json({ ok: false, erreur: String(e.message || e).slice(0, 200) });
  }
};
