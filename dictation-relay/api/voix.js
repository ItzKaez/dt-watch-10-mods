// Synthese vocale pour la montre : GET /api/voix?t=<texte>&k=<jeton>  ->  audio/mpeg (voix neuronale Microsoft Edge, gratuite).
// Le lecteur audio de la montre lit directement une URL : pas besoin de passer l'audio par le JS de l'appli.
// Variables : DICTEE_TOKEN (le jeton passe en parametre k, car le lecteur ne peut pas envoyer d'en-tete),
// TTS_VOIX (optionnel, defaut fr-FR-HenriNeural ; ex. fr-FR-DeniseNeural), TTS_VITESSE (optionnel, ex. +10%).
const { MsEdgeTTS, OUTPUT_FORMAT } = require("msedge-tts");

module.exports = async (req, res) => {
  const jeton = process.env.DICTEE_TOKEN || "";
  const q = req.query || {};
  if (jeton && q.k !== jeton) return res.status(403).json({ ok: false, erreur: "jeton invalide" });
  const texte = String(q.t || "").replace(/[*_#`>]/g, " ").trim().slice(0, 1500)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");   // le texte part dans du SSML (XML)
  if (!texte) return res.status(400).json({ ok: false, erreur: "texte vide" });
  const tts = new MsEdgeTTS();
  try {
    await tts.setMetadata(process.env.TTS_VOIX || "fr-FR-HenriNeural", OUTPUT_FORMAT.AUDIO_24KHZ_48KBITRATE_MONO_MP3);
    const { audioStream } = tts.toStream(texte, { rate: process.env.TTS_VITESSE || "+10%" });
    const morceaux = [];
    for await (const m of audioStream) morceaux.push(m);
    const mp3 = Buffer.concat(morceaux);
    console.log("voix", texte.length, "caracteres ->", mp3.length, "octets");
    res.setHeader("Content-Type", "audio/mpeg");
    res.setHeader("Accept-Ranges", "bytes");
    // Le lecteur de la montre relit le fichier par morceaux (plusieurs requetes Range) : le cache du CDN Vercel
    // evite de refaire la synthese a chaque requete.
    res.setHeader("Cache-Control", "public, max-age=600, s-maxage=600");
    const plage = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || "");
    if (plage && (plage[1] || plage[2])) {
      let debut = plage[1] ? +plage[1] : Math.max(0, mp3.length - +plage[2]);
      let fin = plage[1] && plage[2] ? Math.min(+plage[2], mp3.length - 1) : mp3.length - 1;
      if (debut >= mp3.length) { res.setHeader("Content-Range", "bytes */" + mp3.length); return res.status(416).end(); }
      res.setHeader("Content-Range", "bytes " + debut + "-" + fin + "/" + mp3.length);
      res.setHeader("Content-Length", fin - debut + 1);
      return res.status(206).send(mp3.subarray(debut, fin + 1));
    }
    res.setHeader("Content-Length", mp3.length);
    return res.status(200).send(mp3);
  } catch (e) {
    console.error(e);
    return res.status(502).json({ ok: false, erreur: "synthese vocale indisponible" });
  } finally {
    try { tts.close(); } catch (e) {}
  }
};
