"""Workday careers-site scraper: Netherlands, Finland and Canada roles at big employers, filtered to entry-level engineering roles."""
import csv, re, sys, time, html
import requests
from bs4 import BeautifulSoup

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 else None  # optional: run a subset, e.g. "KONE"
TENANTS = [  # (company, tenant, site, countries)
    ("ASML", "asml", "ASMLEXT1", ["Netherlands"]),
    ("Philips", "philips", "jobs-and-careers", ["Netherlands", "Canada"]),
    ("NXP", "nxp", "careers", ["Netherlands"]),
    ("Shell", "shell", "shellcareers", ["Netherlands", "Canada"]),
    ("Signify", "lighting", "jobs-and-careers", ["Netherlands", "Canada"]),
    ("Vanderlande", "vanderlande", "careers", ["Netherlands", "Canada"]),
    ("Stedin", "stedin", "werkenbijstedin", ["Netherlands"]),
    ("KONE", "kone", "Careers", ["Netherlands", "Finland", "Canada"]),  # Kone B.V. is on the IND register
    # Canadian employers (pipelines/energy, simulation, manufacturing)
    ("Enbridge", "enbridge", "enbridge_careers", ["Canada"]),
    ("TC Energy", "tcenergy", "CAREER_SITE_TC", ["Canada"]),
    ("CAE", "cae", "career", ["Canada"]),
    ("Magna", "magna", "Magna", ["Canada"]),
]
# Finland has no sponsor register: any employer can file the work permit. What decides it is the salary
# (Migri 2026: EUR 3,937/month gross for the specialist permit, EUR 1,600/month for an employed person).
FI_NOTE = "Finland: no sponsor register; check salary vs Migri threshold"
# Canada: an employer must get an LMIA (or use the Global Talent Stream). Check the employer on ESDC's
# positive-LMIA employers list (open.canada.ca) - a past approval, not a promise for this role.
CA_NOTE = "Canada: needs LMIA; check employer on ESDC positive-LMIA list"

FIELD = re.compile(r"mechatron|mechanic|control|automat|plc|scada|robot|embedded|firmware|electr|instrument|process|"
                   r"maintenance|reliability|asset|production|manufactur|industrial|system|test|integration|"
                   r"commissioning|field service|service engineer|support engineer|quality|graduate|trainee|junior|"
                   r"starter|design engineer|hardware|equipment|power|energy|engineer", re.I)
EXCLUDE = re.compile(r"\b(senior|snr|sr\.?|experienced|supervisor|reporting|consolidation|lead|principal|staff|manager|head|director|architect|expert|sales|account|"
                     r"buyer|finance|legal|hr|recruit|marketing|intern|internship|graduation|stage|afstudeer|"
                     r"working student|phd|harjoittelija|kesätyö|accountmanager|monteur|asentaja|"
                     r"operator|mechanic|electrician|apprentice|co-?op|student|instructor|administrator)\b", re.I)
JUNIOR = re.compile(r"\b(junior|graduate|starter|trainee|entry|associate|young professional)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s*\d{1,2})?\s*(?:\+\s*)?years?", re.I)
NL_WORDS = re.compile(r"\b(de|het|een|en|van|voor|met|jij|je|wij|bij|ons|functie|ervaring|kennis)\b", re.I)
FI_WORDS = re.compile(r"\b(ja|on|sinä|sinulla|meillä|työ|kokemus|tehtävä|osaaminen|haemme|olet)\b", re.I)
FR_WORDS = re.compile(r"\b(le|la|les|des|et|vous|nous|pour|avec|une|du|poste|expérience)\b", re.I)
FRENCH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native|command of)[^.]{0,40}\bfrench\b|french[^.]{0,30}(required|mandatory|is a must|must|essential)|bilingual|bilingue|maîtrise du français", re.I)
EN_WORDS = re.compile(r"\b(the|and|you|your|we|our|with|for|experience|knowledge|role)\b", re.I)
DUTCH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native|command of)[^.]{0,40}\bdutch\b|"
                       r"dutch[^.]{0,30}(required|mandatory|is a must|must|essential)|nederlandse taal|vloeiend nederlands|"
                       r"nederlands(e)? (in woord en geschrift|vloeiend)", re.I)
FINNISH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native|command of)[^.]{0,40}\bfinnish\b|"
                         r"finnish[^.]{0,30}(required|mandatory|is a must|must|essential)|suomen kiel|sujuva suomi", re.I)
CORE = re.compile(r"mechatron|control|automat|plc|scada|robot|embedded|firmware|instrument|process|maintenance|"
                  r"reliability|commissioning|manufactur|production|trainee|graduate", re.I)

def post(url, body):
    for i in range(3):
        try:
            r = requests.post(url, json=body, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None

def get(url):
    for i in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"Accept": "application/json"})
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None

def country_facet(facets, country="Netherlands"):
    out = {}
    def walk(fs):
        for f in fs:
            for v in f.get("values", []):
                if "values" in v:
                    walk([v])
                elif country in str(v.get("descriptor")):
                    out.setdefault(f["facetParameter"], []).append(v["id"])
    walk(facets)
    if not out:
        return {}
    exact = {}
    def walk_exact(fs):
        for f in fs:
            for v in f.get("values", []):
                if "values" in v:
                    walk_exact([v])
                elif str(v.get("descriptor")).strip() == country:
                    exact.setdefault(f["facetParameter"], []).append(v["id"])
    walk_exact(facets)
    if exact:
        k = next(iter(exact))
        return {k: exact[k]}
    k = max(out, key=lambda k: len(out[k]))  # one facet parameter, all its values for this country
    return {k: out[k]}

def min_years(text):
    yrs = [int(m.group(1)) for m in YEARS.finditer(text) if int(m.group(1)) < 30]
    return min(yrs) if yrs else None

def scrape():
    rows = []
    for company, t, site, countries in TENANTS:
        if ONLY and company not in ONLY:
            continue
        base = f"https://{t}.wd3.myworkdayjobs.com/wday/cxs/{t}/{site}"
        first = post(f"{base}/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
        if not first:
            print(company, "unreachable", flush=True)
            continue
        for country in countries:
            fi = country == "Finland"
            ca = country == "Canada"
            facet = country_facet(first.get("facets", []), country)
            postings, off, total = [], 0, None
            while True:
                d = post(f"{base}/jobs", {"appliedFacets": facet, "limit": 20, "offset": off, "searchText": ""})
                if not d or not d.get("jobPostings"):
                    break
                if total is None:
                    total = d.get("total", 0)  # Workday only reports the total on the first page
                postings += d["jobPostings"]
                off += 20
                if off >= total or off >= 2000:
                    break
                time.sleep(0.5)
            kept = 0
            for p in postings:
                title = p.get("title", "")
                if EXCLUDE.search(title) or not FIELD.search(title):
                    continue
                det = get(f"{base}{p['externalPath']}")
                time.sleep(0.4)
                if not det:
                    continue
                info = det.get("jobPostingInfo", {})
                text = BeautifulSoup(html.unescape(info.get("jobDescription", "")), "html.parser").get_text(" ")
                loc = info.get("location", p.get("locationsText", ""))
                local_names = ("Finland", "Suomi") if fi else (("Canada",) if ca else ("Netherlands", "Nederland"))
                if not facet and not any(n in loc for n in local_names):
                    continue
                yrs = min_years(text)
                if yrs is not None and yrs > 2 and not JUNIOR.search(title):
                    continue
                en = len(EN_WORDS.findall(text))
                if ca:
                    lang = "French" if len(FR_WORDS.findall(text)) > en * 1.2 else "English"
                    req = "yes" if (FRENCH_REQ.search(text) or lang == "French") else "not stated"
                elif fi:
                    lang = "Finnish" if len(FI_WORDS.findall(text)) > en * 1.2 else "English"
                    req = "yes" if (FINNISH_REQ.search(text) or lang == "Finnish") else "not stated"
                else:
                    lang = "Dutch" if len(NL_WORDS.findall(text)) > en * 1.2 else "English"
                    req = "yes" if (DUTCH_REQ.search(text) or lang == "Dutch") else "not stated"
                rows.append({
                    "fit_score": len(set(m.lower()[:6] for m in CORE.findall(text + " " + title))),
                    "company": company, "title": title, "location": loc, "country": country,
                    "experience": f"min {yrs} yrs mentioned" if yrs is not None else ("junior/graduate title" if JUNIOR.search(title) else "not stated"),
                    "education": "", "salary": "",
                    "language": lang,
                    "dutch_required": req,  # local-language requirement (Dutch, Finnish or French)
                    "sponsor_match": "n/a (Finland)" if fi else ("check LMIA list" if ca else "confirmed"),
                    "sponsor_entity": FI_NOTE if fi else (CA_NOTE if ca else company + " (IND register)"),
                    "posted": p.get("postedOn", ""),
                    "url": info.get("externalUrl") or f"https://{t}.wd3.myworkdayjobs.com/{site}{p['externalPath']}",
                    "source": "Company site (Workday)",
                })
                kept += 1
            print(f"{company} [{country}]: {len(postings)} postings, kept {kept}", flush=True)
    return rows

if __name__ == "__main__":
    rows = scrape()
    cols = ["fit_score", "company", "title", "location", "country", "experience", "education", "salary", "language",
            "dutch_required", "sponsor_match", "sponsor_entity", "posted", "url", "source"]
    with open(f"{OUT}/workday_matches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("total kept:", len(rows))
