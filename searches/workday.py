"""Shared helper: careers sites hosted on Workday, filtered to one country. Used by country searches."""
import html, re, time
import requests
from bs4 import BeautifulSoup

FIELD = re.compile(r"mechatron|mechanic|control|automat|plc|scada|robot|embedded|firmware|electr|instrument|process|"
                   r"maintenance|reliability|asset|production|manufactur|industrial|system|test|integration|validation|"
                   r"commissioning|field service|service engineer|support engineer|quality|graduate|trainee|junior|"
                   r"starter|design engineer|hardware|equipment|power|energy|engineer|technician", re.I)
EXCLUDE = re.compile(r"\b(devops|cloud|frontend|front-end|backend|back-end|full.?stack|web|data scientist|data engineer|ai infrastructure|it support|erfahren|experienced|senior|snr|sr\.?|staff|experienced|supervisor|reporting|consolidation|lead|principal|manager|"
                     r"head|director|architect|expert|sales|account|buyer|finance|legal|hr|recruit|marketing|intern|"
                     r"internship|co-?op|placement|graduation|stage|thesis|working student|phd|ii|iii|iv)\b", re.I)
JUNIOR = re.compile(r"\b(junior|graduate|grad|starter|trainee|entry|associate|young professional|engineer i)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s*\d{1,2})?\s*(?:\+\s*)?years?", re.I)
CORE = re.compile(r"mechatron|control|automat|plc|scada|robot|embedded|firmware|instrument|process|maintenance|"
                  r"reliability|commissioning|validation|manufactur|production|trainee|graduate", re.I)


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


def country_facet(facets, country, exclude=()):
    """Pick the Workday filter for one country. Prefers a 'country' facet; otherwise all matching location values."""
    found = {}

    def walk(fs):
        for f in fs:
            for v in f.get("values", []):
                if "values" in v:
                    walk([v])
                    continue
                desc = str(v.get("descriptor", ""))
                if country.lower() in desc.lower() and not any(x.lower() in desc.lower() for x in exclude):
                    found.setdefault(f["facetParameter"], []).append(v["id"])
    walk(facets)
    if not found:
        return {}
    pref = [k for k in found if "country" in k.lower()]
    k = pref[0] if pref else max(found, key=lambda k: len(found[k]))
    return {k: found[k]}


def run_company(company, tenant, wd, site, country, known, log, exclude_locations=(), lang_req=None):
    """Returns (rows, complete). lang_req: optional regex for a local-language requirement."""
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    base = f"{host}/wday/cxs/{tenant}/{site}"
    source = f"{company} careers site"
    first = _post(f"{base}/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
    if not first:
        log(f"  {company}: careers site unreachable - skipped")
        return [], False
    facet = country_facet(first.get("facets", []), country, exclude_locations)
    if not facet:
        log(f"  {company}: no {country} roles listed")
        return [], True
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
        url = f"{host}/{site}{p['externalPath']}"
        k = known.get(url)
        if k:
            rows.append({key: k.get(key, "") for key in ("id", "title", "org", "location", "experience", "education",
                                                         "salary", "ad_language", "lang_required", "fit", "sponsor",
                                                         "sponsor_entity", "source")})
            rows[-1]["posted"] = p.get("postedOn", "")
            continue
        det = _get(f"{base}{p['externalPath']}")
        time.sleep(0.4)
        if not det:
            complete = False
            continue
        info = det.get("jobPostingInfo", {})
        loc = info.get("location", p.get("locationsText", ""))
        if any(x.lower() in loc.lower() for x in exclude_locations):
            continue
        text = BeautifulSoup(html.unescape(info.get("jobDescription", "")), "html.parser").get_text(" ")
        yrs = [int(m.group(1)) for m in YEARS.finditer(text) if int(m.group(1)) < 30]
        yrs = min(yrs) if yrs else None
        if yrs is not None and yrs > 2 and not JUNIOR.search(title):
            continue
        rows.append({
            "id": url, "title": title, "org": company, "location": loc,
            "experience": (f"min {yrs} yrs mentioned" if yrs is not None
                           else ("junior/graduate title" if JUNIOR.search(title) else "not stated")),
            "education": "", "salary": "", "ad_language": "English",
            "lang_required": "yes" if (lang_req and lang_req.search(text)) else "not stated",
            "fit": len(set(m.lower()[:6] for m in CORE.findall(text + " " + title))),
            "sponsor": "", "sponsor_entity": "", "source": source, "posted": p.get("postedOn", ""),
        })
    log(f"  {company}: {len(postings)} {country} postings, {len(rows)} relevant")
    return rows, complete
