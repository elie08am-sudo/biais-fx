// Le direct de la page scalping : fil d'actualité, cours et calendrier, relayés sans clé et sans Claude.
// Les adresses sont fixes : rien de ce que demande la page ne choisit une adresse à télécharger.
const FILS = [
  ["FinancialJuice", "https://www.financialjuice.com/feed.ashx?xy=rss", 45],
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
  USD: /\b(fed|fomc|federal reserve|powell|warsh|waller|jefferson|treasur(y|ies)|trump|white house|nonfarm|payrolls?|dollar|usd|washington|wall street|s&p|nasdaq)\b|\bU\.?S\.?\b/i,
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
const PAIRES = { EURUSD: "EUR", GBPUSD: "GBP", AUDUSD: "AUD", USDJPY: "JPY", USDCAD: "CAD", USDCHF: "CHF" };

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
    const titre = balise(x, "title").replace(/^FinancialJuice:\s*/i, ""), lien = balise(x, "link") || (x.match(/<link[^>]*href="([^"]+)"/i) || [])[1] || "";
    if (!titre || isNaN(d)) return null;
    const dev = SOURCE[nom] ? [SOURCE[nom]] : Object.keys(DEV).filter(k => DEV[k].test(titre));
    // « Actual 2.9% (Forecast 3.0%, Previous 3.1%) » : la donnée publiée, sans interprétation
    const a = titre.match(/^(.*?)\s*Actual:?\s*([-+.\d]+\S*)\s*\((?:Forecast|Exp\.?|Consensus):?\s*([-+.\d]+[^\s,)]*)\s*,\s*Prev(?:ious)?:?\s*([-+.\d]+[^\s,)]*)/i);
    return { t: d.toISOString(), src: nom, titre: titre.slice(0, 260), lien: /^https?:\/\//.test(lien) ? lien : "", dev, chaud: CHAUD.test(titre), ...(a ? { pub: { nom: a[1].replace(/[:\-–]\s*$/, ""), reel: a[2], prevu: a[3], prec: a[4] } } : {}) };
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
async function cours() {
  const noms = Object.keys(PAIRES), r = { le: new Date().toISOString(), source: "Kraken", p: {}, err: [] };
  const alt = k => noms.find(n => k.replace(/^[XZ](?=[A-Z]{3}[XZ])|(?<=^[XZ][A-Z]{3})[XZ]/g, "") === n || k === n);
  try {
    const j = await prendre("https://api.kraken.com/0/public/Ticker?pair=" + noms.join(","), 10, "json");
    if (j.error?.length) throw new Error(j.error.join(" "));
    for (const [k, v] of Object.entries(j.result || {})) { const n = alt(k); if (n) r.p[n] = { c: +v.c[0], b: +v.b[0], a: +v.a[0], o: +v.o, h: +v.h[0], l: +v.l[0] }; }
  } catch (e) { r.err.push("cours : " + String(e.message || e).slice(0, 80)); }
  await Promise.all(noms.map(async n => { // amplitude moyenne des 20 derniers jours ouvrés
    try {
      const j = await prendre(`https://api.kraken.com/0/public/OHLC?pair=${n}&interval=1440`, 21600, "json"), l = Object.entries(j.result || {}).find(([k]) => k !== "last")?.[1] || [];
      const x = l.slice(0, -1).filter(b => { const d = new Date(b[0] * 1000).getUTCDay(); return d > 0 && d < 6 && +b[2] > +b[3]; }).slice(-20);
      if (x.length > 9 && r.p[n]) r.p[n].atr = x.reduce((s, b) => s + (+b[2] - +b[3]), 0) / x.length;
    } catch (e) { r.err.push(n + " : " + String(e.message || e).slice(0, 60)); }
  }));
  try { const j = await prendre("https://api.coinbase.com/v2/exchange-rates?currency=USD", 60, "json"); const x = +j.data?.rates?.NZD; if (x) r.nzd = 1 / x; } catch (e) { r.err.push("NZD : " + String(e.message || e).slice(0, 60)); }
  return r;
}
async function calendrier() {
  const l = [], err = [];
  for (const s of ["thisweek", "nextweek"]) try {
    for (const e of await prendre(`https://nfs.faireconomy.media/ff_calendar_${s}.json`, 3600, "json")) if (DEV[e.country] && /High|Medium/.test(e.impact) && !isNaN(new Date(e.date))) l.push({ t: new Date(e.date).toISOString(), dev: e.country, titre: e.title, fort: e.impact === "High", prevu: e.forecast || "", prec: e.previous || "" });
  } catch (e) { err.push(s + " : " + String(e.message || e).slice(0, 60)); }
  return { le: new Date().toISOString(), ev: l.sort((a, b) => a.t < b.t ? -1 : 1), err };
}
const ROUTES = { "/api/fil": [fil, 20], "/api/cours": [cours, 10], "/api/calendrier": [calendrier, 600] };
export default {
  async fetch(req, env) {
    const u = new URL(req.url), r = ROUTES[u.pathname];
    if (!r || req.method !== "GET") return env.ASSETS ? env.ASSETS.fetch(req) : new Response("", { status: 404 });
    try { return Response.json(await r[0](), { headers: { "Cache-Control": `public, max-age=${r[1]}` } }); }
    catch (e) { return Response.json({ err: [String(e.message || e).slice(0, 120)] }, { status: 502 }); }
  },
};
