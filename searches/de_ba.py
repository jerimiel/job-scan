"""Germany source 1: Bundesagentur fuer Arbeit job board (the national job board - most German employers post here)."""
import base64, re, time
import requests

API = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service"
HDR = {"X-API-Key": "jobboerse-jobsuche", "User-Agent": "Mozilla/5.0 (job-search script for personal use)"}
SOURCE = "German job board (Arbeitsagentur)"

# English job titles are a strong signal that the ad itself is in English.
QUERIES = [
    "Mechatronics Engineer", "Automation Engineer", "Control Engineer", "Controls Engineer", "Process Engineer",
    "Embedded Systems Engineer", "Embedded Engineer", "Robotics Engineer", "Field Service Engineer",
    "Service Engineer", "Commissioning Engineer", "Maintenance Engineer", "Reliability Engineer",
    "Test Engineer", "Hardware Engineer", "Electrical Engineer", "Mechanical Engineer", "Systems Engineer",
    "Manufacturing Engineer", "Production Engineer", "Junior Engineer", "Graduate Engineer",
    "Application Engineer", "Firmware Engineer", "Instrumentation Engineer",
]
TRAINEE_QUERIES = ["Graduate Program Engineering", "Trainee Engineering", "Trainee Technik"]

FIELD = re.compile(r"mechatron|mechanic|control|automat|plc|scada|robot|embedded|firmware|electr|instrument|process|"
                   r"maintenance|reliability|production|manufactur|industrial|system|test|integration|commissioning|"
                   r"service|quality|graduate|trainee|junior|hardware|application|engineer|ingenieur", re.I)
EXCLUDE = re.compile(r"\b(cyber\w*|\w*security|it[- ]\w+|it\b|network|netzwerk|consultant|berater|pre-?sales|(?<!robotics )(?<!embedded )software engineer|bauingenieur\w*|bau\w*berwach\w*|tiefbau|hochbau|machine learning|ml engineer|ai engineer|data scientist|software (qa|test)\w*|qa engineer|solution engineer|sales engineer|ii|iii|iv|devops|cloud|frontend|front-end|backend|back-end|full.?stack|web|data scientist|data engineer|ai infrastructure|it support|erfahren|experienced|senior|snr|sr\.?|lead|principal|staff|manager|head|director|architect|expert|sales|"
                     r"vertrieb|account|buyer|einkauf|finance|legal|hr|recruit|marketing|intern|internship|"
                     r"praktikum|praktikant|werkstudent|working student|thesis|abschlussarbeit|bachelorarbeit|"
                     r"masterarbeit|phd|doktorand|teamleit|leiter|gruppenleit)\b", re.I)
JUNIOR = re.compile(r"\b(junior|graduate|absolvent|berufseinsteiger|einsteiger|trainee|entry|young professional)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s*\d{1,2}|bis\s*\d{1,2})?\s*(?:\+\s*)?(?:years?|jahre?n?)", re.I)
DE_WORDS = re.compile(r"\b(der|die|das|und|mit|für|wir|sie|ihre|unsere|eine|einen|bei|von|zu|im|auf)\b", re.I)
EN_WORDS = re.compile(r"\b(the|and|you|your|we|our|with|for|experience|knowledge|role)\b", re.I)
GERMAN_REQ = re.compile(r"(fluent|proficien|good|very good|excellent|strong|native|business|professional|working|"
                        r"command of)[^.]{0,40}\bgerman\b|\bgerman\b[^.]{0,40}(required|mandatory|is a must|must|"
                        r"essential|c1|b2|fluent|level)|deutschkenntniss|deutsch(e)? (in wort und schrift|fließend|"
                        r"verhandlungssicher)|(fließend|verhandlungssicher|sehr gut)[^.]{0,20}deutsch|\bdeutsch\b[^.]{0,15}"
                        r"\b(c1|b2|muttersprach)", re.I)
CORE = re.compile(r"mechatron|control|regelungs|automat|plc|sps|scada|robot|embedded|firmware|instrument|process|"
                  r"prozess|maintenance|instandhalt|reliability|commissioning|inbetriebnahme|manufactur|production|"
                  r"fertigung|trainee|graduate", re.I)
BLUE_CARD_MIN = 45934  # 2026 threshold for shortage occupations / recent graduates (gross EUR per year)


def _get(url, params=None):
    for i in range(3):
        try:
            r = requests.get(url, params=params, headers=HDR, timeout=30)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def _search(query, log, angebotsart=1, pages=3):
    out, ok = [], True
    for page in range(1, pages + 1):
        d = _get(f"{API}/pc/v6/jobs", {"was": query, "angebotsart": angebotsart, "page": page, "size": 100,
                                       "veroeffentlichtseit": 60, "zeitarbeit": "false", "pav": "false"})
        if d is None:
            ok = False
            break
        items = d.get("ergebnisliste") or []
        out += items
        if len(items) < 100:
            break
        time.sleep(0.4)
    return out, ok


def salary_text(j):
    lo, hi = j.get("gehaltsspanneVon"), j.get("gehaltsspanneBis")
    if not lo and not hi:
        return "", "not stated"
    per = {"JAHRESGEHALT": "/yr", "MONATSGEHALT": "/mo", "STUNDENLOHN": "/hr"}.get(j.get("verguetungsangabe"), "")
    txt = f"€{int(lo or hi):,}" + (f"-{int(hi):,}" if hi and lo and hi != lo else "") + per
    annual = (lo or hi) * (12 if per == "/mo" else 1) if per in ("/yr", "/mo") else None
    if annual is None:
        return txt, "not stated"
    return txt, "meets threshold" if annual >= BLUE_CARD_MIN else "below threshold"


def run(known, log):
    log("Searching the German job board (Arbeitsagentur)...")
    hits, complete = {}, True
    for q in QUERIES:
        items, ok = _search(q, log)
        complete &= ok
        for j in items:
            hits.setdefault(j["referenznummer"], j)
    for q in TRAINEE_QUERIES:
        items, ok = _search(q, log, angebotsart=34, pages=1)
        complete &= ok
        for j in items:
            hits.setdefault(j["referenznummer"], j)
    log(f"  {len(hits):,} ads found across {len(QUERIES) + len(TRAINEE_QUERIES)} searches")

    cand = [j for j in hits.values()
            if not EXCLUDE.search(j.get("stellenangebotsTitel", "")) and FIELD.search(j.get("stellenangebotsTitel", ""))
            and not j.get("istArbeitnehmerUeberlassung")]
    url_of = lambda j: f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{j['referenznummer']}"
    fresh = [j for j in cand if url_of(j) not in known]
    log(f"  {len(cand)} relevant titles; opening {len(fresh)} new ads (known ones reused)")

    rows = []
    for i, j in enumerate(cand):
        url = url_of(j)
        loc = ", ".join(sorted({(l.get("adresse") or {}).get("ort", "").split(",")[0] for l in j.get("stellenlokationen", [])
                                if (l.get("adresse") or {}).get("ort")}))[:80]
        sal, bc = salary_text(j)
        k = known.get(url)
        if k and k.get("ad_language") not in (None, "", "?"):
            rows.append({key: k.get(key, "") for key in ("id", "title", "org", "location", "experience", "education",
                                                         "ad_language", "lang_required", "fit", "sponsor",
                                                         "sponsor_entity", "source", "posted")})
            rows[-1].update({"salary": sal, "extra": {"blue_card_pay": bc}})
            continue
        refb64 = base64.b64encode(j["referenznummer"].encode()).decode()
        det = _get(f"{API}/pc/v4/jobdetails/{refb64}")
        time.sleep(0.3)
        if not det:
            complete = False
            continue
        text = det.get("stellenangebotsBeschreibung") or ""
        title = j.get("stellenangebotsTitel", "")
        yrs = [int(m.group(1)) for m in YEARS.finditer(text) if int(m.group(1)) < 30]
        yrs = min(yrs) if yrs else None
        if yrs is not None and yrs > 2 and not JUNIOR.search(title):
            continue
        de, en = len(DE_WORDS.findall(text)), len(EN_WORDS.findall(text))
        lang = "German" if de > en * 1.2 else "English"
        rows.append({
            "id": url, "title": title, "org": j.get("firma", ""), "location": loc,
            "experience": (f"min {yrs} yrs mentioned" if yrs is not None
                           else ("junior/graduate title" if JUNIOR.search(title) else "not stated")),
            "education": "", "salary": sal, "ad_language": lang,
            "lang_required": "yes" if (lang == "German" or GERMAN_REQ.search(text)) else "not stated",
            "fit": len(set(m.lower()[:6] for m in CORE.findall(text + " " + title))),
            "sponsor": "Blue Card eligible employer", "sponsor_entity": "",
            "source": SOURCE, "posted": j.get("datumErsteVeroeffentlichung", ""),
            "extra": {"blue_card_pay": bc},
        })
        if (i + 1) % 100 == 0:
            log(f"  checked {i + 1}/{len(cand)}")
    return rows, complete
