"""Ireland extra sources: gradireland (graduate jobs), Jobs.ie and Glassdoor - any employer, not just the big ones.
Northern Ireland (UK) locations are dropped - a different visa system."""
import json, re, time
from bs4 import BeautifulSoup
from searches import workday, glassdoor, phd_common as pc
from searches.browser import Browser

NI = re.compile(r"derry|londonderry|belfast|newry|lisburn|antrim|armagh|craigavon|coleraine|ballymena|enniskillen|"
                r"omagh|portadown|banbridge|northern ireland|\bNI\b|\bUK\b|united kingdom", re.I)
NOT_ELIGIBLE = re.compile(r"\b(mechanic|laboratory|lab technician|operator|apprentice|apprenticeship|team member|fitter|reviewer|intern|internship|"
                          r"placement|teacher|nurse|sales|account|finance|audit|tax|legal|hr|marketing|"
                          r"civil|structural|bim|quantity surveyor|architect|software|developer|data|cloud|cyber)\b", re.I)


IE_PLACE = re.compile(r"ireland|\bco\.|county|dublin|cork|galway|limerick|waterford|kilkenny|wexford|wicklow|kildare|"
                      r"meath|louth|drogheda|dundalk|athlone|sligo|mayo|castlebar|clare|shannon|ennis|tipperary|clonmel|"
                      r"carlow|laois|offaly|tullamore|westmeath|longford|cavan|monaghan|donegal|letterkenny|kerry|tralee|"
                      r"leitrim|roscommon|carrigtwohill|carrigtohill|ringaskiddy|leixlip|bray|swords|naas|remote|hybrid|"
                      r"munster|leinster|connacht|ulster", re.I)


def in_ireland(loc):
    return bool(loc) and bool(IE_PLACE.search(loc)) and not NI.search(loc)


def _ok_title(t):
    return not workday.EXCLUDE.search(t) and not NOT_ELIGIBLE.search(t) and bool(workday.FIELD.search(t))


def _row(url, title, org, loc, salary, src, posted, exp="not stated", text=""):
    junior = workday.JUNIOR.search(title)
    return {"id": url, "title": title, "org": org, "location": loc,
            "experience": exp if exp != "not stated" else ("junior/graduate title" if junior else "not stated"),
            "education": "", "salary": salary, "ad_language": "English", "lang_required": "",
            "fit": len(set(m.lower()[:6] for m in workday.CORE.findall(title + " " + text))),
            "sponsor": "Critical Skills permit (employer applies)", "sponsor_entity": "", "source": src,
            "posted": posted}


# ---------------- gradireland ----------------
GI = "https://gradireland.com"
GI_LISTS = ["/graduate-jobs/engineering", "/graduate-jobs/science-research"]


def gradireland(known, log):
    src = "gradireland"
    links, complete = set(), True
    with Browser(log) as br:          # the list is drawn by JavaScript; the job pages themselves are plain
        if not br.ok:
            return [], False
        for path in GI_LISTS:
            if br.load(GI + path, wait=4, scroll=True) is None:
                complete = False
                continue
            for _ in range(8):        # press "Load More" until it stops adding jobs
                before = len(links)
                links |= set(br.js("""() => [...document.querySelectorAll('a[href*="/jobs/"]')]
                                         .map(a => a.href.split('?')[0])""") or [])
                try:
                    br.page.get_by_text("Load More").first.click(timeout=4000)
                    time.sleep(3)
                except Exception:
                    break
                if len(links) == before and _:
                    break
    links = {u for u in links if re.search(r"gradireland\.com/jobs/[a-z0-9-]+-\d{5,}$", u)}
    rows = []
    for url in sorted(links):
        k = known.get(url)
        if k:
            rows.append(pc.from_known(k))
            continue
        h = pc.get(url)
        time.sleep(0.5)
        if not h:
            complete = False
            continue
        jp = {}
        for sc in BeautifulSoup(h, "html.parser").find_all("script", type="application/ld+json"):
            try:
                d = json.loads(sc.string or "")
            except ValueError:
                continue
            for x in (d if isinstance(d, list) else [d]):
                if isinstance(x, dict) and x.get("@type") == "JobPosting":
                    jp = x
        title = jp.get("title") or ""
        ho = jp.get("hiringOrganization")
        ho = ho[0] if isinstance(ho, list) and ho else ho
        org = ho.get("name", "") if isinstance(ho, dict) else ""
        jl = jp.get("jobLocation")
        jl = jl[0] if isinstance(jl, list) and jl else jl
        ad = (jl or {}).get("address") if isinstance(jl, dict) else None
        ad = ad[0] if isinstance(ad, list) and ad else ad
        loc = (ad or {}).get("addressLocality", "") if isinstance(ad, dict) else ""
        if not title or NI.search(loc) or not _ok_title(title):
            continue
        bs = jp.get("baseSalary") if isinstance(jp.get("baseSalary"), dict) else {}
        sal = bs.get("value") or {}
        salary = ""
        if isinstance(sal, dict) and (sal.get("minValue") or sal.get("value")):
            cur = (bs.get("currency") or "EUR").replace("EUR", "€").replace("GBP", "£")
            lo, hi = sal.get("minValue") or sal.get("value"), sal.get("maxValue")
            salary = f"{cur}{int(float(lo)):,}" + (f" - {cur}{int(float(hi)):,}" if hi else "") + " /yr"
        text = pc.html_text(jp.get("description") or "")
        rows.append(_row(url, title, org, loc, salary, src, (jp.get("datePosted") or "")[:10], text=text))
    log(f"  gradireland: {len(links)} graduate ads, {len(rows)} relevant in the Republic of Ireland")
    return rows, complete


# ---------------- Jobs.ie (browser) ----------------
JI = "https://www.jobs.ie/jobs/"
JI_QUERIES = ["graduate-engineer", "graduate-process-engineer", "automation-engineer", "process-engineer",
              "mechatronics-engineer", "controls-engineer", "manufacturing-engineer", "junior-engineer",
              "validation-engineer", "maintenance-engineer", "electrical-engineer", "mechanical-engineer"]
JI_JS = """() => [...document.querySelectorAll('article')].map(art => {
  const a = art.querySelector('a[href*="/job/"]'); if (!a) return null;
  const d = {}; for (const x of art.querySelectorAll('[data-at]')) d[x.getAttribute('data-at')] = x.innerText.trim();
  return [a.href.split('?')[0], d]; }).filter(Boolean)"""


def jobsie(known, log):
    src = "Jobs.ie"
    cards, complete = {}, True
    with Browser(log) as br:
        if not br.ok:
            return [], False
        for q in JI_QUERIES:
            if br.load(JI + q, wait=3) is None:
                complete = False
                continue
            for url, d in br.js(JI_JS) or []:
                if url not in cards and d.get("job-item-title"):
                    cards[url] = d
            time.sleep(1)
    rows = []
    for url, d in cards.items():
        t, loc = d.get("job-item-title", ""), d.get("job-item-location", "")
        if not in_ireland(loc) or not _ok_title(t):
            continue
        sal = d.get("job-item-salary-info", "")
        sal = "" if "not disclosed" in sal.lower() else sal
        rows.append(_row(url, t, d.get("job-item-company-name", ""), loc, sal, src, d.get("job-item-timeago", ""),
                         text=d.get("jobcard-content", "")))
    log(f"  Jobs.ie: {len(cards)} ads from {len(JI_QUERIES)} searches, {len(rows)} relevant")
    return rows, complete


# ---------------- Glassdoor (Ireland) ----------------
GD_QUERIES = ["graduate engineer", "graduate process engineer", "automation engineer", "process engineer",
              "mechatronics engineer", "controls engineer", "manufacturing engineer", "junior engineer",
              "validation engineer", "equipment engineer"]


def glassdoor_ie(known, log):
    log("Glassdoor (Ireland)...")
    cards, complete = glassdoor.search("Ireland", GD_QUERIES, log)
    rows = [_row(c["url"], c["title"], c["org"], c["location"], c.get("salary", ""), glassdoor.SOURCE,
                 c.get("age", ""), text=c.get("snippet", ""))
            for c in cards if _ok_title(c["title"]) and in_ireland(c["location"])]
    log(f"  Glassdoor (Ireland): {len(rows)} relevant")
    return rows, complete
