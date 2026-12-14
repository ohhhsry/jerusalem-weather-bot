// Core weather logic for the Telegram bot on Netlify (port of docs/index.html + weatherbot/*.py)
export const PLACES = [
  { key: "beit_hanina", name: "بيت حنينا", lat: 31.8355, lon: 35.2185, main: 1 },
  { key: "shuafat", name: "شعفاط", lat: 31.8160, lon: 35.2300, main: 1 },
  { key: "old_city", name: "البلدة القديمة", lat: 31.7767, lon: 35.2345 },
  { key: "wadi_joz", name: "وادي الجوز", lat: 31.7890, lon: 35.2330 },
  { key: "jabal_mukaber", name: "جبل المكبر", lat: 31.7520, lon: 35.2390 },
  { key: "beit_safafa", name: "بيت صفافا", lat: 31.7440, lon: 35.2080 },
  { key: "al_ram", name: "الرام", lat: 31.8500, lon: 35.2330 },
  { key: "ramallah", name: "رام الله", lat: 31.9038, lon: 35.2034 },
  { key: "bethlehem", name: "بيت لحم", lat: 31.7054, lon: 35.2024 },
  { key: "jericho", name: "أريحا", lat: 31.8611, lon: 35.4597 }];
const MODELS = ["ecmwf_ifs025", "icon_seamless", "gfs_seamless", "ukmo_seamless", "meteofrance_seamless"];
const VARS = ["temperature_2m", "apparent_temperature", "precipitation", "precipitation_probability", "weather_code", "wind_speed_10m", "wind_gusts_10m", "relative_humidity_2m", "cloud_cover", "pressure_msl"];
const DAYS = ["الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"];
const MONTHS_AR = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"];
const OUT = [7, 19];
export const WEBAPP = "https://jerusalem-weather-bh.netlify.app/";

const med = a => { a = a.filter(v => v != null).sort((x, y) => x - y); if (!a.length) return null; const m = a.length >> 1; return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2 };
const mean = a => { a = a.filter(v => v != null); return a.length ? a.reduce((s, v) => s + v, 0) / a.length : null };
export const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function build(h) {
  const out = [];
  h.time.forEach((t, i) => {
    const col = v => MODELS.map(m => (h[v + "_" + m] || [])[i]);
    const temps = col("temperature_2m"); if (temps.every(v => v == null)) return;
    const pr = col("precipitation").filter(v => v != null), n = pr.length, wet = pr.filter(v => v >= .1).length;
    const agree = n ? wet / n : 0, prob = mean(col("precipitation_probability"));
    const codes = col("weather_code").filter(v => v != null), temp = med(temps);
    const cnt = s => codes.filter(c => s.includes(c)).length;
    out.push({ t, hr: +t.slice(11, 13), date: t.slice(0, 10), temp, feels: med(col("apparent_temperature")) ?? temp,
      precip: mean(pr) || 0, chance: Math.round(prob == null ? agree * 100 : .6 * agree * 100 + .4 * prob), agree: wet + "/" + n,
      wind: med(col("wind_speed_10m")) || 0, gust: med(col("wind_gusts_10m")) || 0, hum: med(col("relative_humidity_2m")) || 0,
      cloud: med(col("cloud_cover")) || 0, pressure: med(col("pressure_msl")) || 0, thunder: cnt([95, 96, 99]) >= 2, snow: cnt([71, 73, 75, 77, 85, 86]) >= 2 && temp <= 3 });
  });
  out.forEach(x => { x.wet = x.chance >= 30 && x.precip >= .05; x.rainy = x.chance >= 50 && x.precip >= .1 });
  return out;
}
export function windows(hs) {
  const w = []; let c = null, dry = 0;
  for (const h of hs) {
    if (h.wet) { if (!c) c = { hours: [] }; c.hours.push(h); dry = 0 }
    else if (c) { if (++dry > 1) { w.push(c); c = null; dry = 0 } }
  }
  if (c) w.push(c);
  return w.map(x => ({ hours: x.hours, start: x.hours[0], last: x.hours.at(-1), endHr: (x.hours.at(-1).hr + 1) % 24,
    max: Math.max(...x.hours.map(h => h.chance)), total: x.hours.reduce((s, h) => s + h.precip, 0),
    peak: Math.max(...x.hours.map(h => h.precip)), thunder: x.hours.some(h => h.thunder), snow: x.hours.some(h => h.snow) })).filter(x => x.max >= 30);
}
export function arHour(h) { const n = h % 12 || 12; if (h === 0) return "12 بالليل";
  const p = h <= 1 ? "بالليل" : h <= 5 ? "الفجر" : h <= 10 ? "الصبح" : h <= 12 ? "الضهر" : h <= 14 ? "بعد الضهر" : h <= 17 ? "العصر" : h <= 20 ? "المسا" : "بالليل"; return n + " " + p }
const inten = mm => mm < .5 ? "خفيفة" : mm < 2.5 ? "متوسطة" : mm < 7.6 ? "غزيرة" : "غزيرة جداً";
const cert = c => c >= 70 ? "شبه أكيدة" : c >= 50 ? "مرجّحة" : "احتمال ضعيف";

export function outfit(hs) {
  if (!hs.length) return null;
  const f = hs.map(h => h.feels), fmin = Math.min(...f), fmax = Math.max(...f);
  const m = f.slice(0, 3), fs = m.reduce((a, b) => a + b, 0) / m.length, key = Math.min(fmin + 1.5, fs);
  const w = windows(hs), mm = w.filter(x => x.max >= 45).reduce((s, x) => s + x.total, 0);
  const likely = w.some(x => x.max >= 50), possible = w.length > 0, heavy = w.some(x => x.peak >= 2.5), snow = hs.some(h => h.snow), windy = Math.max(...hs.map(h => h.gust)) >= 40;
  const top = key <= 7 ? "🧶 بلوزة ثقيلة (صوف)" : key <= 13 ? "🧥 هودي" : key <= 19 ? "👕 بلوزة خفيفة كم طويل" : "👕 تيشيرت";
  const jk = (key <= 6 || snow || (likely && key <= 10)) ? "🧥 جاكيت ثقيل" + (likely || snow ? " ضد المي (مع كبوش)" : "")
    : (key <= 15 || likely || (windy && key <= 18)) ? "🧥 جاكيت خفيف" + (likely ? " ضد المي (مع كبوش)" : "") : "🚫 بدون جاكيت";
  const sh = (snow || heavy || mm >= 3 || (likely && mm >= 1.5)) ? "🥾 بوصطار" : "👟 بوت عادي";
  const ex = [];
  if (likely) ex.push("☂️ خود شمسية"); else if (possible) ex.push("☂️ شمسية صغيرة احتياط");
  if (key <= 6 || snow) ex.push("🧣 شال وكفوف"); if (key <= 4) ex.push("🧢 طاقية صوف");
  if (windy) ex.push("💨 الهوا قوي"); if (fmax - fmin >= 8) ex.push("🧅 البس طبقات"); if (snow) ex.push("⚠️ انتبه للجليد");
  let why = `المحسوسة وقت الطلعة بين ${Math.round(fmin)}° و ${Math.round(fmax)}°`;
  if (likely) why += `، ومتوقع حوالي ${mm.toFixed(1)} ملم شتا`;
  return { top, jk, sh, ex, why };
}
export function condText(h) {
  if (h.snow) return "❄️ تلج"; if (h.thunder && h.wet) return "⛈ شتا مع رعد"; if (h.rainy) return "🌧 شتا " + inten(h.precip);
  if (h.wet) return "🌦 زخات متفرقة"; if (h.cloud >= 80) return "☁️ غايم"; if (h.cloud >= 35) return "⛅ غايم جزئياً";
  return h.hr < 6 || h.hr >= 18 ? "🌙 صافي" : "☀️ مشمس";
}
export function nowParts(d = new Date()) {
  const p = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jerusalem", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(d);
  const g = t => p.find(x => x.type === t).value;
  return { key: `${g("year")}-${g("month")}-${g("day")}T${g("hour")}:00`, date: `${g("year")}-${g("month")}-${g("day")}`, hr: +g("hour"), min: +g("minute") };
}
export function laundry(hs, fromHr = 8) {
  const day = hs.filter(h => h.hr >= Math.max(fromHr, 8) && h.hr < 17), later = hs.filter(h => h.hr >= 17);
  if (!day.length) return { e: "😐", t: "فات وقت النشر اليوم", d: "" };
  const wet = day.filter(h => h.wet && h.chance >= 40), night = later.filter(h => h.wet && h.chance >= 40);
  if (wet.length) { const f = wet[0], before = day.filter(h => h.hr < f.hr && !h.wet).length;
    return before >= 4 ? { e: "⚠️", t: "انشر الصبح بكير ولمّه بسرعة", d: `الشتا بتبلش حوالي ${arHour(f.hr)}` } : { e: "❌", t: "لا تنشر برا", d: `في شتا حوالي ${arHour(f.hr)} — انشر جوا` } }
  const av = f => day.reduce((s, h) => s + f(h), 0) / day.length, hum = av(h => h.hum), score = (100 - hum) * .5 + av(h => Math.min(h.wind, 25)) + (100 - av(h => h.cloud)) * .2 + av(h => h.temp);
  const tail = night.length ? ` · لمّه قبل ${arHour(night[0].hr)} (بتشتي بالليل)` : "";
  if (score >= 55) return { e: "✅", t: "يوم ممتاز للغسيل", d: "شمس وهوا — بينشف بسرعة" + tail };
  if (score >= 40) return { e: "👍", t: "بتقدر تنشر", d: `بينشف بس بدو وقت (رطوبة ${Math.round(hum)}%)` + tail };
  return { e: "😐", t: "بتقدر تنشر بس بطيء", d: `الرطوبة عالية ${Math.round(hum)}% — الأحسن عالبلكونة المسكّرة` + tail };
}
export function findSystems(hs, today) {
  const dates = [...new Set(hs.map(h => h.date))].filter(d => d >= today);
  const days = dates.map(d => { const x = hs.filter(h => h.date === d); return { d, hs: x, rain: x.reduce((s, h) => s + h.precip, 0), ch: Math.max(...x.map(h => h.chance)),
    tmax: Math.max(...x.map(h => h.temp)), tmin: Math.min(...x.map(h => h.temp)), gust: Math.max(...x.map(h => h.gust)), snow: x.some(h => h.snow), thunder: x.some(h => h.thunder && h.wet),
    p: Math.min(...x.map(h => h.pressure || 9999)), n: Math.max(...x.map(h => +h.agree.split("/")[1])) } }).filter(d => d.hs.length >= 12);
  if (!days.length) return [];
  const pmax = Math.max(...days.map(d => d.p < 9999 ? d.p : 0));
  const stormy = d => d.snow || (d.rain >= 2 && d.ch >= 50) || (d.rain >= 1 && d.ch >= 65);
  const groups = []; let cur = [], gap = 0;
  for (const d of days) { if (stormy(d)) { cur.push(d); gap = 0 } else if (cur.length && d.rain >= .5 && !gap) { cur.push(d); gap = 1 } else { if (cur.length) groups.push(cur); cur = []; gap = 0 } }
  if (cur.length) groups.push(cur);
  const conf = (d, n) => { const a = (new Date(d) - new Date(today)) / 864e5; return a <= 3 && n >= 4 ? "عالية" : a <= 7 ? "متوسطة" : "مبدئية — ممكن تتغيّر" };
  const out = groups.map(g => { const hrs = g.flatMap(d => d.hs), ws = windows(hrs).filter(w => w.max >= 50), w2 = ws.length ? ws : windows(hrs);
    const total = g.reduce((s, d) => s + d.rain, 0), gust = Math.max(...g.map(d => d.gust)), tmax = Math.max(...g.map(d => d.tmax)), tmin = Math.min(...g.map(d => d.tmin));
    const snow = g.some(d => d.snow), thunder = g.some(d => d.thunder), drop = pmax - Math.min(...g.map(d => d.p));
    const score = total / 12 + (gust >= 55) + (gust >= 75) + .5 * (drop >= 10) + 2 * snow + (tmax <= 8) + .5 * thunder, lv = score < 1 ? 1 : score < 2.2 ? 2 : score < 3.8 ? 3 : 4;
    const notes = []; if (thunder) notes.push("فرصة لعواصف رعدية"); if (gust >= 55) notes.push(`رياح قوية لحد ${Math.round(gust)} كم/س`); if (tmin <= 2) notes.push("فرصة صقيع"); if (total >= 30) notes.push("فرصة سيول");
    return { kind: snow ? "❄️ منخفض ثلجي" : (tmax <= 11 || tmin <= 4) ? "🌀 منخفض بارد وماطر" : "🌧 منخفض ماطر", cold: false, lv, total, tmax, tmin, notes,
      s: w2.length ? w2[0].start : g[0].hs[0], e: w2.length ? w2.at(-1).last : g.at(-1).hs.at(-1), days: g.length, conf: conf(g[0].d, g[0].n), snow } }).filter(s => s.total >= 3 || s.snow);
  const cold = days.filter(d => d.tmax <= 9 && !groups.flat().includes(d));
  for (let i = 0; i < cold.length; i++) { let j = i; while (j + 1 < cold.length && (new Date(cold[j + 1].d) - new Date(cold[j].d)) === 864e5) j++;
    if (j > i) out.push({ kind: "🥶 موجة برد", cold: true, lv: 2, total: 0, tmax: Math.max(...cold.slice(i, j + 1).map(d => d.tmax)), tmin: Math.min(...cold.slice(i, j + 1).map(d => d.tmin)), notes: [],
      s: cold[i].hs[0], e: cold[j].hs.at(-1), days: j - i + 1, conf: conf(cold[i].d, cold[i].n) }); i = j }
  return out.sort((a, b) => a.s.t < b.s.t ? -1 : 1);
}

// ---------- data ----------
async function getJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error("HTTP " + r.status); return r.json() }
// warm function instances keep this between invocations (Open-Meteo has per-minute limits)
const CACHE = {};
async function cached(key, ttlMin, fn) {
  const c = CACHE[key]; if (c && Date.now() - c.at < ttlMin * 6e4) return c.v;
  try { const v = await fn(); CACHE[key] = { at: Date.now(), v }; return v }
  catch (e) { if (c) return c.v; throw e }
}
export const fetchAll = () => cached("all", 10, _fetchAll);
export const fetchLong = () => cached("long", 30, _fetchLong);
async function _fetchAll(days = 8) {
  const q = new URLSearchParams({ latitude: PLACES.map(p => p.lat).join(","), longitude: PLACES.map(p => p.lon).join(","),
    hourly: VARS.join(","), models: MODELS.join(","), timezone: "Asia/Jerusalem", forecast_days: days, past_hours: 3 });
  const raw = await getJSON("https://api.open-meteo.com/v1/forecast?" + q), list = Array.isArray(raw) ? raw : [raw];
  const D = {}; PLACES.forEach((p, k) => D[p.key] = build(list[k].hourly)); return D;
}
async function _fetchLong() {
  const p = PLACES[0], q = new URLSearchParams({ latitude: p.lat, longitude: p.lon, hourly: VARS.join(","), models: MODELS.join(","), timezone: "Asia/Jerusalem", forecast_days: 16 });
  return build((await getJSON("https://api.open-meteo.com/v1/forecast?" + q)).hourly);
}

// ---------- dates ----------
const ymd = d => `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-${String(d.getUTCDate()).padStart(2, "0")}`;
const todayD = () => { const k = nowParts().date; return new Date(Date.UTC(+k.slice(0, 4), +k.slice(5, 7) - 1, +k.slice(8, 10))) };
const addD = (d, n) => new Date(d.getTime() + n * 864e5);
const dt = s => new Date(s + "T00:00:00Z");
const arDate = d => `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS_AR[d.getUTCMonth()]}`;
const dayName = date => { const t = nowParts().date, d = dt(date), k = Math.round((d - dt(t)) / 864e5); return (k === 0 ? "اليوم" : k === 1 ? "بكرا" : DAYS[d.getUTCDay()]) + " " + d.getUTCDate() + "/" + (d.getUTCMonth() + 1) };
function mkDate(dd, mo, y, today) { const c = new Date(Date.UTC(y || today.getUTCFullYear(), mo - 1, dd)); if (c.getUTCMonth() !== mo - 1) return null;
  if (!y && (today - c) / 864e5 > 200) c.setUTCFullYear(today.getUTCFullYear() + 1); return c }

// ---------- Arabic question parser ----------
const ALIAS = { beit_hanina: ["بيت حنينا", "حنينا"], shuafat: ["شعفاط"], old_city: ["البلده القديمه", "البلد القديمه", "باب العامود", "الاقصي"],
  ramallah: ["رام الله", "رامالله", "البيره"], bethlehem: ["بيت لحم"], jericho: ["اريحا"], wadi_joz: ["وادي الجوز"],
  jabal_mukaber: ["جبل المكبر", "المكبر"], beit_safafa: ["بيت صفافا", "صفافا"], al_ram: ["الرام"] };
const WD = { "اثنين": 1, "تنين": 1, "ثلاثاء": 2, "تلاتا": 2, "ثلاثا": 2, "تلات": 2, "اربعاء": 3, "اربعا": 3, "خميس": 4, "جمعه": 5, "سبت": 6, "احد": 0, "حد": 0 };
const MN = { "كانون الثاني": 1, "يناير": 1, "شباط": 2, "فبراير": 2, "اذار": 3, "مارس": 3, "نيسان": 4, "ابريل": 4, "ايار": 5, "مايو": 5, "حزيران": 6, "يونيو": 6,
  "تموز": 7, "يوليو": 7, "اب": 8, "اغسطس": 8, "ايلول": 9, "سبتمبر": 9, "تشرين الاول": 10, "اكتوبر": 10, "تشرين الثاني": 11, "نوفمبر": 11, "كانون الاول": 12, "ديسمبر": 12 };
const PARTS = { "الفجر": [3, 6], "الصبح": [6, 11], "الصباح": [6, 11], "الضهر": [11, 14], "الظهر": [11, 14], "العصر": [14, 17], "المسا": [17, 21], "المساء": [17, 21], "الليل": [21, 24], "بالليل": [21, 24] };
export const norm = s => " " + s.replace(/[ً-ْـ]/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/ئ/g, "ي")
  .replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/\s+/g, " ").trim() + " ";

export function parseQ(text) {
  const t = norm(text), today = todayD();
  let place = PLACES[0];
  outer: for (const [k, ns] of Object.entries(ALIAS)) for (const n of ns) if (t.includes(norm(n).trim())) { place = PLACES.find(p => p.key === k); break outer }
  let topic = "general";
  if (/منخفض|عاصفه|موجه/.test(t)) topic = "systems";
  else if (/غسيل|انشر|ننشر|نشر|ينشف|حبل/.test(t)) topic = "laundry";
  else if (/اسبوع|الويكند/.test(t)) topic = "week";
  else if (/شتا|مطر|تشتي|شمسيه|امطار|تلج|ثلج|زخات/.test(t)) topic = "rain";
  else if (/البس|لبس|جاكيت|بلوزه|هودي|حذا|بوصطار|بوت|اواعي/.test(t)) topic = "outfit";
  else if (/حراره|درجه|برد|بارد|دافي|شوب|حر /.test(t)) topic = "temp";
  else if (/\s(ال)?(هوا|رياح|ريح)[\s؟?]/.test(t)) topic = "wind";
  let day = null, m;
  if (/بعد بكرا|بعد بكره|بعد غد/.test(t)) day = addD(today, 2);
  else if (/قبل مبارح|اول مبارح/.test(t)) day = addD(today, -2);
  else if (/بكرا|بكره|غدا|الغد/.test(t)) day = addD(today, 1);
  else if (/مبارح|امبارح|البارحه| امس/.test(t)) day = addD(today, -1);
  else if (m = t.match(/(بعد|قبل) (\d+) (يوم|ايام)/)) day = addD(today, (m[1] === "بعد" ? 1 : -1) * +m[2]);
  else {
    let mm = null; for (const [n, mo] of Object.entries(MN).sort((a, b) => b[0].length - a[0].length)) { const r = t.match(new RegExp("(\\d{1,2}) (?:شهر )?" + n + "(?: (\\d{4}))?")); if (r) { mm = [+r[1], mo, r[2] ? +r[2] : null]; break } }
    if (mm) day = mkDate(mm[0], mm[1], mm[2], today);
    else if (m = t.match(/(\d{1,2})\s*[\/\-.]\s*(\d{1,2})(?:\s*[\/\-.]\s*(\d{2,4}))?/)) { let y = m[3] ? +m[3] : null; if (y && y < 100) y += 2000; day = mkDate(+m[1], +m[2], y, today) }
    else for (const [n, wd] of Object.entries(WD)) { if (new RegExp("(?:^|\\s)(?:ال|يوم ال|يوم )?" + n + "(?:\\s|$|؟)").test(t)) {
      let diff = (wd - today.getUTCDay() + 7) % 7; if (/الماضي|اللي فات|الفايت/.test(t)) diff = diff ? diff - 7 : -7; else if (/الجاي|القادم/.test(t) && !diff) diff = 7; day = addD(today, diff); break } }
  }
  if (!day && !/\d/.test(t)) day = today;
  let hours = null; const mh = t.match(/(?:^|\s)(?:الساعه|ساعه|ع|على)\s*(\d{1,2})/);
  const part = Object.entries(PARTS).find(([k]) => t.includes(" " + k + " ") || t.includes(k + "؟"));
  if (mh) { let h = +mh[1] % 24; if (part && part[1][0] >= 11 && h < 12) h += 12; else if (!part && h >= 1 && h <= 6) h += 12; hours = [h, h + 1] }
  else if (part) hours = part[1];
  return { day, place, topic, hours };
}

async function hoursFor(ctx, place, day) {
  const key = ymd(day), have = ctx.D && ctx.D[place.key].filter(h => h.date === key);
  if (have && have.length >= 20) return { hs: have, src: "forecast" };
  const delta = Math.round((day - todayD()) / 864e5);
  if (delta >= -90 && delta <= 15) {
    const q = new URLSearchParams({ latitude: place.lat, longitude: place.lon, hourly: VARS.join(","), models: MODELS.join(","), timezone: "Asia/Jerusalem", start_date: key, end_date: key });
    return { hs: build((await getJSON("https://api.open-meteo.com/v1/forecast?" + q)).hourly), src: "forecast" };
  }
  if (delta < 0) {
    const v = VARS.filter(x => x !== "precipitation_probability");
    const q = new URLSearchParams({ latitude: place.lat, longitude: place.lon, hourly: v.join(","), timezone: "Asia/Jerusalem", start_date: key, end_date: key });
    const h = (await getJSON("https://archive-api.open-meteo.com/v1/archive?" + q)).hourly, fake = { time: h.time }; v.forEach(x => MODELS.forEach((m, i) => fake[x + "_" + m] = i ? [] : h[x]));
    return { hs: build(fake), src: "archive" };
  }
  return { hs: [], src: "far" };
}
async function climate(place, day) {
  const y = todayD().getUTCFullYear() - 1, q = new URLSearchParams({ latitude: place.lat, longitude: place.lon, daily: "temperature_2m_max,temperature_2m_min,precipitation_sum", timezone: "Asia/Jerusalem", start_date: `${y - 9}-01-01`, end_date: `${y}-12-31` });
  const d = (await getJSON("https://archive-api.open-meteo.com/v1/archive?" + q)).daily; let mx = 0, mn = 0, wet = 0, n = 0;
  d.time.forEach((t, i) => { const c = new Date(Date.UTC(day.getUTCFullYear(), +t.slice(5, 7) - 1, +t.slice(8, 10))); if (Math.abs((c - day) / 864e5) <= 3 && d.temperature_2m_max[i] != null) { mx += d.temperature_2m_max[i]; mn += d.temperature_2m_min[i]; wet += (d.precipitation_sum[i] || 0) >= 1; n++ } });
  return n ? { max: mx / n, min: mn / n, pct: Math.round(100 * wet / n) } : null;
}

// ---------- message blocks ----------
const winTxt = w => `• <b>من ${arHour(w.start.hr)} لـ ${arHour(w.endHr)}</b>\n   ${inten(w.peak)} · ${w.max}% (${cert(w.max)}) · ~${w.total.toFixed(1)} ملم${w.thunder ? " · ⛈ رعد" : ""}${w.snow ? " · ❄️ تلج" : ""}`;
const outfitTxt = o => o ? `${o.top}\n${o.jk}\n${o.sh}${o.ex.length ? "\n" + o.ex.join(" · ") : ""}\n<i>${o.why}</i>` : "";
const lvName = lv => ["ضعيف", "متوسط", "قوي", "قوي جداً"][lv - 1];
export function systemsText(list) {
  if (!list.length) return "✅ ما في منخفضات بالأسبوعين الجايين — أجواء مستقرة.";
  return list.map(s => { const dur = s.days === 1 ? "يوم واحد" : s.days === 2 ? "يومين" : s.days + " أيام";
    return `<b>${s.kind} — ${lvName(s.lv)}</b> ${"▰".repeat(s.lv)}${"▱".repeat(4 - s.lv)}\n📆 بيبلش ${dayName(s.s.date)}${s.cold ? "" : " حوالي " + arHour(s.s.hr)}\n🏁 بيخلص ${dayName(s.e.date)}${s.cold ? "" : " حوالي " + arHour((s.e.hr + 1) % 24)} (${dur})\n${s.total ? `🌧 ~${Math.round(s.total)} ملم · ` : ""}🌡 ${Math.round(s.tmax)}°/${Math.round(s.tmin)}°${s.notes.length ? "\n" + s.notes.join(" · ") : ""}\n🎯 الثقة: ${s.conf}` }).join("\n\n");
}
const dayHours = (hs, date) => hs.filter(h => h.date === date);
const tmm = hs => `${Math.round(Math.max(...hs.map(h => h.temp)))}°/${Math.round(Math.min(...hs.map(h => h.temp)))}°`;
function rainLines(hs, past = false) { const ws = windows(hs); return ws.length ? ws.map(winTxt).join("\n") : (past ? "✅ ما شتت" : "✅ ما في شتا متوقعة") }
function nashra(hs) {
  const dd = hs.filter(x => x.hr >= 6 && x.hr <= 22); if (!dd.length) return "";
  const tmax = Math.max(...dd.map(x => x.temp)), cl = mean(dd.map(x => x.cloud));
  const feel = tmax <= 8 ? "باردة جداً" : tmax <= 13 ? "باردة" : tmax <= 18 ? "لطيفة مائلة للبرودة" : tmax <= 24 ? "لطيفة" : tmax <= 30 ? "دافئة" : "حارة";
  const dwn = windows(dd); let n = `أجواء ${cl < 25 ? "صافية" : cl < 65 ? "غائمة جزئياً" : "غائمة"} و${feel}، والعظمى بحدود ${Math.round(tmax)}°. `;
  n += dwn.length ? `فرص أمطار ${inten(Math.max(...dwn.map(w => w.peak)))} اعتباراً من ${arHour(dwn[0].start.hr)}${dwn.some(w => w.thunder) ? " وقد تترافق بعواصف رعدية" : ""}.` : "ولا يُتوقع هطول أمطار.";
  const g = Math.max(...dd.map(x => x.gust)); if (g >= 38) n += ` هبّات رياح نشطة تصل ${Math.round(g)} كم/س.`;
  return n;
}
function secondary(D, date) {
  return PLACES.slice(2).map(p => { const hs = dayHours(D[p.key], date); if (!hs.length) return ""; const w = windows(hs).filter(x => x.max >= 45);
    return `• ${p.name}: ${tmm(hs)} · ${w.length ? "☔ " + arHour(w[0].start.hr) : "ناشف"}` }).filter(Boolean).join("\n");
}
function dayBlock(D, date, fromHr = 0) {
  return PLACES.slice(0, 2).map(p => { const all = dayHours(D[p.key], date), hs = all.filter(h => h.hr >= fromHr);
    return `📍 <b>${p.name}</b> · ${tmm(all)}\n☔ <b>الشتا:</b>\n${rainLines(hs)}` }).join("\n\n");
}
const footer = "\n\n<i>دمج 5 نماذج طقس عالمية · Open-Meteo</i>";

export function morningMsg(D, L) {
  const n = nowParts(), hs = dayHours(D.beit_hanina, n.date), outH = hs.filter(h => h.hr >= OUT[0] && h.hr < OUT[1]);
  const lu = laundry(hs), sys = L ? findSystems(L, n.date).filter(s => (dt(s.s.date) - dt(n.date)) / 864e5 <= 10) : [];
  return `☀️ <b>صباح الخير!</b> ${arDate(dt(n.date))}\n\n${nashra(hs)}\n\n👔 <b>شو تلبس اليوم:</b>\n${outfitTxt(outfit(outH.length ? outH : hs))}\n\n${dayBlock(D, n.date)}\n\n🧺 <b>الغسيل:</b> ${lu.e} ${lu.t}${lu.d ? "\n" + lu.d : ""}${sys.length ? "\n\n🌀 <b>المنخفضات الجاية:</b>\n" + systemsText(sys) : ""}\n\n🗺 <b>باقي المناطق:</b>\n${secondary(D, n.date)}${footer}`;
}
export function eveningMsg(D) {
  const n = nowParts(), tm = ymd(addD(dt(n.date), 1)), hs = dayHours(D.beit_hanina, tm), outH = hs.filter(h => h.hr >= OUT[0] && h.hr < OUT[1]), lu = laundry(hs);
  return `🌙 <b>مسا الخير — طقس بكرا</b> ${arDate(dt(tm))}\n\n${nashra(hs)}\n\n👔 <b>شو تلبس بكرا:</b>\n${outfitTxt(outfit(outH))}\n\n${dayBlock(D, tm)}\n\n🧺 <b>الغسيل بكرا:</b> ${lu.e} ${lu.t}${lu.d ? "\n" + lu.d : ""}\n\n🗺 <b>باقي المناطق:</b>\n${secondary(D, tm)}${footer}`;
}
export function todayMsg(D) {
  const n = nowParts(), hs = dayHours(D.beit_hanina, n.date), outH = hs.filter(h => h.hr >= Math.max(OUT[0], n.hr) && h.hr < OUT[1]);
  return `📅 <b>اليوم</b> ${arDate(dt(n.date))}\n\n${nashra(hs)}\n\n${dayBlock(D, n.date, n.hr)}${outH.length >= 2 ? "\n\n👔 <b>شو تلبس:</b>\n" + outfitTxt(outfit(outH)) : ""}\n\n🗺 <b>باقي المناطق:</b>\n${secondary(D, n.date)}`;
}
export function nowMsg(D) {
  const n = nowParts();
  const lines = PLACES.slice(0, 2).map(p => { const hs = D[p.key], i = Math.max(0, hs.findIndex(h => h.t === n.key)), h = hs[i], w = windows(hs.slice(i, i + 24));
    return `📍 <b>${p.name}</b>: ${Math.round(h.temp)}° (محسوسة ${Math.round(h.feels)}°) · ${condText(h)}\n💨 هوا ${Math.round(h.wind)} كم/س · رطوبة ${Math.round(h.hum)}%\n${h.rainy ? `☔ عم تشتي هلأ${w[0] ? " — لحد حوالي " + arHour(w[0].endHr) : ""}` : w.length ? `☔ الشتا الجاية: ${w[0].start.date === n.date ? "اليوم" : "بكرا"} ${arHour(w[0].start.hr)} (${w[0].max}%)` : "✅ ما في شتا بالـ 24 ساعة الجاية"}` });
  return `🕐 <b>هلأ</b>\n\n${lines.join("\n\n")}`;
}
export function rainMsg(D) {
  const n = nowParts(), hs = D.beit_hanina, i = Math.max(0, hs.findIndex(h => h.t === n.key)), next = hs.slice(i, i + 96);
  const by = {}; windows(next).forEach(w => (by[w.start.date] ||= []).push(w));
  const ds = Object.keys(by);
  const sh = windows(D.shuafat.slice(i, i + 96));
  return `☔ <b>متى الشتا؟</b> (بيت حنينا · الأيام الأربعة الجاية)\n\n` + (ds.length ? ds.map(d => `<b>${dayName(d)}</b>\n${by[d].map(winTxt).join("\n")}`).join("\n\n") : "✅ ما في شتا متوقعة بالأيام الأربعة الجاية.")
    + (sh.length !== windows(next).length ? `\n\n📍 شعفاط: ${sh.length ? sh.map(w => `${dayName(w.start.date)} ${arHour(w.start.hr)}`).join("، ") : "ناشف"}` : "");
}
export function outfitMsg(D) {
  const n = nowParts(); let hs = dayHours(D.beit_hanina, n.date).filter(h => h.hr >= Math.max(OUT[0], n.hr) && h.hr < OUT[1]), when = "اليوم";
  if (hs.length < 2) { const tm = ymd(addD(dt(n.date), 1)); hs = dayHours(D.beit_hanina, tm).filter(h => h.hr >= OUT[0] && h.hr < OUT[1]); when = "بكرا" }
  return `👔 <b>شو تلبس ${when}؟</b>\n\n${outfitTxt(outfit(hs))}`;
}
export function weekMsg(D) {
  const n = nowParts(), hs = D.beit_hanina, dates = [...new Set(hs.map(h => h.date))].filter(d => d >= n.date).slice(0, 7);
  return `📅 <b>الأسبوع</b> (بيت حنينا)\n\n` + dates.map(d => { const dh = dayHours(hs, d), w = windows(dh).filter(x => x.max >= 40), mid = dh.find(x => x.hr === 13) || dh[0];
    return `<b>${dayName(d)}</b>: ${tmm(dh)} · ${w.length ? "☔ " + w.slice(0, 2).map(x => `${arHour(x.start.hr)}–${arHour(x.endHr)} (${x.max}%)`).join("، ") : condText(mid)}` }).join("\n");
}
export function laundryMsg(D) {
  const n = nowParts(), td = dayHours(D.beit_hanina, n.date), tm = dayHours(D.beit_hanina, ymd(addD(dt(n.date), 1)));
  const a = laundry(td, n.hr), b = laundry(tm);
  return `🧺 <b>الغسيل</b>\n\n<b>اليوم:</b> ${a.e} ${a.t}${a.d ? "\n" + a.d : ""}\n\n<b>بكرا:</b> ${b.e} ${b.t}${b.d ? "\n" + b.d : ""}`;
}
export function alertMsg(D) {
  // called at HH:00-HH:04 — warns when rain starts in the next hour in our areas
  const n = nowParts(), out = [];
  for (const p of PLACES.slice(0, 2)) {
    const hs = D[p.key], i = hs.findIndex(h => h.t === n.key); if (i < 0) continue;
    const cur = hs[i], nx = windows(hs.slice(i + 1, i + 8))[0];
    if (!cur.wet && nx && nx.start === hs[i + 1] && nx.max >= 50) out.push(`📍 <b>${p.name}</b>: الشتا بتبلش حوالي <b>${arHour(nx.start.hr)}</b> لحد ${arHour(nx.endHr)}\n   ${inten(nx.peak)} · ${nx.max}% (${cert(nx.max)})${nx.thunder ? " · ⛈ رعد" : ""}${nx.snow ? " · ❄️ تلج" : ""}`);
  }
  return out.length ? `☔ <b>تنبيه: الشتا جاي خلال ساعة!</b>\n\n${out.join("\n\n")}\n\n☂️ خود شمسية إذا طالع` : null;
}

export const HELP_TXT = "💬 <b>اسألني بكلامك العادي</b>، مثلاً:\n• في منخفض جاي؟\n• بنقدر ننشر الغسيل بكرا؟\n• بتشتي الخميس؟\n• شو ألبس بكرا الصبح؟\n• الطقس برام الله 20/12\n• كيف كان الطقس مبارح؟\n• بعد 3 أيام الساعة 5 المسا\n• 25 كانون الأول ببيت لحم\n\nأو استعمل الأزرار تحت 👇";

export async function answerQ(ctx, text) {
  const q = parseQ(text), today = todayD();
  if (/مساعده|شو بتعرف/.test(norm(text))) return HELP_TXT;
  if (q.topic === "week") return weekMsg(ctx.D);
  if (q.topic === "systems") return "🌀 <b>المنخفضات الجاية</b>\n\n" + systemsText(findSystems(await fetchLong(), nowParts().date));
  if (!q.day) return "🤔 ما فهمت التاريخ. جرّب: 20/12 أو الخميس أو بعد 3 أيام";
  const lbl = +q.day === +today ? "اليوم · " : +q.day === +addD(today, 1) ? "بكرا · " : +q.day === +addD(today, -1) ? "مبارح · " : "";
  const head = `📅 <b>${lbl}${arDate(q.day)}</b> — 📍 ${esc(q.place.name)}`;
  const { hs, src } = await hoursFor(ctx, q.place, q.day);
  if (src === "far") { const c = await climate(q.place, q.day).catch(() => null);
    return head + (c ? `\n\n🔭 لسا بكير على توقع دقيق (أبعد توقع 15 يوم).\nبس <b>عادةً</b> بهالوقت من السنة (معدل 10 سنين):\n🌡 العظمى حوالي ${Math.round(c.max)}° والصغرى ${Math.round(c.min)}°\n☔ بتشتي بحوالي ${c.pct}% من السنين` : "\n\nهاد التاريخ بعيد كتير وما إله توقع لسا.") }
  if (!hs.length) return head + "\n\nما لقيت بيانات لهاد اليوم.";
  const nowH = nowParts().hr;
  if (q.topic === "laundry") { const l = laundry(hs, +q.day === +today ? nowH : 8); return head + `\n\n🧺 ${l.e} <b>${l.t}</b>${l.d ? "\n" + l.d : ""}` }
  const past = q.day < today || (+q.day === +today && q.hours && q.hours[1] <= nowH);
  const note = src === "archive" ? "\n<i>📚 من سجل الطقس الفعلي</i>" : past ? "\n<i>📚 حسب ما سجلت النماذج لهداك اليوم</i>" : (q.day - today) / 864e5 > 7 ? "\n<i>⚠️ توقع بعيد — دقته أقل وممكن يتغيّر</i>" : "";
  const sel = (q.hours && hs.filter(h => h.hr >= q.hours[0] && h.hr < q.hours[1])) || [];
  const tmax = Math.round(Math.max(...hs.map(h => h.temp))), tmin = Math.round(Math.min(...hs.map(h => h.temp)));
  const ws = windows(hs), verb = past ? "شتت" : "رح تشتي"; const out = [head];
  if (sel.length) { const a = q.hours[0], b = q.hours[1], avg = mean(sel.map(h => h.temp)), fl = mean(sel.map(h => h.feels)), sw = windows(sel);
    out.push(`\n🕐 <b>${b - a === 1 ? arHour(a) : `من ${arHour(a)} لـ ${arHour(b % 24)}`}:</b> ${condText(sel[0])} · ${Math.round(avg)}° (محسوسة ${Math.round(fl)}°)`);
    out.push(sw.length ? `☔ إيه، ${verb} بهالوقت — ${inten(sw[0].peak)} · ${sw[0].max}%` : "✅ ناشف بهالوقت") }
  const outH = hs.filter(h => h.hr >= OUT[0] && h.hr < OUT[1]);
  if (q.topic === "rain") out.push(ws.length ? `\n☔ <b>إيه</b>، ${verb}:\n` + ws.map(winTxt).join("\n") : `\n✅ <b>لا</b>، ${past ? "ما شتت" : "ما في شتا متوقعة"} بهاد اليوم.`);
  else if (q.topic === "outfit") out.push("\n" + outfitTxt(outfit(sel.length ? sel : outH.length ? outH : hs)) + (ws.length ? "\n☔ الشتا: " + ws.map(w => `${arHour(w.start.hr)}–${arHour(w.endHr)}`).join("، ") : ""));
  else if (q.topic === "temp") out.push(`\n🌡 العظمى <b>${tmax}°</b> · الصغرى <b>${tmin}°</b>\n` + hs.filter(h => [6, 9, 12, 15, 18, 21].includes(h.hr)).map(h => `${arHour(h.hr)} ${Math.round(h.temp)}°`).join(" · "));
  else if (q.topic === "wind") { const g = hs.reduce((a, h) => h.gust > a.gust ? h : a); out.push(`\n💨 أقوى هبّات حوالي <b>${Math.round(g.gust)} كم/س</b> (${arHour(g.hr)})`) }
  else { out.push(`\n🌡 العظمى ${tmax}° · الصغرى ${tmin}°\n☔ <b>الشتا:</b>\n` + rainLines(hs, past));
    if (!past) out.push("\n👔 <b>اللبس:</b>\n" + outfitTxt(outfit(outH.length ? outH : hs))) }
  return out.join("\n") + note;
}

// ---------- telegram ----------
export const KEYBOARD = { keyboard: [[{ text: "اليوم" }, { text: "بكرا" }], [{ text: "متى الشتا؟" }, { text: "شو ألبس؟" }], [{ text: "هلأ" }, { text: "الأسبوع" }], [{ text: "🌀 المنخفضات" }, { text: "🧺 الغسيل" }], [{ text: "🌐 صفحة الطقس", web_app: { url: WEBAPP } }]], resize_keyboard: true, is_persistent: true };

export async function replyFor(text) {
  const t = (text || "").trim(), c = t.replace(/^\//, "").split(/[@\s]/)[0].toLowerCase();
  if (c === "start") return "👋 <b>أهلاً! أنا بوت طقس القدس</b>\nبركّز على بيت حنينا وشعفاط.\n\n🕕 كل يوم 6 الصبح: شو تلبس + الشتا بالساعة\n🌙 9 بالليل: طقس بكرا\n☔ تنبيه قبل الشتا بساعة\n\n" + HELP_TXT;
  if (c === "help") return HELP_TXT;
  const ctx = { D: await fetchAll() };
  if (c === "today" || t === "اليوم") return todayMsg(ctx.D);
  if (c === "tomorrow" || t === "بكرا") return eveningMsg(ctx.D).replace("🌙 <b>مسا الخير — طقس بكرا</b>", "📅 <b>بكرا</b>");
  if (c === "rain" || t === "متى الشتا؟") return rainMsg(ctx.D);
  if (c === "outfit" || t === "شو ألبس؟") return outfitMsg(ctx.D);
  if (c === "now" || t === "هلأ") return nowMsg(ctx.D);
  if (c === "week" || t === "الأسبوع") return weekMsg(ctx.D);
  if (c === "laundry" || t === "🧺 الغسيل") return laundryMsg(ctx.D);
  if (c === "systems" || t === "🌀 المنخفضات") return "🌀 <b>المنخفضات الجاية</b>\n\n" + systemsText(findSystems(await fetchLong(), nowParts().date));
  if (c === "morning") return morningMsg(ctx.D, await fetchLong().catch(() => null));
  return answerQ(ctx, t);
}
export async function tg(method, body) {
  const r = await fetch(`https://api.telegram.org/bot${process.env.TELEGRAM_TOKEN}/${method}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  return r.json();
}
export async function send(chat, text) {
  return tg("sendMessage", { chat_id: chat, text, parse_mode: "HTML", disable_web_page_preview: true, reply_markup: KEYBOARD });
}
