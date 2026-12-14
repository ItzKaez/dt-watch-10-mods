// L'enregistreur de la montre ecrit de l'Opus "brut" (format opus_demo) : pour chaque paquet,
// 4 octets big-endian = taille, 4 octets = etat final du codeur (ignore), puis le paquet.
// Whisper/Groq veut un vrai fichier : on remet les paquets dans un conteneur Ogg Opus (RFC 7845).

const CRC = new Uint32Array(256);
for (let i = 0; i < 256; i++) {
  let r = i << 24;
  for (let j = 0; j < 8; j++) r = (r & 0x80000000) ? ((r << 1) ^ 0x04c11db7) : (r << 1);
  CRC[i] = r >>> 0;
}
function crcOgg(buf) {
  let c = 0;
  for (const b of buf) c = ((c << 8) ^ CRC[((c >>> 24) ^ b) & 0xff]) >>> 0;
  return c >>> 0;
}

// Nombre d'echantillons (a 48 kHz) d'un paquet Opus, d'apres son octet TOC (RFC 6716 3.1)
function echantillons(p) {
  if (!p.length) return 0;
  const conf = p[0] >> 3;
  let taille;
  if (conf < 12) taille = [480, 960, 1920, 2880][conf & 3];        // SILK 10/20/40/60 ms
  else if (conf < 16) taille = [480, 960][conf & 1];               // hybride 10/20 ms
  else taille = [120, 240, 480, 960][conf & 3];                    // CELT 2.5/5/10/20 ms
  const c = p[0] & 3;
  const n = c === 0 ? 1 : c < 3 ? 2 : (p.length > 1 ? p[1] & 0x3f : 0);
  return taille * n;
}

// Decoupe le flux brut de la montre ; renvoie null s'il ne ressemble pas a ce format
function paquetsBruts(buf) {
  const out = [];
  let o = 0;
  while (o + 8 <= buf.length) {
    const n = buf.readUInt32BE(o);
    if (n === 0 || n > 1275 || o + 8 + n > buf.length) break;
    out.push(buf.subarray(o + 8, o + 8 + n));
    o += 8 + n;
  }
  return out.length && o >= buf.length * 0.9 ? out : null;   // tolere un dernier paquet tronque
}

function page(type, granule, serie, numero, paquets) {
  const segs = [];
  for (const p of paquets) {
    let n = p.length;
    while (n >= 255) { segs.push(255); n -= 255; }
    segs.push(n);
  }
  const h = Buffer.alloc(27 + segs.length);
  h.write("OggS", 0); h[4] = 0; h[5] = type;
  h.writeBigInt64LE(BigInt(granule), 6);
  h.writeUInt32LE(serie, 14); h.writeUInt32LE(numero, 18); h.writeUInt32LE(0, 22);
  h[26] = segs.length; Buffer.from(segs).copy(h, 27);
  const pg = Buffer.concat([h, ...paquets]);
  pg.writeUInt32LE(crcOgg(pg), 22);
  return pg;
}

function enOgg(paquets, tauxEntree = 16000) {
  const serie = 0x4d6f6e74, preskip = 312;
  const head = Buffer.alloc(19);
  head.write("OpusHead", 0); head[8] = 1; head[9] = 1;
  head.writeUInt16LE(preskip, 10); head.writeUInt32LE(tauxEntree, 12);
  const vendeur = Buffer.from("montre");
  const tags = Buffer.alloc(8 + 4 + vendeur.length + 4);
  tags.write("OpusTags", 0); tags.writeUInt32LE(vendeur.length, 8); vendeur.copy(tags, 12);
  const pages = [page(2, 0, serie, 0, [head]), page(0, 0, serie, 1, [tags])];
  let granule = preskip, num = 2, lot = [], segs = 0;
  paquets.forEach((p, i) => {
    const s = Math.floor(p.length / 255) + 1;
    if (segs + s > 255) { pages.push(page(0, granule, serie, num++, lot)); lot = []; segs = 0; }
    lot.push(p); segs += s; granule += echantillons(p);
    if (i === paquets.length - 1) pages.push(page(4, granule, serie, num++, lot));
  });
  return Buffer.concat(pages);
}

module.exports = { paquetsBruts, enOgg, echantillons };
