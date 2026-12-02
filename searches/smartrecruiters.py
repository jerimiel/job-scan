"""Shared helper: careers sites hosted on SmartRecruiters (public postings API). Used by country searches."""
import html, re, time
import requests
from bs4 import BeautifulSoup

API = "https://api.smartrecruiters.com/v1/companies"
ENTRY_LEVELS = {"entry_level", "internship_excluded", "associate", "not_applicable"}

FIELD = re.compile(r"mechatron|mechanic|control|automat|plc|scada|robot|embedded|firmware|electr|instrument|process|"
                   r"maintenance|reliability|production|manufactur|industrial|system|test|integration|commissioning|"
                   r"service|quality|graduate|trainee|junior|hardware|application|engineer|ingenieur", re.I)
EXCLUDE = re.compile(r"\b(devops|cloud|frontend|front-end|backend|back-end|full.?stack|web|data scientist|data engineer|ai infrastructure|it support|erfahren|experienced|senior|snr|sr\.?|lead|principal|staff|manager|head|director|architect|expert|sales|"
                     r"vertrieb|account|buyer|einkauf|finance|legal|hr|recruit|marketing|intern|internship|"
                     r"praktikum|praktikant|werkstudent|working student|thesis|abschlussarbeit|bachelorarbeit|"
                     r"masterarbeit|phd|doktorand|teamleit|leiter|apprentice|ausbildung)\b", re.I)
CORE = re.compile(r"mechatron|control|regelungs|automat|plc|sps|scada|robot|embedded|firmware|instrument|process|"
                  r"prozess|maintenance|instandhalt|reliability|commissioning|inbetriebnahme|manufactur|production|"
                  r"fertigung|trainee|graduate", re.I)


def _get(url, params=None):
    for i in range(3):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def run_company(company_id, company_name, country, local_language, lang_req_regex, known, log):
    """country: ISO code ('de'). Returns (rows, complete)."""
    postings, off, complete = [], 0, True
    while True:
        d = _get(f"{API}/{company_id}/postings", {"country": country, "limit": 100, "offset": off})
        if d is None:
            complete = False
            break
        postings += d.get("content", [])
        off += 100
        if off >= d.get("totalFound", 0) or not d.get("content"):
            break
        time.sleep(0.4)
    source = f"{company_name} careers site"
    rows = []
    for p in postings:
        title = p.get("name", "")
        lvl = (p.get("experienceLevel") or {}).get("id", "")
        if EXCLUDE.search(title) or not FIELD.search(title):
            continue
        if lvl and lvl not in ENTRY_LEVELS:
            continue
        if (p.get("typeOfEmployment") or {}).get("id") in ("intern", "internship"):
            continue
        ad_lang = (p.get("language") or {}).get("label", "")
        url = f"https://jobs.smartrecruiters.com/{company_id}/{p['id']}"
        k = known.get(url)
        if k and k.get("ad_language"):
            rows.append({key: k.get(key, "") for key in ("id", "title", "org", "location", "experience", "education",
                                                         "salary", "ad_language", "lang_required", "fit", "sponsor",
                                                         "sponsor_entity", "source", "posted", "bucket")})
            continue
        req, fit = ("yes" if ad_lang != "English" else "not stated"), 0
        det = _get(f"{API}/{company_id}/postings/{p['id']}")
        time.sleep(0.3)
        if det:
            secs = (det.get("jobAd") or {}).get("sections") or {}
            text = " ".join(BeautifulSoup(html.unescape((secs.get(s) or {}).get("text", "")), "html.parser").get_text(" ")
                            for s in ("jobDescription", "qualifications"))
            if ad_lang == "English" and lang_req_regex.search(text):
                req = "yes"
            fit = len(set(m.lower()[:6] for m in CORE.findall(text + " " + title)))
            url = det.get("postingUrl") or url
        else:
            complete = False
        rows.append({
            "id": url, "title": title, "org": company_name,
            "location": (p.get("location") or {}).get("city", ""),
            "experience": (p.get("experienceLevel") or {}).get("label", "not stated"),
            "education": "", "salary": "", "ad_language": ad_lang or "?", "lang_required": req, "fit": fit,
            "sponsor": "Blue Card eligible employer" if country == "de" else "", "sponsor_entity": "",
            "source": source, "posted": (p.get("releasedDate") or "")[:10],
        })
    log(f"  {company_name}: {len(postings)} postings in {country.upper()}, {len(rows)} relevant entry-level")
    return rows, complete
