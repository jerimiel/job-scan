"""Netherlands source 2: company careers sites hosted on Workday (all IND recognised sponsors)."""
import html, re, time
import requests
from bs4 import BeautifulSoup

TENANTS = [  # (company, tenant, site)
    ("ASML", "asml", "ASMLEXT1"),
    ("Philips", "philips", "jobs-and-careers"),
    ("NXP", "nxp", "careers"),
    ("Shell", "shell", "shellcareers"),
    ("Signify", "lighting", "jobs-and-careers"),
    ("Vanderlande", "vanderlande", "careers"),
    ("Stedin", "stedin", "werkenbijstedin"),
]

FIELD = re.compile(r"mechatron|mechanic|control|automat|plc|scada|robot|embedded|firmware|electr|instrument|process|"
                   r"maintenance|reliability|asset|production|manufactur|industrial|system|test|integration|"
                   r"commissioning|field service|service engineer|support engineer|quality|graduate|trainee|junior|"
                   r"starter|design engineer|hardware|equipment|power|energy|engineer", re.I)
EXCLUDE = re.compile(r"\b(senior|snr|sr\.?|experienced|supervisor|reporting|consolidation|lead|principal|staff|manager|"
                     r"head|director|architect|expert|sales|account|buyer|finance|legal|hr|recruit|marketing|intern|"
                     r"internship|graduation|stage|afstudeer|working student|phd)\b", re.I)
JUNIOR = re.compile(r"\b(junior|graduate|starter|trainee|entry|associate|young professional)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s*\d{1,2})?\s*(?:\+\s*)?years?", re.I)
NL_WORDS = re.compile(r"\b(de|het|een|en|van|voor|met|jij|je|wij|bij|ons|functie|ervaring|kennis)\b", re.I)
EN_WORDS = re.compile(r"\b(the|and|you|your|we|our|with|for|experience|knowledge|role)\b", re.I)
DUTCH_REQ = re.compile(r"(fluent|proficien|good|excellent|strong|native|command of)[^.]{0,40}\bdutch\b|"
                       r"dutch[^.]{0,30}(required|mandatory|is a must|must|essential)|nederlandse taal|vloeiend nederlands|"
                       r"nederlands(e)? (in woord en geschrift|vloeiend)", re.I)
CORE = re.compile(r"mechatron|control|automat|plc|scada|robot|embedded|firmware|instrument|process|maintenance|"
                  r"reliability|commissioning|manufactur|production|trainee|graduate", re.I)


def source_name(company):
    return f"{company} careers site"


def _post(url, body):
    for i in range(3):
        try:
            r = requests.post(url, json=body, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def _get(url):
    for i in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"Accept": "application/json"})
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def _nl_facet(facets):
    out = {}

    def walk(fs):
        for f in fs:
            for v in f.get("values", []):
                if "values" in v:
                    walk([v])
                elif "Netherlands" in str(v.get("descriptor")):
                    out.setdefault(f["facetParameter"], []).append(v["id"])
    walk(facets)
    if not out:
        return {}
    k = max(out, key=lambda k: len(out[k]))
    return {k: out[k]}


def _min_years(text):
    yrs = [int(m.group(1)) for m in YEARS.finditer(text) if int(m.group(1)) < 30]
    return min(yrs) if yrs else None


def run_tenant(company, t, site, known, log):
    """Returns (rows, complete) for one company."""
    base = f"https://{t}.wd3.myworkdayjobs.com/wday/cxs/{t}/{site}"
    first = _post(f"{base}/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
    if not first:
        log(f"  {company}: careers site unreachable - skipped")
        return [], False
    facet = _nl_facet(first.get("facets", []))
    postings, off, complete, total = [], 0, True, 0
    while True:
        d = _post(f"{base}/jobs", {"appliedFacets": facet, "limit": 20, "offset": off, "searchText": ""})
        if d is None:
            complete = False
            break
        if not d.get("jobPostings"):
            break
        postings += d["jobPostings"]
        total = d.get("total") or total   # Workday only reports the total on the first page
        off += 20
        if off >= total:
            break
        time.sleep(0.5)

    rows = []
    for p in postings:
        title = p.get("title", "")
        if EXCLUDE.search(title) or not FIELD.search(title):
            continue
        url = f"https://{t}.wd3.myworkdayjobs.com/{site}{p['externalPath']}"
        k = known.get(url)
        if k:  # already assessed in an earlier run - reuse, no need to open the ad again
            rows.append({key: k.get(key, "") for key in ("id", "title", "org", "location", "experience", "education",
                                                         "salary", "ad_language", "lang_required", "fit", "sponsor",
                                                         "sponsor_entity", "source", "posted")})
            rows[-1]["posted"] = p.get("postedOn", "")
            continue
        det = _get(f"{base}{p['externalPath']}")
        time.sleep(0.4)
        if not det:
            complete = False
            continue
        info = det.get("jobPostingInfo", {})
        text = BeautifulSoup(html.unescape(info.get("jobDescription", "")), "html.parser").get_text(" ")
        loc = info.get("location", p.get("locationsText", ""))
        if not facet and "Netherlands" not in loc and "Nederland" not in loc:
            continue
        yrs = _min_years(text)
        if yrs is not None and yrs > 2 and not JUNIOR.search(title):
            continue
        nl, en = len(NL_WORDS.findall(text)), len(EN_WORDS.findall(text))
        lang = "Dutch" if nl > en * 1.2 else "English"
        rows.append({
            "id": url, "title": title, "org": company, "location": loc,
            "experience": (f"min {yrs} yrs mentioned" if yrs is not None
                           else ("junior/graduate title" if JUNIOR.search(title) else "not stated")),
            "education": "", "salary": "",
            "ad_language": lang,
            "lang_required": "yes" if (DUTCH_REQ.search(text) or lang == "Dutch") else "not stated",
            "fit": len(set(m.lower()[:6] for m in CORE.findall(text + " " + title))),
            "sponsor": "confirmed", "sponsor_entity": f"{company} (IND register)",
            "source": source_name(company), "posted": p.get("postedOn", ""),
        })
    log(f"  {company}: {len(postings)} Netherlands postings, {len(rows)} relevant")
    return rows, complete


def run(known, log):
    """Returns (rows, list of sources that completed)."""
    log("Reading company careers sites...")
    rows, ok = [], []
    for company, t, site in TENANTS:
        r, complete = run_tenant(company, t, site, known, log)
        rows += r
        if complete:
            ok.append(source_name(company))
    return rows, ok
