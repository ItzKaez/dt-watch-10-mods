// Parler a son agent Hermes depuis la montre : audio -> Whisper -> Hermes (API server compatible OpenAI) -> reponse.
// POST /api/hermes  {audio, format, langue, historique: [{role, content}, ...]}  ->  {ok, question, reponse}
// Variables d'environnement : GROQ_API_KEY, DICTEE_TOKEN, HERMES_URL (ex. https://mon-serveur/v1), HERMES_API_KEY,
// HERMES_MODEL (optionnel), HERMES_SYSTEM (optionnel, consigne ajoutee : reponses courtes pour un petit ecran).
const { transcrire, jetonOk, corpsJson, ErreurRelais } = require("../lib/whisper.js");

const CONSIGNE = "Tu reponds sur l'ecran d'une montre connectee : reponse courte (2 a 4 phrases maximum), en francais, " +
  "sans markdown, sans listes ni emojis.";

module.exports = async (req, res) => {
  if (req.method === "GET") return res.status(200).json({ ok: true, service: "relais hermes", configure: !!process.env.HERMES_URL });
  if (req.method !== "POST") return res.status(405).json({ ok: false, erreur: "methode" });
  if (!jetonOk(req, res)) return;
  try {
    if (!process.env.HERMES_URL) throw new ErreurRelais(500, "HERMES_URL absente");
    const corps = corpsJson(req);
    const question = corps.texte ? String(corps.texte) : await transcrire(corps);
    if (!question) return res.status(200).json({ ok: true, question: "", reponse: "(rien entendu)" });
    const historique = Array.isArray(corps.historique) ? corps.historique.slice(-8)
      .filter(m => m && (m.role === "user" || m.role === "assistant") && typeof m.content === "string")
      .map(m => ({ role: m.role, content: m.content.slice(0, 2000) })) : [];
    const messages = [{ role: "system", content: process.env.HERMES_SYSTEM || CONSIGNE }, ...historique,
      { role: "user", content: question }];
    const base = process.env.HERMES_URL.replace(/\/+$/, "");
    const entetes = { "Content-Type": "application/json" };
    if (process.env.HERMES_API_KEY) entetes.Authorization = "Bearer " + process.env.HERMES_API_KEY;
    const r = await fetch(base + "/chat/completions", {
      method: "POST", headers: entetes, signal: AbortSignal.timeout(55000),
      body: JSON.stringify({ model: process.env.HERMES_MODEL || "hermes-agent", messages, stream: false }),
    });
    if (!r.ok) {
      console.error("Hermes", r.status, (await r.text()).slice(0, 300));
      throw new ErreurRelais(502, "Hermes " + r.status);
    }
    const j = await r.json();
    const reponse = ((j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || "").trim();
    console.log("hermes", question.length, "->", reponse.length, "caracteres");
    return res.status(200).json({ ok: true, question, reponse: reponse || "(pas de reponse)" });
  } catch (e) {
    console.error(e);
    const code = e.name === "TimeoutError" ? 504 : (e.code || 500);
    return res.status(code).json({ ok: false, erreur: e.name === "TimeoutError" ? "Hermes trop lent" : String(e.message || e).slice(0, 200) });
  }
};
