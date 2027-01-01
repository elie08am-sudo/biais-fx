// Le direct de la page scalping : fil d'actualité, cours et calendrier, relayés sans clé et sans Claude.
// Les adresses sont fixes : rien de ce que demande la page ne choisit une adresse à télécharger.
// FinancialJuice n'est pas relayé : ses conditions l'interdisent. La page affiche son module officiel.
const FILS = [
  ["investingLive", "https://investinglive.com/feed/", 60],
  ["Fed", "https://www.federalreserve.gov/feeds/press_all.xml", 300],
  ["BCE", "https://www.ecb.europa.eu/rss/press.html", 300],
  ["BoE", "https://www.bankofengland.co.uk/rss/news", 300],
  ["BoJ", "https://www.boj.or.jp/en/rss/whatsnew.xml", 300],
  ["BNS", "https://www.snb.ch/public/en/rss/pressrel", 300],
  ["BoC", "https://www.bankofcanada.ca/content_type/press-releases/feed/", 300],
  ["RBA", "https://www.rba.gov.au/rss/rss-cb-media-releases.xml", 300],
  ["RBNZ", "https://www.rbnz.govt.nz/feeds/news", 300],
];
const DEV = {
  USD: /\b(fed|fomc|federal reserve|powell|warsh|waller|jefferson|treasur(y|ies)|trump|white house|nonfarm|payrolls?|dollar|usd|washington|wall street|s&p|nasdaq|ism|jolts|adp|nfp|michigan|chicago pmi|philly fed|empire (state|manufacturing))\b|\bU\.?S\.?\b/i,
  EUR: /\b(ecb|lagarde|euro|eur|eurozone|euro[- ]area|german(y)?|france|french|ital(y|ian)|spain|bundesbank)\b/i,
  GBP: /\b(boe|bank of england|bailey|britain|british|sterling|gbp|gilts?)\b|\bU\.?K\.?\b/i,
  JPY: /\b(boj|bank of japan|ueda|japan(ese)?|yen|jpy|tokyo|takaichi|katayama)\b/i,
  CHF: /\b(snb|swiss|switzerland|franc|chf|schlegel)\b/i,
  CAD: /\b(boc|bank of canada|macklem|canad(a|ian)|loonie|cad|crude|wti|brent|opec\+?|oil)\b/i,
  AUD: /\b(rba|bullock|australian?|aussie|aud|iron ore|china|chinese|pboc|beijing)\b/i,
  NZD: /\b(rbnz|new zealand|kiwi|nzd|breman)\b/i,
};
const SOURCE = { Fed: "USD", BCE: "EUR", BoE: "GBP", BoJ: "JPY", BNS: "CHF", BoC: "CAD", RBA: "AUD", RBNZ: "NZD" };
const CHAUD = /\b(intervention|intervene|emergency|unscheduled|attack|strikes?|missiles?|war|ceasefire|sanctions?|tariffs?|rate (decision|hike|cut)|hikes?|cuts? rates|holds? rates|cpi|inflation|payrolls?|gdp|resigns?|surprise|unexpected(ly)?|blockade|explosion)\b/i;
// Analyse technique, publicités et articles maison : hors du fil
const BRUIT = /\b(\d+[- ](hour|day|bar|week) MA|moving averages?|technical(s|ly)?|fibonacci|support|resistance|buyers|sellers|swing (area|level)|demo (trading )?account|licen[cs]e|brokers?|prop firm|kickstart|trade ideas?|elliott|bitcoin|ethereum|crypto|insights from|how to|webinar)\b/i;
// Sens d'une surprise : au-dessus de l'attendu soutient la devise, sauf chômage et inscriptions. Stocks et cas ambigus : pas de sens.
const PLUS = /\b(cpi|ppi|pce|inflation|wages?|earnings|gdp|pmi|ism|index|sales|production|orders|confidence|sentiment|payrolls?|employment|jobs|starts|trade balance|current account|climate|spending)\b/i;
const MOINS = /\b(unemployment|jobless|claims|claimant)\b/i;
const nb = s => parseFloat(String(s).replace(/,/g, ""));
const GROS = /\b(cpi|pce|inflation|payrolls?|employment change|unemployment)\b/i; // inflation et emploi : poids moyen, le reste faible
export function sensPub(nom, reel, prevu) {
  const k = MOINS.test(nom) ? -1 : /inventor/i.test(nom) ? 0 : PLUS.test(nom) ? 1 : 0, u = s => (String(s).match(/[%KMB]$/i) || [""])[0].toUpperCase();
  return k && u(reel) === u(prevu) ? k * Math.sign(nb(reel) - nb(prevu)) * (GROS.test(nom) ? 2 : 1) || 0 : 0;
}
const D7 = ["EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"];

const memoire = new Map(); // garde la dernière bonne réponse tant que l'instance vit
async function prendre(url, ttl, type = "text") {
  const m = memoire.get(url), t = Date.now();
  if (m && t - m.t < ttl * 1000) return m.v;
  try {
    const r = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; biais-fx/1.0; lecteur RSS personnel)", Accept: "*/*" }, cf: { cacheTtl: ttl, cacheEverything: true }, signal: AbortSignal.timeout(9000) });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const v = await r[type]();
    memoire.set(url, { t, v }); return v;
  } catch (e) { if (m && t - m.t < 36e5) return m.v; throw e; }
}
const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", "#39": "'" };
const net = s => (s || "").replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1").replace(/&(#x?[0-9a-f]+|\w+);/gi, (a, c) => ENT[c.toLowerCase()] ?? (c[0] === "#" ? String.fromCodePoint(c[1].toLowerCase() === "x" ? parseInt(c.slice(2), 16) : +c.slice(1)) : a)).replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();
const balise = (x, n) => { const m = x.match(new RegExp(`<(?:\\w+:)?${n}(?:\\s[^>]*)?>([\\s\\S]*?)</(?:\\w+:)?${n}>`, "i")); return m ? net(m[1]) : ""; };

export function lireRss(xml, nom) {
  return (xml.match(/<(item|entry)[\s>][\s\S]*?<\/\1>/gi) || []).slice(0, 80).map(x => {
    const d = new Date(balise(x, "pubDate") || balise(x, "date") || balise(x, "published") || balise(x, "updated"));
    const titre = balise(x, "title"), lien = balise(x, "link") || (x.match(/<link[^>]*href="([^"]+)"/i) || [])[1] || "";
    if (!titre || isNaN(d)) return null;
    const dev = SOURCE[nom] ? [SOURCE[nom]] : Object.keys(DEV).filter(k => DEV[k].test(titre));
    if (nom === "investingLive" && BRUIT.test(titre)) return null;
    // « trade balance -162.7B vs -147.2B estimate » : la donnée publiée face à l'attendu, sans interprétation
    const a = titre.match(/^(.*?)\s([-+]?\d[\d.,]*[%KMB]?)(?:\s+[ymq]\/[ymq])?\s+(?:vs\.?|versus)\s+([-+]?\d[\d.,]*[%KMB]?)\s+(est|exp|forecast|consensus)/i)
      || titre.match(/^(.*?)\s([-+]?\d[\d.,]*[%KMB]?)(?:\s+[ymq]\/[ymq])?\s*[,(]?\s*(?:vs\.?\s+)?(?:expected|exp\.?|estimates?|est\.?|forecasts?|consensus)\s+(?:of\s+|at\s+)?([-+]?\d[\d.,]*[%KMB]?)/i);
    return { t: d.toISOString(), src: nom, titre: titre.slice(0, 260), lien: /^https?:\/\//.test(lien) ? lien : "", dev, chaud: CHAUD.test(titre), ...(a ? { pub: { nom: a[1].replace(/\s*[:\-–]\s*$/, ""), reel: a[2], prevu: a[3], sens: dev.length === 1 ? sensPub(a[1], a[2], a[3]) : 0 } } : {}) };
  }).filter(Boolean);
}
async function fil() {
  const etat = [], tout = [];
  await Promise.all(FILS.map(async ([nom, url, ttl]) => {
    try { const l = lireRss(await prendre(url, ttl), nom); tout.push(...l); etat.push({ nom, n: l.length }); }
    catch (e) { etat.push({ nom, n: 0, err: String(e.message || e).slice(0, 60) }); }
  }));
  const vus = new Set(), lim = Date.now() - 36 * 36e5;
  const titres = tout.filter(x => { const d = +new Date(x.t), c = x.titre.toLowerCase().replace(/\W+/g, "").slice(0, 60); return d > lim && d < Date.now() + 36e5 && !vus.has(c) && vus.add(c); }).sort((a, b) => b.t < a.t ? -1 : 1).slice(0, 160);
  return { le: new Date().toISOString(), fils: etat, titres };
}
async function cours() { // valeur de chaque devise en dollars, maintenant et au dernier fixing de la BCE
  const r = { le: new Date().toISOString(), usd: null, ref: null, err: [] };
  try {
    const t = (await prendre("https://api.coinbase.com/v2/exchange-rates?currency=USD", 20, "json")).data?.rates || {}, x = Object.fromEntries(D7.filter(d => +t[d] > 0).map(d => [d, 1 / +t[d]]));
    if (Object.keys(x).length === 7) r.usd = x; else throw new Error("réponse incomplète");
  } catch (e) { r.err.push("cours : " + String(e.message || e).slice(0, 80)); }
  try {
    const x = await prendre("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", 600), v = {}, date = (x.match(/time=['"](\d{4}-\d\d-\d\d)/) || [])[1];
    for (const m of x.matchAll(/currency=['"](\w{3})['"]\s+rate=['"]([\d.]+)/g)) v[m[1]] = +m[2];
    if (date && v.USD) r.ref = { date, usd: Object.fromEntries(D7.map(d => [d, d === "EUR" ? v.USD : v.USD / v[d]])) };
  } catch (e) { r.err.push("fixing : " + String(e.message || e).slice(0, 80)); }
  return r;
}
const ROUTES = { "/api/fil": [fil, 20], "/api/cours": [cours, 10] };
export default {
  async fetch(req, env) {
    const u = new URL(req.url), r = ROUTES[u.pathname];
    if (!r || req.method !== "GET") return env.ASSETS ? env.ASSETS.fetch(req) : new Response("", { status: 404 });
    try { return Response.json(await r[0](), { headers: { "Cache-Control": `public, max-age=${r[1]}` } }); }
    catch (e) { return Response.json({ err: [String(e.message || e).slice(0, 120)] }, { status: 502 }); }
  },
};
