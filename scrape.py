"""NL sponsored-job scraper: magnet.me engineering jobs x IND recognised-sponsor register."""
import csv, re, sys, time, json
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (job-search script for personal use)"}
BASE = "https://magnet.me"
OUT = sys.argv[1] if len(sys.argv) > 1 else "."

def get(url):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.status_code == 200:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3 * (i + 1))
    return None

# ---------- 1. IND register ----------
def load_register():
    h = get("https://ind.nl/en/public-register-recognised-sponsors/public-register-work")
    s = BeautifulSoup(h, "html.parser")
    rows = []
    for tr in s.find("table").find_all("tr")[1:]:
        c = [x.get_text(strip=True) for x in tr.find_all(["td", "th"])]
        if len(c) == 2:
            rows.append(c)
    return rows

LEGAL = r"\b(b\.?v\.?|n\.?v\.?|bv|nv|se|gmbh|ltd|limited|holding|holdings|group|groep|nederland|netherlands|the netherlands|europe|international|koninklijke|royal|services|personeel|personnel|employment)\b"
def norm(n):
    n = n.lower().replace('"', "").replace("&", " and ")
    n = re.sub(LEGAL, " ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return " ".join(n.split())

# ---------- 2. magnet.me engineering jobs ----------
def parse_page(h):
    s = BeautifulSoup(h, "html.parser")
    out = []
    for a in s.select('a[href^="/en/opportunity/"]'):
        title = a.get_text(strip=True)
        if not title:
            continue
        p = a
        for _ in range(8):
            p = p.parent
            if p.find("img"):
                break
        texts = list(p.stripped_strings)
        company = texts[0] if texts else ""
        tags = [li.get_text(" ", strip=True) for li in a.find_next("ul").find_all("li")] if a.find_next("ul") else []
        exp = next((t for t in tags if "experience" in t), "")
        m = re.findall(r"\d+", exp)
        out.append({
            "company": company, "title": title, "url": BASE + a["href"],
            "location": tags[0] if tags else "", "experience": exp,
            "exp_min": int(m[0]) if m else None, "exp_max": int(m[1]) if len(m) > 1 else (int(m[0]) if m else None),
            "education": next((t for t in tags if re.search(r"HBO|WO|MBO|bachelor|master", t, re.I)), ""),
            "salary": next((t for t in tags if "€" in t), ""),
        })
    return out

def scrape_jobs(max_pages=400):
    jobs, seen = [], set()
    for page in range(1, max_pages + 1):
        h = get(f"{BASE}/en/jobs/engineering?page={page}")
        if not h:
            break
        items = parse_page(h)
        new = [j for j in items if j["url"] not in seen]
        if not new:
            break
        for j in new:
            seen.add(j["url"])
        jobs += new
        print(f"page {page}: +{len(new)} (total {len(jobs)})", flush=True)
        time.sleep(1.0)
    return jobs

# ---------- 3. relevance filters ----------
FIELD = re.compile(r"mechatron|mechanic|werktuig|control|regel|automat|plc|scada|robot|embedded|firmware|electr|elektr|"
                   r"instrument|process|proces|maintenance|onderhoud|reliability|asset|production|productie|manufactur|"
                   r"industrial|systems? engineer|test engineer|integration|commissioning|field service|service engineer|"
                   r"quality|graduate|trainee|traineeship|junior|starter|design engineer|hardware|energy|energie|power", re.I)
EXCLUDE = re.compile(r"\b(senior|lead|principal|manager|head|director|architect|sales|account|buyer|finance|hr\b|"
                     r"civil|bouw|construction|bim|infra|wegen|calculator|tekenaar|werkvoorbereider|monteur|"
                     r"stage|internship|intern\b|afstudeer|bijbaan|leerling)", re.I)
DUTCH = re.compile(r"\b(medewerker|technicus|monteur|onderhoud|regeltechn|engineer[a-z]* (en|of)\b|ervaren|"
                   r"elektrotechn|werktuigbouw|bedrijfs|ontwikkelaar|ontwerper|specialist (in|voor)|voor|met|bij|van|de|het|en)\b", re.I)

def main():
    reg = load_register()
    print("register:", len(reg))
    reg_norm = {}
    for name, kvk in reg:
        k = norm(name)
        if k:
            reg_norm.setdefault(k, []).append(name)

    ALIAS = {"tno": "nederlandse organisatie voor toegepast", "klm": "koninklijke luchtvaart maatschappij",
             "gkn aerospace": "gkn fokker aerospace", "aae mechatronics": "aae advanced automated equipment",
             "nts eindhoven": "nts", "aalberts industries": "aalberts", "dsm firmenich": "dsm",
             "smurfit kappa benelux": "smurfit", "dnv gl": "dnv", "oci global": "oci",
             "damen shipyards": "damen", "evides waterbedrijf": "evides"}
    GENERIC = {"van", "de", "het", "the", "gemeente", "royal", "koninklijke", "group", "nederland", "dutch",
               "international", "shared", "global", "technical", "energy", "smart", "a", "s", "en", "omgevingsdienst"}
    regkeys = list(reg_norm)

    def match(company):
        c = norm(company)
        c = ALIAS.get(c, c)
        if not c:
            return None, ""
        if c in reg_norm:
            return reg_norm[c][0], "confirmed"
        for k in regkeys:
            if k.startswith(c + " ") or k.startswith(c):
                if k.startswith(c + " ") or k == c:
                    return reg_norm[k][0], "confirmed"
        first = c.split()[0]
        if first not in GENERIC and len(first) >= 4:
            for k in regkeys:
                if k.split()[0] == first:
                    return reg_norm[k][0], "probable - verify entity"
        return None, ""

    import os
    if os.environ.get("REUSE") and os.path.exists(f"{OUT}/magnet_raw.json"):
        jobs = json.load(open(f"{OUT}/magnet_raw.json"))
    else:
        jobs = scrape_jobs()
        json.dump(jobs, open(f"{OUT}/magnet_raw.json", "w"))
    cache, rows = {}, []
    for j in jobs:
        co = j["company"]
        if co not in cache:
            cache[co] = match(co)
        sponsor, how = cache[co]
        if not sponsor:
            continue
        if j["exp_min"] is not None and j["exp_min"] > 1:
            continue
        if EXCLUDE.search(j["title"]) or not FIELD.search(j["title"]):
            continue
        j["sponsor_entity"], j["sponsor_match"] = sponsor, how
        rows.append(j)
    print("checking descriptions:", len(rows), flush=True)
    for j in rows:
        j.update(check_detail(j["url"]))
        time.sleep(0.7)
    rows.sort(key=lambda j: (j["language"] != "English", -j["fit_score"]))
    cols = ["fit_score", "company", "title", "location", "experience", "education", "salary", "language",
            "dutch_required", "sponsor_match", "sponsor_entity", "url"]
    with open(f"{OUT}/NL_matches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"jobs scraped: {len(jobs)} | sponsor companies matched: {sum(1 for v in cache.values() if v[0])} / {len(cache)} | shortlisted: {len(rows)}")

NL_WORDS = re.compile(r"\b(de|het|een|en|van|voor|met|jij|je|wij|bij|ons|werkzaamheden|functie|ervaring|kennis)\b", re.I)
EN_WORDS = re.compile(r"\b(the|and|you|your|we|our|with|for|experience|knowledge|role)\b", re.I)
DUTCH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native)[^.]{0,40}\bdutch\b|dutch[^.]{0,30}(required|mandatory|is a must|must)|"
                       r"nederlandse taal|beheersing van de nederlandse|nederlands(e)? (in woord en geschrift|vloeiend)|vloeiend nederlands", re.I)
CORE = re.compile(r"mechatron|control|regel|automat|plc|scada|robot|embedded|firmware|instrument|process|proces|"
                  r"maintenance|onderhoud|reliability|commissioning|manufactur|production|productie|trainee|graduate", re.I)

def check_detail(url):
    h = get(url)
    if not h:
        return {"language": "?", "dutch_required": "?", "fit_score": 0}
    s = BeautifulSoup(h, "html.parser")
    for t in s(["script", "style", "nav", "footer", "header"]):
        t.decompose()
    text = " ".join(s.stripped_strings)
    nl, en = len(NL_WORDS.findall(text)), len(EN_WORDS.findall(text))
    lang = "Dutch" if nl > en * 1.2 else "English"
    req = "yes" if DUTCH_REQ.search(text) or lang == "Dutch" else "not stated"
    score = len(set(m.lower()[:6] for m in CORE.findall(text)))
    return {"language": lang, "dutch_required": req, "fit_score": score}

if __name__ == "__main__":
    main()
