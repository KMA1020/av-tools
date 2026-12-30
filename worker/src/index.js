// Business Days & Holidays API. Rule-based (no scraping, no outside data).
const DAY = 86400000;
const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
const mk = (y, m, d) => new Date(Date.UTC(y, m - 1, d));
const add = (d, n) => new Date(d.getTime() + n * DAY);
const dow = (d) => d.getUTCDay(); // 0 Sun .. 6 Sat

function nthWeekday(y, m, wd, n) {
  const first = mk(y, m, 1);
  const shift = (wd - dow(first) + 7) % 7;
  return mk(y, m, 1 + shift + 7 * (n - 1));
}
function lastWeekday(y, m, wd) {
  const last = mk(y, m + 1, 0);
  return add(last, -((dow(last) - wd + 7) % 7));
}
function easter(y) {
  const a = y % 19, b = Math.floor(y / 100), c = y % 100;
  const d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3);
  const h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const month = Math.floor((h + l - 7 * m + 114) / 31);
  const day = ((h + l - 7 * m + 114) % 31) + 1;
  return mk(y, month, day);
}
const nextMon = (d) => add(d, (8 - dow(d)) % 7 || 7);

function build(country, y) {
  const H = []; // {name, actual, observed}
  const fixed = (name, m, d, rule) => {
    const a = mk(y, m, d);
    let o = a;
    if (rule === "us") { if (dow(a) === 6) o = add(a, -1); else if (dow(a) === 0) o = add(a, 1); }
    if (rule === "mon") { if (dow(a) === 6 || dow(a) === 0) o = nextMon(a); }
    H.push({ name, actual: iso(a), observed: iso(o) });
  };
  const var_ = (name, d) => H.push({ name, actual: iso(d), observed: iso(d) });
  const E = easter(y);
  if (country === "US") {
    fixed("New Year's Day", 1, 1, "us");
    var_("Martin Luther King Jr. Day", nthWeekday(y, 1, 1, 3));
    var_("Washington's Birthday", nthWeekday(y, 2, 1, 3));
    var_("Memorial Day", lastWeekday(y, 5, 1));
    if (y >= 2021) fixed("Juneteenth", 6, 19, "us");
    fixed("Independence Day", 7, 4, "us");
    var_("Labor Day", nthWeekday(y, 9, 1, 1));
    var_("Columbus Day", nthWeekday(y, 10, 1, 2));
    fixed("Veterans Day", 11, 11, "us");
    var_("Thanksgiving Day", nthWeekday(y, 11, 4, 4));
    fixed("Christmas Day", 12, 25, "us");
  } else if (country === "GB") {
    fixed("New Year's Day", 1, 1, "mon");
    var_("Good Friday", add(E, -2));
    var_("Easter Monday", add(E, 1));
    var_("Early May Bank Holiday", nthWeekday(y, 5, 1, 1));
    var_("Spring Bank Holiday", lastWeekday(y, 5, 1));
    var_("Summer Bank Holiday", lastWeekday(y, 8, 1));
    const taken = new Set();
    for (const [name, day] of [["Christmas Day", 25], ["Boxing Day", 26]]) {
      const a = mk(y, 12, day);
      let o = a;
      while (dow(o) === 0 || dow(o) === 6 || taken.has(iso(o))) o = add(o, 1);
      taken.add(iso(o));
      H.push({ name, actual: iso(a), observed: iso(o) });
    }
  } else if (country === "CA") {
    fixed("New Year's Day", 1, 1, "mon");
    var_("Good Friday", add(E, -2));
    const v = mk(y, 5, 24); var_("Victoria Day", add(v, -((dow(v) + 6) % 7)));
    fixed("Canada Day", 7, 1, "mon");
    var_("Labour Day", nthWeekday(y, 9, 1, 1));
    if (y >= 2021) fixed("National Day for Truth and Reconciliation", 9, 30, "mon");
    var_("Thanksgiving", nthWeekday(y, 10, 1, 2));
    fixed("Remembrance Day", 11, 11, "mon");
    fixed("Christmas Day", 12, 25, "mon");
    fixed("Boxing Day", 12, 26, "mon");
  } else if (country === "DE") {
    fixed("New Year's Day", 1, 1);
    var_("Good Friday", add(E, -2));
    var_("Easter Monday", add(E, 1));
    fixed("Labour Day", 5, 1);
    var_("Ascension Day", add(E, 39));
    var_("Whit Monday", add(E, 50));
    fixed("German Unity Day", 10, 3);
    fixed("Christmas Day", 12, 25);
    fixed("Second Day of Christmas", 12, 26);
  }
  return H.sort((a, b) => (a.observed < b.observed ? -1 : 1));
}

const COUNTRIES = { US: "United States (federal)", GB: "United Kingdom (England & Wales)", CA: "Canada (federal)", DE: "Germany (nationwide)" };
const cache = new Map();
function holidaySet(country, y) {
  const k = country + y;
  if (!cache.has(k)) cache.set(k, new Set(build(country, y).map((h) => h.observed)));
  return cache.get(k);
}
function parseDate(s) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s || "")) throw new Error("Dates must look like 2027-03-15");
  const [y, m, d] = s.split("-").map(Number);
  const dt = mk(y, m, d);
  if (iso(dt) !== s || y < 1970 || y > 2100) throw new Error("Invalid date or year outside 1970-2100");
  return dt;
}
function isBiz(country, d, weekend) {
  if (weekend.includes(dow(d))) return false;
  // a holiday observed on Jan 1 of next year can fall in this year (e.g. Dec 31): check both years
  const y = d.getUTCFullYear();
  const s = iso(d);
  return !(holidaySet(country, y).has(s) || holidaySet(country, y + 1).has(s) || holidaySet(country, y - 1).has(s));
}
function country_(p) {
  const c = (p.get("country") || "US").toUpperCase();
  if (!COUNTRIES[c]) throw new Error("country must be one of: " + Object.keys(COUNTRIES).join(", "));
  return c;
}
function weekend_(p) {
  const w = p.get("weekend") || "sat,sun";
  const map = { sun: 0, mon: 1, tue: 2, wed: 3, thu: 4, fri: 5, sat: 6 };
  const r = w.toLowerCase().split(",").map((x) => map[x.trim()]);
  if (w.toLowerCase() === "none") return [];
  if (r.some((x) => x === undefined)) throw new Error("weekend must be like sat,sun or fri,sat or none");
  return r;
}
function num(p, k, min, max, req = true, def) {
  const raw = p.get(k);
  if (raw === null || raw === "") { if (req) throw new Error(`Missing ${k}`); return def; }
  const v = Number(raw);
  if (!isFinite(v) || v < min || v > max) throw new Error(`${k} must be a number from ${min} to ${max}`);
  return v;
}

function amortization(p) {
  const principal = num(p, "principal", 1, 1e10);
  const rate = num(p, "rate", 0, 100); // annual percent
  const years = num(p, "years", 0.0834, 100);
  const extra = num(p, "extra", 0, 1e9, false, 0);
  const n = Math.round(years * 12), r = rate / 1200;
  const pay = r === 0 ? principal / n : (principal * r) / (1 - Math.pow(1 + r, -n));
  let bal = principal, tInt = 0, i = 0;
  const sched = [];
  while (bal > 0.005 && i < 1200) {
    i++;
    const interest = bal * r;
    let princ = Math.min(bal, pay - interest + extra);
    bal -= princ; tInt += interest;
    sched.push({ month: i, payment: +(princ + interest).toFixed(2), principal: +princ.toFixed(2), interest: +interest.toFixed(2), balance: +Math.max(bal, 0).toFixed(2) });
  }
  const full = p.get("schedule") === "full";
  return { monthly_payment: +pay.toFixed(2), months_to_payoff: sched.length, total_interest: +tInt.toFixed(2), total_paid: +(principal + tInt).toFixed(2), schedule: full ? sched : undefined, note: full ? undefined : "add &schedule=full for the month-by-month table" };
}

const DOCS = {
  name: "BizDays & Holidays API",
  endpoints: {
    "/holidays?country=US&year=2027": "Public holidays (actual and observed dates). Countries: " + Object.keys(COUNTRIES).join(", "),
    "/is-business-day?country=US&date=2027-07-05": "Is this date a business day?",
    "/add-business-days?country=US&date=2027-07-01&days=5": "Add (or subtract with a negative number) business days.",
    "/business-days-between?country=US&start=2027-01-01&end=2027-12-31": "Count business days from start up to and not including end.",
    "/amortization?principal=300000&rate=6.5&years=30&extra=0": "Loan payment, payoff time and total interest.",
  },
  options: "Optional on date endpoints: weekend=sat,sun (default), fri,sat, or none. Dates are YYYY-MM-DD.",
  note: "Holiday dates follow each country's standard rules; regional and one-off holidays are not included. Verify for legal or payroll use.",
};

export default {
  async fetch(req, env) {
    const H = { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*" };
    const out = (o, s = 200) => new Response(JSON.stringify(o, null, 2), { status: s, headers: H });
    if (req.method === "OPTIONS") return new Response(null, { headers: { ...H, "access-control-allow-methods": "GET", "access-control-allow-headers": "*" } });
    if (env && env.RAPIDAPI_PROXY_SECRET && req.headers.get("x-rapidapi-proxy-secret") !== env.RAPIDAPI_PROXY_SECRET) return out({ error: "Use this API through RapidAPI" }, 403);
    const u = new URL(req.url), p = u.searchParams;
    try {
      switch (u.pathname.replace(/\/+$/, "") || "/") {
        case "/": return out(DOCS);
        case "/holidays": {
          const c = country_(p), y = num(p, "year", 1970, 2100, false, new Date().getUTCFullYear());
          return out({ country: c, region: COUNTRIES[c], year: y, holidays: build(c, y) });
        }
        case "/is-business-day": {
          const c = country_(p), d = parseDate(p.get("date")), w = weekend_(p);
          const wk = w.includes(dow(d)), hol = !wk && !isBiz(c, d, w);
          const names = [];
          for (const yy of [d.getUTCFullYear() - 1, d.getUTCFullYear(), d.getUTCFullYear() + 1]) for (const h of build(c, yy)) if (h.observed === iso(d)) names.push(h.name);
          return out({ date: iso(d), country: c, is_business_day: !wk && !hol, is_weekend: wk, is_holiday: names.length > 0, holiday_names: names });
        }
        case "/add-business-days": {
          const c = country_(p), d0 = parseDate(p.get("date")), w = weekend_(p), n = num(p, "days", -10000, 10000);
          if (!Number.isInteger(n)) throw new Error("days must be a whole number");
          let d = d0, left = Math.abs(n), step = n < 0 ? -1 : 1;
          while (left > 0) { d = add(d, step); if (isBiz(c, d, w)) left--; }
          return out({ start: iso(d0), days: n, country: c, result: iso(d) });
        }
        case "/business-days-between": {
          const c = country_(p), a = parseDate(p.get("start")), b = parseDate(p.get("end")), w = weekend_(p);
          if (b < a) throw new Error("end must be on or after start");
          if ((b - a) / DAY > 36600) throw new Error("range too long (max 100 years)");
          let cnt = 0, tot = 0;
          for (let d = a; d < b; d = add(d, 1)) { tot++; if (isBiz(c, d, w)) cnt++; }
          return out({ start: iso(a), end: iso(b), country: c, calendar_days: tot, business_days: cnt, end_excluded: true });
        }
        case "/amortization": return out(amortization(p));
        default: return out({ error: "Not found", see: "/" }, 404);
      }
    } catch (e) { return out({ error: e.message }, 400); }
  },
};
