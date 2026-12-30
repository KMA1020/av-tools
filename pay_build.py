"""Builds the /pay/ section from U.S. Bureau of Labor Statistics OEWS data (public domain).
Runs inside the publish job. If anything fails it logs the reason and leaves the rest of the site alone."""
import io, os, re, sys, zipfile, html, urllib.request, traceback, datetime

BASE = "https://kma1020.github.io/av-tools/"
ROOT = os.path.dirname(os.path.abspath(__file__))
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); LOG.append(s); print(s)

UA = {"User-Agent": "Mozilla/5.0 (compatible; AVToolsDataBuild/1.0)"}
def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=120).read()

def get_sheet(kind):
    """kind = 'nat' or 'st'. Tries the newest years first."""
    for yy in ("25", "24"):
        url = f"https://www.bls.gov/oes/special-requests/oesm{yy}{kind}.zip"
        try:
            z = zipfile.ZipFile(io.BytesIO(fetch(url)))
            names = [n for n in z.namelist() if n.lower().endswith(".xlsx") and "dl" in n.lower()] or [n for n in z.namelist() if n.lower().endswith(".xlsx")]
            if not names: log("zip had no xlsx:", z.namelist()); continue
            log("downloaded", url, "->", names[0])
            return yy, z.read(names[0])
        except Exception as e:
            log("download failed", url, repr(e)[:160])
    return None, None

def rows_of(xlsx_bytes):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    it = ws.iter_rows(values_only=True)
    head = [str(h).strip().upper() if h is not None else "" for h in next(it)]
    for r in it:
        yield dict(zip(head, r))

def val(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    s = str(v).strip().replace(",", "")
    if s == "#": return "+"
    try: return float(s)
    except: return None

def usd(v, dec=0, cap=None):
    if v == "+": return (f"${cap:,.0f}+" if cap else "n/a")
    if v is None: return "n/a"
    return f"${v:,.{dec}f}"

def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")

def build():
    yy, nat = get_sheet("nat")
    if not nat: raise RuntimeError("national file not available")
    year = "20" + yy
    occ, major = {}, {}
    for r in rows_of(nat):
        g = str(r.get("O_GROUP", "")).lower()
        code, title = str(r.get("OCC_CODE", "")), str(r.get("OCC_TITLE", ""))
        if g == "major": major[code[:2]] = title
        if g == "detailed":
            occ[code] = {"code": code, "title": title, "emp": val(r.get("TOT_EMP")),
                         "hmean": val(r.get("H_MEAN")), "amean": val(r.get("A_MEAN")),
                         "h": [val(r.get(k)) for k in ("H_PCT10", "H_PCT25", "H_MEDIAN", "H_PCT75", "H_PCT90")],
                         "a": [val(r.get(k)) for k in ("A_PCT10", "A_PCT25", "A_MEDIAN", "A_PCT75", "A_PCT90")]}
    log("occupations read:", len(occ), "major groups:", len(major))
    if len(occ) < 300: raise RuntimeError("too few occupations parsed")
    states = {}
    try:
        _, st = get_sheet("st")
        if st:
            for r in rows_of(st):
                if str(r.get("O_GROUP", "")).lower() != "detailed": continue
                if str(r.get("AREA_TYPE", "")).strip() not in ("2", "2.0"): continue
                c = str(r.get("OCC_CODE", ""))
                states.setdefault(c, []).append((str(r.get("AREA_TITLE", "")), val(r.get("A_MEAN")), val(r.get("A_MEDIAN")), val(r.get("TOT_EMP"))))
            log("state rows for occupations:", len(states))
    except Exception as e:
        log("state data skipped:", repr(e)[:200])

    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    css = re.search(r"<style>(.*?)</style>", idx, re.S).group(1)
    css += ".tbl{width:100%;border-collapse:collapse}.tbl td,.tbl th{border-bottom:1px solid #e4e7eb;padding:8px;text-align:left}.tbl th{background:#f0f3f7}"
    ad = lambda key, w, h, cond: ("<div class='ad'><script>if(%s){document.write('<scr'+'ipt>atOptions={\"key\":\"%s\",\"format\":\"iframe\",\"height\":%d,\"width\":%d,\"params\":{}};<\\/scr'+'ipt><scr'+'ipt data-cfasync=\"false\" src=\"https://bauval.org/22/%s\"><\\/scr'+'ipt>');}</script></div>" % (cond, key, h, w, key))
    AD_TOP = ad("e0ce3d8a7da0021d4cab5fb09ba13e1c", 728, 90, "window.innerWidth>=768") + ad("d5dfec21430038ebb23ef5c5865513ce", 320, 50, "window.innerWidth<768")
    AD_MID = ad("2d2daf34bbc7bebd7d3396ad64266c0a", 300, 250, "true")

    def page(path, title, desc, body, ads=True):
        depth = path.count("/"); root = "../" * depth
        h = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{BASE + path.replace('index.html','')}">
<style>{css}</style></head><body><header><a href="{root}index.html">Autonomous Ventures Tools</a>
<nav><a href="{root}money/">Money</a><a href="{root}text/">Text and data</a><a href="{root}dates/">Dates</a><a href="{root}pay/">Pay data</a></nav></header><main>{AD_TOP if ads else ''}{body}</main>
<footer class="small">Wage figures are from the U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics (OEWS), May {year}. They are estimates for the whole United States and vary by employer, experience, region and industry. This is not career, financial or legal advice. This site shows ads. <a href="{root}privacy/">Privacy</a></footer></body></html>"""
        p = os.path.join(ROOT, path); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(h)

    slugs, used = {}, set()
    for code, o in sorted(occ.items(), key=lambda x: x[1]["title"]):
        s = slugify(o["title"]) or code
        if s in used: s = f"{s}-{code.replace('-', '')}"
        used.add(s); slugs[code] = s

    urls = []
    for code, o in occ.items():
        if not isinstance(o["a"][2], float) and not isinstance(o["amean"], float): continue
        T = o["title"]; s = slugs[code]
        a_med = o["a"][2] if isinstance(o["a"][2], float) else o["amean"]
        h_med = o["h"][2] if isinstance(o["h"][2], float) else o["hmean"]
        para = (f"According to the U.S. Bureau of Labor Statistics, the median annual wage for {T.lower()} in the United States is {usd(a_med)}, which is about {usd(h_med, 2)} an hour (May {year}). "
                f"The average (mean) is {usd(o['amean'])} a year." +
                (f" The middle half of workers earn between {usd(o['a'][1], 0, 239200)} and {usd(o['a'][3], 0, 239200)} a year." if o['a'][1] and o['a'][3] else "") +
                (f" About {o['emp']:,.0f} people work in this occupation." if isinstance(o["emp"], float) else ""))
        names = ["Lowest 10% earn up to", "25th percentile", "Median (middle)", "75th percentile", "Top 10% earn at least"]
        tr = "".join(f"<tr><td>{names[i]}</td><td>{usd(o['h'][i], 2, 115)}</td><td>{usd(o['a'][i], 0, 239200)}</td></tr>" for i in range(5))
        body = f"<h1>{html.escape(T)} Salary and Hourly Pay</h1><p>{html.escape(para)}</p>"
        body += AD_MID
        body += f"<div class='card'><h2>Pay by percentile</h2><table class='tbl'><tr><th>Level</th><th>Hourly</th><th>Annual</th></tr>{tr}</table><p class='small'>Percentiles show the spread: half of workers earn less than the median and half earn more.</p></div>"
        if code in states:
            top = sorted([x for x in states[code] if isinstance(x[1], float)], key=lambda x: -x[1])[:10]
            if top:
                rows = "".join(f"<tr><td>{html.escape(a)}</td><td>{usd(m)}</td><td>{usd(md)}</td><td>{(f'{e:,.0f}' if isinstance(e, float) else 'n/a')}</td></tr>" for a, m, md, e in top)
                body += f"<div class='card'><h2>Highest-paying states for {html.escape(T.lower())}</h2><table class='tbl'><tr><th>State</th><th>Annual mean</th><th>Annual median</th><th>Jobs</th></tr>{rows}</table></div>"
        sib = [c for c in occ if c[:2] == code[:2] and c != code][:6]
        body += "<div class='card'><h2>Related occupations</h2><ul class='list'>" + "".join(f"<li><a href='../{slugs[c]}/'>{html.escape(occ[c]['title'])}</a></li>" for c in sib) + "</ul></div>"
        body += "<div class='card'><h2>Handy calculators</h2><ul class='list'><li><a href='../../money/hourly-to-salary-calculator/'>Hourly to salary calculator</a></li><li><a href='../../money/percentage-change-calculator/'>Percentage change calculator</a></li><li><a href='../../money/savings-goal-calculator/'>Savings goal calculator</a></li></ul></div>"
        page(f"pay/{s}/index.html", f"{T} Salary: Hourly and Annual Pay ({year} BLS Data)", f"How much does a {T.lower()} make? Median pay is {usd(a_med)} a year ({usd(h_med, 2)} an hour), with percentiles and top-paying states. U.S. BLS data, May {year}.", body)
        urls.append(f"{BASE}pay/{s}/")

    groups = {}
    for code, o in occ.items():
        if f"{BASE}pay/{slugs[code]}/" in urls: groups.setdefault(code[:2], []).append(o)
    lst = ""
    for g in sorted(groups):
        lst += f"<h2>{html.escape(major.get(g, 'Other occupations'))}</h2><ul class='list occ'>" + "".join(f"<li><a href='{slugs[o['code']]}/'>{html.escape(o['title'])}</a></li>" for o in sorted(groups[g], key=lambda x: x['title'])) + "</ul>"
    body = (f"<h1>How Much Does a Job Pay? Salary Data for {len(urls)} Occupations</h1><p>Median and average pay, hourly and annual, for about {len(urls)} U.S. occupations, from the Bureau of Labor Statistics (May {year}). Search or browse by group.</p>"
            "<input id='q' placeholder='Search occupations, for example nurse or electrician' oninput=\"var v=this.value.toLowerCase();document.querySelectorAll('ul.occ li').forEach(function(l){l.style.display=l.textContent.toLowerCase().indexOf(v)<0?'none':''})\">" + lst)
    page("pay/index.html", f"Salary by Occupation: Hourly and Annual Pay for {len(urls)} Jobs (BLS {year})", f"Median and average pay for {len(urls)} U.S. occupations from the Bureau of Labor Statistics, May {year}.", body, ads=False)
    urls.insert(0, BASE + "pay/")

    sm = os.path.join(ROOT, "sitemap.xml"); s = open(sm).read()
    s = s.replace("</urlset>", "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"); open(sm, "w").write(s)
    ip = os.path.join(ROOT, "index.html"); t = open(ip, encoding="utf-8").read()
    t = t.replace("</div></main>", f"<a href=\"pay/\"><b>Salary by Occupation</b><span>{len(urls)-1} jobs, BLS data</span></a></div></main>", 1)
    open(ip, "w", encoding="utf-8").write(t)
    log("BUILD OK:", len(urls) - 1, "occupation pages, data year", year)

if __name__ == "__main__":
    try:
        build()
    except Exception:
        log("BUILD FAILED:", traceback.format_exc()[-900:])
    open(os.path.join(ROOT, "pay_build_log.txt"), "w").write(datetime.datetime.utcnow().isoformat() + "Z\n" + "\n".join(LOG) + "\n")
    sys.exit(0)
