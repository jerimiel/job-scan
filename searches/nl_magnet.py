"""Netherlands source 1: Magnet.me engineering jobs, kept only if the employer is on the IND recognised-sponsor register."""
import re, time
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (job-search script for personal use)"}
BASE = "https://magnet.me"
SOURCE = "Magnet.me"
REGISTER_URL = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"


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


# ---------- IND register ----------
def load_register():
    h = get(REGISTER_URL)
    if not h:
        return []
    s = BeautifulSoup(h, "html.parser")
    rows = []
    table = s.find("table")
    if not table:
        return []
    for tr in table.find_all("tr")[1:]:
        c = [x.get_text(strip=True) for x in tr.find_all(["td", "th"])]
        if len(c) == 2:
            rows.append(c)
    return rows


LEGAL = (r"\b(b\.?v\.?|n\.?v\.?|bv|nv|se|gmbh|ltd|limited|holding|holdings|group|groep|nederland|netherlands|"
         r"the netherlands|europe|international|koninklijke|royal|services|personeel|personnel|employment)\b")


def norm(n):
    n = n.lower().replace('"', "").replace("&", " and ")
    n = re.sub(LEGAL, " ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return " ".join(n.split())


ALIAS = {"tno": "nederlandse organisatie voor toegepast", "klm": "koninklijke luchtvaart maatschappij",
         "gkn aerospace": "gkn fokker aerospace", "aae mechatronics": "aae advanced automated equipment",
         "nts eindhoven": "nts", "aalberts industries": "aalberts", "dsm firmenich": "dsm",
         "smurfit kappa benelux": "smurfit", "dnv gl": "dnv", "oci global": "oci",
         "damen shipyards": "damen", "evides waterbedrijf": "evides"}
GENERIC = {"van", "de", "het", "the", "gemeente", "royal", "koninklijke", "group", "nederland", "dutch",
           "international", "shared", "global", "technical", "energy", "smart", "a", "s", "en", "omgevingsdienst"}


def make_matcher(register):
    reg_norm = {}
    for name, _kvk in register:
        k = norm(name)
        if k:
            reg_norm.setdefault(k, []).append(name)
    keys = list(reg_norm)
    cache = {}

    def match(company):
        if company in cache:
            return cache[company]
        c = ALIAS.get(norm(company), norm(company))
        res = (None, "")
        if c:
            if c in reg_norm:
                res = (reg_norm[c][0], "confirmed")
            else:
                hit = next((k for k in keys if k.startswith(c + " ")), None)
                if hit:
                    res = (reg_norm[hit][0], "confirmed")
                else:
                    first = c.split()[0]
                    if first not in GENERIC and len(first) >= 4:
                        hit = next((k for k in keys if k.split()[0] == first), None)
                        if hit:
                            res = (reg_norm[hit][0], "probable - verify entity")
        cache[company] = res
        return res
    return match


# ---------- Magnet.me listings ----------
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
        ul = a.find_next("ul")
        tags = [li.get_text(" ", strip=True) for li in ul.find_all("li")] if ul else []
        exp = next((t for t in tags if "experience" in t), "")
        m = re.findall(r"\d+", exp)
        out.append({
            "org": texts[0] if texts else "", "title": title, "id": BASE + a["href"],
            "location": tags[0] if tags else "", "experience": exp,
            "exp_min": int(m[0]) if m else None,
            "education": next((t for t in tags if re.search(r"HBO|WO|MBO|bachelor|master", t, re.I)), ""),
            "salary": next((t for t in tags if "€" in t), ""),
        })
    return out


def scrape_listings(log, max_pages=400):
    """Returns (listings, complete). complete=False if a page failed part-way, so closures aren't trusted."""
    jobs, seen, last_new = [], set(), 20
    for page in range(1, max_pages + 1):
        h = get(f"{BASE}/en/jobs/engineering?page={page}")
        if not h:
            if page > 1 and last_new < 20:
                return jobs, True          # the previous page was the last (partial) one
            log(f"  Magnet.me page {page} could not be loaded - stopping here.")
            return jobs, False
        new = [j for j in parse_page(h) if j["id"] not in seen]
        if not new:
            return jobs, page > 1
        seen.update(j["id"] for j in new)
        jobs += new
        last_new = len(new)
        if page % 10 == 0:
            log(f"  Magnet.me: {page} pages read, {len(jobs)} listings")
        time.sleep(1.0)
    return jobs, True


# ---------- filters ----------
FIELD = re.compile(r"mechatron|mechanic|werktuig|control|regel|automat|plc|scada|robot|embedded|firmware|electr|elektr|"
                   r"instrument|process|proces|maintenance|onderhoud|reliability|asset|production|productie|manufactur|"
                   r"industrial|systems? engineer|test engineer|integration|commissioning|field service|service engineer|"
                   r"quality|graduate|trainee|traineeship|junior|starter|design engineer|hardware|energy|energie|power", re.I)
EXCLUDE = re.compile(r"\b(data engineer|data scientist|devops|cloud|ict\b|operator|productiemedewerker|medewerker|machine learning|software developer|frontend|backend|senior|lead|principal|manager|head|director|architect|sales|account|buyer|finance|hr\b|"
                     r"civil|bouw|construction|bim|infra|wegen|calculator|tekenaar|werkvoorbereider|monteur|"
                     r"stage|internship|intern\b|afstudeer|bijbaan|leerling)", re.I)
NL_WORDS = re.compile(r"\b(de|het|een|en|van|voor|met|jij|je|wij|bij|ons|werkzaamheden|functie|ervaring|kennis)\b", re.I)
EN_WORDS = re.compile(r"\b(the|and|you|your|we|our|with|for|experience|knowledge|role)\b", re.I)
DUTCH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native)[^.]{0,40}\bdutch\b|"
                       r"dutch[^.]{0,30}(required|mandatory|is a must|must)|nederlandse taal|beheersing van de nederlandse|"
                       r"nederlands(e)? (in woord en geschrift|vloeiend)|vloeiend nederlands", re.I)
CORE = re.compile(r"mechatron|control|regel|automat|plc|scada|robot|embedded|firmware|instrument|process|proces|"
                  r"maintenance|onderhoud|reliability|commissioning|manufactur|production|productie|trainee|graduate", re.I)


def check_detail(url):
    h = get(url)
    if not h:
        return {"ad_language": "?", "lang_required": "?", "fit": 0}
    s = BeautifulSoup(h, "html.parser")
    for t in s(["script", "style", "nav", "footer", "header"]):
        t.decompose()
    text = " ".join(s.stripped_strings)
    nl, en = len(NL_WORDS.findall(text)), len(EN_WORDS.findall(text))
    lang = "Dutch" if nl > en * 1.2 else "English"
    return {"ad_language": lang,
            "lang_required": "yes" if (DUTCH_REQ.search(text) or lang == "Dutch") else "not stated",
            "fit": len(set(m.lower()[:6] for m in CORE.findall(text)))}


def run(known, log):
    """known: {id: stored job} for this search. Returns (rows, complete)."""
    log("Loading the IND recognised-sponsor register...")
    register = load_register()
    if not register:
        log("  Could not load the IND register - skipping Magnet.me this run.")
        return [], False
    log(f"  {len(register):,} recognised sponsors")
    match = make_matcher(register)

    log("Reading Magnet.me engineering jobs...")
    listings, complete = scrape_listings(log)
    log(f"  {len(listings):,} listings read")

    rows = []
    for j in listings:
        sponsor, how = match(j["org"])
        if not sponsor or (j["exp_min"] is not None and j["exp_min"] > 1):
            continue
        if EXCLUDE.search(j["title"]) or not FIELD.search(j["title"]):
            continue
        j.pop("exp_min", None)
        j.update({"sponsor": how, "sponsor_entity": sponsor, "source": SOURCE, "posted": ""})
        rows.append(j)

    fresh = [j for j in rows if j["id"] not in known]
    log(f"  {len(rows)} relevant roles at sponsors; opening {len(fresh)} new job ads (known ones reused)")
    for i, j in enumerate(rows):
        k = known.get(j["id"])
        if k and k.get("ad_language") not in (None, "", "?"):
            j.update({key: k[key] for key in ("ad_language", "lang_required", "fit")})
        else:
            j.update(check_detail(j["id"]))
            time.sleep(0.7)
        if (i + 1) % 50 == 0:
            log(f"  checked {i + 1}/{len(rows)}")
    return rows, complete
