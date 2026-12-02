"""Search: graduate-trainee and entry-level engineering jobs in Nigeria, with pay where the ad gives it.

Sources: Jobberman (largest board; its own experience filter and salary range on every card),
MyJobMag (structured data with salary, experience and deadline), HotNigerianJobs (feed of the latest ~450 ads),
plus Shell and Diageo careers sites.
"""
import html as htmlmod, json, re, time, urllib.parse
from bs4 import BeautifulSoup
from searches import phd_common as pc, workday

LABEL = "Nigeria - graduate & entry-level engineering"
KIND = "jobs"
LOCAL_LANGUAGE = None
BUCKETS = ["Graduate trainee programme", "Entry-level (0-2 yrs)", "Experience not stated"]
BUCKET_HELP = {
    "Graduate trainee programme": "Graduate / management trainee schemes and graduate-entry roles",
    "Entry-level (0-2 yrs)": "Asks for 2 years or less, or the board marks it entry-level",
    "Experience not stated": "No experience level given - open the ad to check",
}
EXTRA_COLUMNS = ["pay_per_month", "deadline", "glassdoor_link"]
DEFAULT_BUCKETS = BUCKETS[:2]

FIELD = re.compile(r"mechatron|mechanic|electr|instrument|control|automat|plc|scada|robot|embedded|process|production|"
                   r"manufactur|maintenance|reliability|plant|operations engineer|project engineer|field engineer|"
                   r"service engineer|commissioning|power|energy|solar|hvac|oil|gas|petroleum|chemical|quality|"
                   r"graduate trainee|management trainee|engineering trainee|technical trainee|trainee engineer|"
                   r"graduate engineer|engineering graduate|\bget\b|\bengineer\b", re.I)
EXCLUDE = re.compile(r"\b(senior|snr|sr\.?|lead|principal|manager|head|director|chief|supervisor|coordinator|"
                     r"sales|marketing|business development|account|finance|audit|hr|recruit|legal|admin|"
                     r"android|ios|mobile|biomedical|diffuser|civil|structural|quantity surveyor|architect|site engineer|software|developer|devops|data analyst|"
                     r"frontend|front-end|backend|back-end|full.?stack|low.?code|web|cloud|cyber|"
                     r"intern|internship|siwes|nysc|it support|driver|mechanic|technician|artisan|welder|electrician|"
                     r"operator|operative|teacher|lecturer|nurse|doctor|pharmac\w*|painter|surveying|surveyor|bank|"
                     r"warehouse|information technology|corporate|human resources|spare parts|travel|financ\w*|"
                     r"network|cabling|ict|broadcast|customer|procurement|logistics|hospitality)\b", re.I)
ENG_TEXT = re.compile(r"engineer|engineering|mechanical|electrical|mechatron|electronic|automation|instrumentation|"
                      r"production|manufactur|plant|maintenance", re.I)
TRAINEE = re.compile(r"graduate trainee|management trainee|engineering trainee|technical trainee|trainee engineer|"
                     r"engineer trainee|early careers?|"
                     r"graduate engineer|engineering graduate|graduate (programme|program|scheme|intake|recruitment)|"
                     r"\bGET\b|young graduates?|fresh graduates?|entry[- ]level graduate", re.I)
YEARS = re.compile(r"(?:minimum of|at least|min\.?|over|not less than)?\s*(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s*\d{1,2})?\s*"
                   r"(?:\+\s*)?years?(?:'|’)?\s*(?:of\s+)?(?:post[- ]?(?:nysc|graduation|qualification)\s+)?"
                   r"(?:relevant\s+|work(?:ing)?\s+|cognate\s+|hands[- ]on\s+|proven\s+|practical\s+|industry\s+)*experience",
                   re.I)
CORE = re.compile(r"mechatron|control|automat|plc|scada|robot|embedded|instrument|process|maintenance|reliability|"
                  r"commissioning|manufactur|production|power|graduate|trainee", re.I)


def glassdoor(org):
    return ("https://www.glassdoor.com/Search/results.htm?keyword=" + urllib.parse.quote_plus(org)) if org else ""


def monthly(lo, hi, unit="MONTH"):
    if not lo and not hi:
        return ""
    f = {"YEAR": 1 / 12, "WEEK": 52 / 12, "DAY": 22, "HOUR": 176}.get((unit or "MONTH").upper(), 1)
    lo, hi = (lo or hi) * f, (hi or lo) * f
    return f"₦{int(lo):,}" + (f" – ₦{int(hi):,}" if int(hi) != int(lo) else "")


def min_years(text):
    yrs = [int(m.group(1)) for m in YEARS.finditer(text or "") if int(m.group(1)) < 30]
    return min(yrs) if yrs else None


def engineering_enough(title, text):
    """Generic titles like 'Graduate Trainee' only count if the ad itself is about engineering."""
    if re.search(r"engineer|mechanical|electrical|mechatron|electronic|automation|instrument|production|"
                 r"maintenance|control|process|plant|manufactur|technical", title, re.I):
        return True
    return bool(ENG_TEXT.search(text or ""))


def bucket_for(title, text, yrs, board_level=""):
    if TRAINEE.search(title) or board_level == "graduate-trainee":
        return BUCKETS[0]
    if board_level in ("entry-level", "no-experience") or (yrs is not None and yrs <= 2):
        return BUCKETS[1]
    return BUCKETS[2]


def _row(url, title, org, loc, src, bucket, pay="", deadline="", exp="", posted="", text=""):
    return {"id": url, "title": title, "org": org, "location": loc, "experience": exp, "education": "",
            "salary": pay, "ad_language": "English", "lang_required": "", "sponsor": "", "sponsor_entity": "",
            "fit": len(set(m.lower()[:6] for m in CORE.findall(title + " " + text))),
            "source": src, "posted": posted, "bucket": bucket,
            "extra": {"pay_per_month": pay or "not stated", "deadline": deadline, "glassdoor_link": glassdoor(org)}}


# ---------------- Jobberman ----------------
JB = "https://www.jobberman.com/jobs"
JB_CATEGORIES = ["engineering-technology", "energy-utilities", "manufacturing-production", "oil-gas-mining"]
JB_LEVELS = ["graduate-trainee", "entry-level", "no-experience"]


def jobberman(known, log):
    src = "Jobberman"
    found, complete = {}, True
    for cat in JB_CATEGORIES:
        for lvl in JB_LEVELS:
            for page in range(1, 11):
                h = pc.get(f"{JB}/{cat}", params={"experience": lvl, "page": page})
                if not h:
                    if page == 1:
                        log(f"  Jobberman {cat}: not available")
                    break
                s = BeautifulSoup(h, "html.parser")
                links = []
                for a in s.find_all("a", href=True):
                    if "jobberman.com/listings/" not in a["href"] or a["href"] in found:
                        continue
                    card = a
                    for _ in range(6):
                        card = card.parent
                        if len(card.get_text(strip=True)) > 120:
                            break
                    parts = [p for p in card.get_text(" | ", strip=True).split(" | ") if p not in ("FEATURED", "New")]
                    found[a["href"]] = (lvl, parts)
                    links.append(a["href"])
                if not links:
                    break
                time.sleep(0.6)
    rows = []
    for url, (lvl, parts) in found.items():
        title = parts[0] if parts else ""
        if EXCLUDE.search(title) or not FIELD.search(title):
            continue
        org = parts[1] if len(parts) > 1 else ""
        loc = parts[2] if len(parts) > 2 else ""
        pay = ""
        if "NGN" in parts:
            i = parts.index("NGN")
            m = re.findall(r"[\d,]+", parts[i + 1] if i + 1 < len(parts) else "")
            nums = [int(x.replace(",", "")) for x in m if x.replace(",", "").isdigit()]
            if nums:
                pay = monthly(nums[0], nums[-1])
        blurb = next((p for p in parts if len(p) > 80), "")
        if not engineering_enough(title, blurb):
            continue
        yrs = min_years(blurb)
        if yrs is not None and yrs > 2 and lvl != "graduate-trainee":
            continue
        label = {"graduate-trainee": "graduate trainee (board)", "entry-level": "entry level (board)",
                 "no-experience": "no experience needed (board)"}[lvl]
        rows.append(_row(url, title, org, loc, src, bucket_for(title, blurb, yrs, lvl), pay, "", label, "", blurb))
    log(f"  Jobberman: {len(found)} entry-level/graduate ads in engineering categories, {len(rows)} relevant")
    return rows, complete


# ---------------- MyJobMag ----------------
MJ = "https://www.myjobmag.com"
MJ_FIELDS = ["engineering", "graduate-jobs", "oil-and-gas-energy", "manufacturing-production"]


def myjobmag(known, log):
    src = "MyJobMag"
    links, complete = {}, True
    for fld in MJ_FIELDS:
        for page in range(1, 9):
            u = f"{MJ}/jobs-by-field/{fld}" + (f"/{page}" if page > 1 else "")
            h = pc.get(u)
            if not h:
                break
            s = BeautifulSoup(h, "html.parser")
            new = 0
            for a in s.find_all("a", href=True):
                hr = a["href"]
                if hr.startswith("/job/") and MJ + hr not in links:
                    t = a.get_text(" ", strip=True)
                    if t:
                        links[MJ + hr] = t
                        new += 1
            if not new:
                break
            time.sleep(0.6)
    cand = {u: t for u, t in links.items()
            if not EXCLUDE.search(t.split(" at ")[0]) and FIELD.search(t.split(" at ")[0])}
    log(f"  MyJobMag: {len(links)} ads, opening {sum(1 for u in cand if u not in known)} new relevant ones")
    rows = []
    for url, t in cand.items():
        k = known.get(url)
        if k:
            r = pc.from_known(k)
            rows.append(r)
            continue
        h = pc.get(url)
        time.sleep(0.5)
        if not h:
            complete = False
            continue
        s = BeautifulSoup(h, "html.parser")
        ld = {}
        for sc in s.find_all("script", type="application/ld+json"):
            try:
                d = json.loads(sc.string or "")
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                ld = d
                break
        title = ld.get("title") or t.split(" at ")[0]
        org = ((ld.get("hiringOrganization") or {}).get("name")) or (t.split(" at ", 1)[1] if " at " in t else "")
        text = pc.html_text(htmlmod.unescape(ld.get("description") or "")) or pc.html_text(h)
        if EXCLUDE.search(title) or not engineering_enough(title, text):
            continue
        months = ((ld.get("experienceRequirements") or {}).get("monthsOfExperience"))
        yrs = round(months / 12) if isinstance(months, (int, float)) else min_years(text)
        if yrs is not None and yrs > 2 and not TRAINEE.search(title):
            continue
        sal = (ld.get("baseSalary") or {}).get("value") or {}
        pay = monthly(sal.get("minValue"), sal.get("maxValue"), sal.get("unitText")) if isinstance(sal, dict) else ""
        loc = ""
        jl = ld.get("jobLocation")
        jl = jl[0] if isinstance(jl, list) and jl else jl
        if isinstance(jl, dict):
            ad = jl.get("address") or {}
            loc = ad.get("addressLocality") or ad.get("addressRegion") or "" if isinstance(ad, dict) else ""
        exp = f"{yrs} yrs" if yrs is not None else "not stated"
        rows.append(_row(url, title, org, loc, src, bucket_for(title, text, yrs), pay,
                         (ld.get("validThrough") or "")[:10], exp, (ld.get("datePosted") or "")[:10], text))
    return rows, complete


# ---------------- HotNigerianJobs (feed) ----------------
def hotnigerianjobs(known, log):
    src = "HotNigerianJobs"
    x = pc.get("https://www.hotnigerianjobs.com/feed/")
    if not x:
        log("  HotNigerianJobs: feed unreachable")
        return [], False
    items = re.findall(r"<item>(.*?)</item>", x, re.S)
    rows = []
    for it in items:
        full = htmlmod.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<title>(.*?)</title>", it, re.S) or [None, ""])[1])).strip()
        url = (re.search(r"<link>(.*?)</link>", it, re.S) or [None, ""])[1].strip()
        desc = pc.html_text(htmlmod.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<description>(.*?)</description>", it, re.S) or [None, ""])[1])))
        title, org = (full.rsplit(" at ", 1) + [""])[:2]
        if EXCLUDE.search(title) or not FIELD.search(title):
            continue
        if not re.search(r"engineer|technolog|science|B\.?Sc|B\.?Eng|HND|degree", desc, re.I):
            continue
        if not org or not engineering_enough(title, desc) or re.search(r"recruitment|openings|positions\)", title, re.I):
            continue
        yrs = min_years(desc)
        if yrs is not None and yrs > 2 and not TRAINEE.search(title):
            continue
        loc = (re.search(r"located in ([A-Z][\w\s,]+?)(?:\.|\s+Interested|$)", desc) or [None, ""])[1].strip()[:40]
        pay = ""
        m = re.search(r"(?:salary|remuneration)[^.]{0,30}?(?:N|₦|NGN)\s?([\d,]{5,})", desc, re.I)
        if m:
            pay = monthly(int(m.group(1).replace(",", "")), None)
        pub = (re.search(r"<pubDate>(.*?)</pubDate>", it) or [None, ""])[1][5:16]
        rows.append(_row(url, title.strip(), org.strip(), loc, src, bucket_for(title, desc, yrs), pay, "",
                         f"{yrs} yrs" if yrs is not None else "not stated", pub, desc))
    log(f"  HotNigerianJobs: {len(items)} latest ads, {len(rows)} relevant")
    # the feed only holds the newest ~450 ads, so older ones dropping out doesn't mean they closed
    return rows, False


# ---------------- big employers' careers sites ----------------
COMPANIES = [("Shell", "shell", "wd3", "shellcareers"), ("Diageo (Guinness Nigeria)", "diageo", "wd3", "Diageo_Careers")]


def companies(known, log):
    rows, ok = [], []
    for name, t, wd, site in COMPANIES:
        r, complete = workday.run_company(name, t, wd, site, "Nigeria", known, log)
        for j in r:
            exp = j.get("experience", "")
            yrs = int(re.search(r"\d+", exp).group(0)) if re.search(r"min \d+", exp) else None
            j.update({"bucket": bucket_for(j["title"], "", yrs), "salary": "",
                      "extra": {"pay_per_month": "not stated", "deadline": "", "glassdoor_link": glassdoor(name)}})
        rows += r
        if complete:
            ok.append(f"{name} careers site")
    return rows, ok


# ---------------- Chevron (careers site, Nigeria) ----------------
def chevron(known, log):
    src = "Chevron careers site"
    h = pc.get("https://careers.chevron.com/search-jobs/Nigeria")
    if not h:
        log("  Chevron: unreachable")
        return [], False
    rows = []
    links = {}
    for a in BeautifulSoup(h, "html.parser").find_all("a", href=re.compile(r"/job/nigeria/")):
        u = a["href"] if a["href"].startswith("http") else "https://careers.chevron.com" + a["href"]
        links.setdefault(u, a.get_text(" ", strip=True).replace(" Nigeria", "").strip())
    for url, title in links.items():
        if EXCLUDE.search(title) or not FIELD.search(title):
            continue
        rows.append(_row(url, title, "Chevron Nigeria", "Nigeria", src, bucket_for(title, "", None), "", "",
                         "not stated", "", ""))
    log(f"  Chevron: {len(links)} Nigeria postings, {len(rows)} relevant")
    return rows, True


# ---------------- Glassdoor (Nigeria) ----------------
GD_QUERIES = ["graduate engineer", "graduate trainee", "mechanical engineer", "electrical engineer",
              "automation engineer", "maintenance engineer", "process engineer", "instrumentation engineer",
              "production engineer", "mechatronics engineer"]


def glassdoor_ng(known, log):
    from searches import glassdoor
    log("Glassdoor (Nigeria)...")
    cards, complete = glassdoor.search("Nigeria", GD_QUERIES, log)
    rows = []
    for c in cards:
        t = c["title"]
        if EXCLUDE.search(t) or not FIELD.search(t) or not engineering_enough(t, c.get("snippet", "")):
            continue
        pay = c.get("salary", "")
        rows.append(_row(c["url"], t, c["org"], c["location"], glassdoor.SOURCE,
                         bucket_for(t, c.get("snippet", ""), min_years(c.get("snippet", ""))), pay, "",
                         "not stated", c.get("age", ""), c.get("snippet", "")))
    log(f"  Glassdoor (Nigeria): {len(rows)} relevant")
    return rows, complete


def run(known, log):
    log("Searching Nigerian job boards...")
    rows, ok = [], []
    for fn in (jobberman, myjobmag, hotnigerianjobs, chevron, glassdoor_ng):
        try:
            r, complete = fn(known, log)
        except Exception as e:
            log(f"  {fn.__name__}: failed ({e}) - skipped")
            continue
        rows += r
        if complete:
            ok += sorted({x["source"] for x in r})
    r, c_ok = companies(known, log)
    rows += r
    ok += c_ok
    # the same job is often on several boards - keep the copy that shows pay
    norm = lambda j: (re.sub(r"[^a-z]", "", j["title"].lower())[:40], re.sub(r"[^a-z]", "", (j["org"] or "").lower())[:15])
    rows.sort(key=lambda j: (j["extra"].get("pay_per_month", "not stated") == "not stated"))
    seen, unique = set(), []
    for j in rows:
        k = norm(j)
        if k in seen:
            continue
        seen.add(k)
        unique.append(j)
    return unique, ok
