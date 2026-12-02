"""PhD sources. Each function returns (rows, complete). Rows are assessed with phd_common.assess()."""
import base64, html as htmlmod, re, time
from bs4 import BeautifulSoup
from searches import phd_common as pc


def _row(url, title, org, location, source, posted="", extra=None):
    return {"id": url, "title": title, "org": org, "location": location, "source": source, "posted": posted,
            "education": "", "salary": "", "sponsor": "", "sponsor_entity": "", "extra": extra or {}}


def _finish(row, title, text, known):
    """Assess a new ad, or reuse the stored assessment for a known one."""
    k = known.get(row["id"])
    if k:
        r = pc.from_known(k)
        r["posted"] = row.get("posted") or r.get("posted", "")
        return r
    return pc.assess(title, text, row)


# ---------------- EURAXESS (EU-wide) ----------------
EURAXESS = "https://euraxess.ec.europa.eu"


def _euraxess_state():
    """(do a full read?, date of the last read, stamp-file path). Full read at most once a week, so offers that
    were removed can be marked Closed; in between only offers posted since the last read are fetched."""
    import os, datetime, json
    from core import store
    f = os.path.join(store.DATA, "euraxess_state.json")
    try:
        st = json.load(open(f))
        last_full = datetime.date.fromisoformat(st["last_full"])
        last_read = datetime.date.fromisoformat(st["last_read"])
        return (datetime.date.today() - last_full).days >= 7, last_read, f
    except (OSError, ValueError, KeyError):
        return True, None, f


def _save_euraxess_state(f, full):
    import datetime, json
    today = datetime.date.today().isoformat()
    try:
        st = json.load(open(f))
    except (OSError, ValueError):
        st = {}
    st["last_read"] = today
    if full:
        st["last_full"] = today
    try:
        json.dump(st, open(f, "w"))
    except OSError:
        pass


def euraxess(known, log, max_pages=800):
    import datetime
    src = "EURAXESS"
    full, last_read, stamp = _euraxess_state()
    if full or last_read is None:
        full = True
        log("EURAXESS: reading all current offers (about 12 minutes, at most once a week)...")
    else:
        log(f"EURAXESS: reading offers posted since {last_read}...")
        cutoff = last_read - datetime.timedelta(days=2)
    cards, complete, ids, stale = [], True, set(), 0
    for page in range(max_pages):
        h = pc.get(f"{EURAXESS}/jobs/search?page={page}")
        if not h:
            complete = False
            log(f"  EURAXESS page {page} failed - stopping")
            break
        s = BeautifulSoup(h, "html.parser")
        arts = s.find_all("article")
        found = new = 0
        for a in arts:
            jl = [x for x in a.find_all("a", href=True) if re.match(r"^/jobs/\d+$", x["href"])]
            if len({x["href"] for x in jl}) != 1 or "Filter by" in a.get_text(" ", strip=True)[:300]:
                continue          # not a single job card (the filter panel, or a block of several cards)
            link = jl[0]
            found += 1
            new += link["href"] not in ids
            ids.add(link["href"])
            cards.append((EURAXESS + link["href"], link.get_text(" ", strip=True), a.get_text(" | ", strip=True)))
        if not found:
            break
        # EURAXESS sometimes serves the same fallback page for every page number: stop, and don't trust this read
        stale = 0 if new else stale + 1
        if stale >= 3:
            log(f"  EURAXESS stopped returning new offers after page {page} (its paging is misbehaving) - "
                "partial read, nothing will be marked Closed")
            complete = False
            break
        if page % 50 == 0 and page:
            log(f"  EURAXESS: {page} pages, {len(cards)} offers")
        if not full:
            # offers are listed newest first: stop once a whole page was posted before the last read
            dates = []
            for c in cards[-found:]:
                m = re.search(r"Posted on:\s*\|?\s*(\d{1,2} \w+ \d{4})", c[2])
                try:
                    dates.append(datetime.datetime.strptime(m.group(1), "%d %B %Y").date())
                except (AttributeError, ValueError):
                    pass
            if (dates and max(dates) < cutoff) or page >= 200:
                complete = False   # partial read: don't mark anything Closed this time
                break
        time.sleep(0.6)
    rows = []
    seen = set()
    cand = []
    for url, title, card in cards:
        if url in seen:
            continue
        seen.add(url)
        if not pc.PHD.search(title + " " + card[:600]) or pc.NOT_PHD.search(title):
            continue
        if not any(rx.search(title) or rx.search(card) for _, rx in pc.TOPICS):
            continue
        country = pc.find_country(card)
        if not country:
            continue
        parts = [x.strip() for x in card.split(" | ")]
        pi = next((i for i, x in enumerate(parts) if x.startswith("Posted on")), None)
        org = parts[pi - 1][:120] if pi else ""
        if org.lower() in ("filter by", "academic positions", ""):
            org = ""
        posted = (re.search(r"Posted on:\s*\|?\s*(\d{1,2} \w+ \d{4})", card) or [None, ""])[1]
        cand.append((url, title, org, country, posted))
    if complete or not full:
        _save_euraxess_state(stamp, full and complete)
    log(f"  EURAXESS: {len(cards)} offers read, {len(cand)} look like PhDs in your fields")
    for url, title, org, country, posted in cand:
        if url in known:
            rows.append(_finish(_row(url, title, org, country, src, posted), title, "", known))
            continue
        h = pc.get(url)
        time.sleep(0.5)
        text = _euraxess_text(h, url) if h else ""
        if h and text is None:
            continue              # the offer has been removed - EURAXESS redirects it to the search page
        if text and pc.relevance(title, text) == 0:
            continue
        r = _finish(_row(url, title, org, country, src, posted), title, text or "", known)
        r["extra"]["country"] = country
        rows.append(r)
    return rows, complete


def _euraxess_text(h, url):
    """The ad's own text, or None if the page isn't this offer (expired offers redirect to the search page)."""
    s = BeautifulSoup(h, "html.parser")
    canon = (s.find("link", rel="canonical") or {}).get("href", "")
    if not canon.rstrip("/").endswith(url.rstrip("/").rsplit("/", 1)[-1]):
        return None
    main = s.find("main") or s
    for t in main(["script", "style", "nav", "noscript", "aside"]):
        t.decompose()
    text = " ".join(main.stripped_strings)
    i = text.find("Offer Description")
    return text[i:] if i >= 0 else text


# ---------------- jobs.ac.uk (UK) ----------------
JOBSACUK = "https://www.jobs.ac.uk"
UK_QUERIES = ["phd control engineering", "phd control systems", "phd system identification", "phd model predictive control",
              "phd optimal control", "phd robotics control", "phd state estimation", "phd dynamical systems",
              "phd autonomous systems control", "studentship control", "phd optimisation engineering",
              "phd design optimisation", "phd mechatronics", "phd robotics", "phd product development",
              "phd engineering design", "phd systems engineering", "phd energy systems optimisation"]


def jobsacuk(known, log):
    src = "jobs.ac.uk"
    log("jobs.ac.uk: searching UK studentships...")
    found, complete = {}, True
    for q in UK_QUERIES:
        for start in (1, 26, 51):
            h = pc.get(f"{JOBSACUK}/search/", params={"keywords": q, "pageSize": 25, "startIndex": start})
            if not h:
                complete = False
                break
            s = BeautifulSoup(h, "html.parser")
            links = [a for a in s.find_all("a", href=True) if a["href"].startswith("/job/")]
            for a in links:
                url = JOBSACUK + a["href"].split("?")[0]
                card = a.find_parent("div", class_=re.compile("result|job", re.I))
                found.setdefault(url, (a.get_text(" ", strip=True), card.get_text(" | ", strip=True) if card else ""))
            if len(links) < 25:
                break
            time.sleep(0.6)
    rows = []
    for url, (title, card) in found.items():
        if not pc.PHD.search(title) or pc.NOT_PHD.search(title):
            continue
        parts = [" ".join(p.split()) for p in card.split("|")]
        org = next((p for p in parts[1:4] if re.search(r"universit|college|institute|centre|center|school", p, re.I)),
                   parts[1] if len(parts) > 1 else "")
        loc = next((p.split(":", 1)[1].strip() for p in parts if p.startswith("Location:") and p.split(":", 1)[1].strip()), "")
        if not loc:
            loc = next((parts[i + 1] for i, p in enumerate(parts)
                        if p.startswith("Location") and i + 1 < len(parts) and ":" not in parts[i + 1]), "")
        if url in known:
            rows.append(_finish(_row(url, title, org, loc, src), title, "", known))
            continue
        h = pc.get(url)
        time.sleep(0.5)
        text = pc.html_text(h) if h else ""
        if pc.relevance(title, text or card) == 0:
            continue
        r = _finish(_row(url, title, org, loc, src), title, text, known)
        r["extra"]["country"] = "United Kingdom"
        if r["bucket"] == pc.CATEGORIES[4] and len(text) > 300:
            # UK university application systems require 2-3 references as standard
            r["bucket"] = pc.CATEGORIES[1]
            r["extra"]["asks_for"] = "via university portal (UK portals normally need 2-3 references)"
        rows.append(r)
    log(f"  jobs.ac.uk: {len(found)} results, {len(rows)} control PhDs")
    return rows, complete


# ---------------- Varbi (Swedish universities) ----------------
VARBI = [("kth", "KTH Royal Institute of Technology"), ("lu", "Lund University"), ("uu", "Uppsala University")]


def varbi(known, log):
    rows, ok = [], []
    for sub, name in VARBI:
        x = pc.get(f"https://{sub}.varbi.com/en/what:rssfeed/")
        if not x:
            log(f"  {name}: feed unreachable")
            continue
        ok.append(f"{name} (Varbi)")
        n = 0
        for item in re.findall(r"<item>(.*?)</item>", x, re.S):
            title = htmlmod.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<title>(.*?)</title>", item, re.S) or [None, ""])[1])).strip()
            url = (re.search(r"<link>(.*?)</link>", item, re.S) or [None, ""])[1].strip()
            desc = pc.html_text(htmlmod.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<description>(.*?)</description>", item, re.S) or [None, ""])[1])))
            if not url or not pc.PHD.search(title) or pc.NOT_PHD.search(title):
                continue
            if pc.relevance(title, desc) == 0:
                continue
            r = _finish(_row(url, title, name, "Sweden", f"{name} (Varbi)"), title, desc, known)
            r["extra"]["country"] = "Sweden"
            rows.append(r)
            n += 1
        log(f"  {name}: {n} control PhDs")
    return rows, ok


# ---------------- ETH Zurich ----------------
def eth(known, log):
    src = "ETH Zurich"
    h = pc.get("https://jobs.ethz.ch/")
    if not h:
        log("  ETH Zurich: unreachable")
        return [], False
    s = BeautifulSoup(h, "html.parser")
    rows = []
    for a in s.find_all("a", href=True):
        if "/job/view/" not in a["href"]:
            continue
        line = a.get_text(" ", strip=True)
        title = re.split(r"\s\d{2,3}%", line)[0].strip()
        if not pc.PHD.search(title) or pc.NOT_PHD.search(title):
            continue
        url = "https://jobs.ethz.ch" + a["href"] if a["href"].startswith("/") else a["href"]
        loc = (re.search(r"%,\s*([^,]+),", line) or [None, "Zurich"])[1]
        if url in known:
            rows.append(_finish(_row(url, title, "ETH Zurich", loc, src), title, "", known))
            continue
        d = pc.get(url)
        time.sleep(0.5)
        text = pc.html_text(d) if d else ""
        if pc.relevance(title, text) == 0:
            continue
        r = _finish(_row(url, title, "ETH Zurich", loc, src), title, text, known)
        r["extra"]["country"] = "Switzerland"
        rows.append(r)
    log(f"  ETH Zurich: {len(rows)} control PhDs")
    return rows, True


# ---------------- AcademicTransfer (all Dutch universities) ----------------
AT = "https://www.academictransfer.com/en/jobs/"
AT_QUERIES = ["control", "control theory", "control systems", "systems and control", "control engineering",
              "system identification", "model predictive control", "optimal control", "robust control",
              "nonlinear control", "data-driven control", "learning control", "motion control", "mechatronics",
              "state estimation", "dynamical systems", "regeltechniek", "robot control", "autonomous systems",
              "cyber-physical", "estimation", "identification", "MPC", "control phd", "control delft",
              "control eindhoven", "control twente", "control groningen", "power systems control",
              "optimization", "optimisation", "design optimization", "mechatronics", "robotics",
              "product development", "engineering design", "systems engineering", "high-tech systems",
              "precision engineering", "energy systems"]


def _nuxt_data(h):
    """Decode Nuxt's server-rendered page data (the 'devalue' format)."""
    import json
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if not m:
        return None
    arr = json.loads(m.group(1))
    wrap = {"Ref", "Reactive", "ShallowReactive", "ShallowRef", "EmptyRef", "EmptyShallowRef", "skipHydrate"}
    cache = {}

    def res(i, depth=0):
        if not isinstance(i, int) or depth > 80:
            return i
        if i in cache:
            return cache[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in wrap:
                out = res(v[1], depth + 1) if len(v) > 1 else None
            elif v and v[0] == "Date":
                out = v[1]
            else:
                out = [res(x, depth + 1) for x in v]
        elif isinstance(v, dict):
            out = {}
            cache[i] = out
            for k, x in v.items():
                out[k] = res(x, depth + 1)
            return out
        else:
            out = v
        cache[i] = out
        return out
    return res(0)


def _find_results(d):
    stack = [d]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if isinstance(x.get("results"), list) and "count" in x:
                return x["results"]
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return []


def academictransfer(known, log):
    src = "AcademicTransfer (NL)"
    found, complete = {}, True
    for q in AT_QUERIES:
        h = pc.get(AT, params={"vacancy_type": "scientific", "q": q})
        if not h:
            complete = False
            continue
        try:
            for v in _find_results(_nuxt_data(h)):
                if isinstance(v, dict) and v.get("id"):
                    found.setdefault(v["id"], v)
        except Exception:
            complete = False
        time.sleep(0.6)
    rows = []
    for v in found.values():
        title = str(v.get("title") or "")
        text = pc.html_text(" ".join(str(v.get(k) or "") for k in
                                     ("description", "requirements", "contract_terms", "additional_info", "extra_info")))
        if not pc.PHD.search(title + " " + text[:400]) or pc.NOT_PHD.search(title):
            continue
        if pc.relevance(title, text) == 0:
            continue
        url = v.get("absolute_url") or f"{AT}{v.get('id')}/"
        org = v.get("organisation_name") or ((v.get("organisation") or {}).get("name") if isinstance(v.get("organisation"), dict) else "")
        r = _finish(_row(url, title, org or "", v.get("city") or "", src, str(v.get("created_datetime") or "")[:10]),
                    title, text, known)
        r["extra"]["country"] = "Netherlands"
        if v.get("end_date") and not r["extra"].get("deadline"):
            r["extra"]["deadline"] = str(v["end_date"])[:10]
        rows.append(r)
    log(f"  AcademicTransfer: {len(found)} vacancies matched the searches, {len(rows)} control PhDs")
    # top-10-per-search means it can't see everything, so never treat it as complete (no auto-closing)
    return rows, False


# ---------------- IEEE CSS job forum (experimental) ----------------
STATE_SPACE = "https://state-space.ieeecss.org"


def statespace(known, log, pages=6):
    """Control-specific job forum. Uses the forum's standard public API. May be blocked on some networks."""
    src = "IEEE CSS job forum"
    rows, complete = [], True
    for p in range(pages):
        d = pc.get(f"{STATE_SPACE}/api/discussions", as_json=True,
                   params={"sort": "-createdAt", "page[limit]": 50, "page[offset]": p * 50, "include": "firstPost"})
        if d is None:
            log("  IEEE CSS job forum: unreachable from this network - skipped")
            return rows, False
        posts = {i["id"]: i for i in d.get("included", []) if i.get("type") == "posts"}
        for disc in d.get("data", []):
            at = disc.get("attributes", {})
            title = at.get("title", "")
            if not pc.PHD.search(title) or re.search(r"\bpost-?doc|professor|lecturer|faculty\b", title, re.I) and \
                    not re.search(r"\bph\.?d\b", title, re.I):
                continue
            fp = (disc.get("relationships", {}).get("firstPost", {}).get("data") or {}).get("id")
            text = pc.html_text((posts.get(fp, {}).get("attributes") or {}).get("contentHtml", ""))
            country = pc.find_country(title + " " + text)
            if not country or (pc.NOT_REGION.search(title) and country not in title):
                continue
            url = f"{STATE_SPACE}/d/{disc['id']}-{at.get('slug', '')}"
            r = _finish(_row(url, title, "", country, src, (at.get("createdAt") or "")[:10]), title, text, known)
            r["fit"] = max(r.get("fit") or 0, 1)   # everything here is control
            r["extra"]["country"] = country
            rows.append(r)
        if not d.get("links", {}).get("next"):
            break
        time.sleep(0.6)
    log(f"  IEEE CSS job forum: {len(rows)} PhD posts in Europe/Australia")
    return rows, complete


# ---------------- AcademicPositions (behind Cloudflare - read with a real browser) ----------------
AP = "https://academicpositions.com"
AP_FIELDS = ["engineering", "control-systems-engineering", "systems-engineering", "robotics", "manufacturing-engineering",
             "engineering-mechanical-engineering", "mechanics", "energy-technology", "electrical-engineering-engineering"]
AP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/130.0.0.0 Safari/537.36")


def _browser(p, log):
    """Use the installed Chrome, else Edge (on every Windows PC), else Playwright's own Chromium."""
    import os
    args = ["--disable-blink-features=AutomationControlled", "--no-sandbox"]
    tries = []
    if os.environ.get("JOBSCAN_CHROME"):
        tries.append({"executable_path": os.environ["JOBSCAN_CHROME"]})
    tries += [{"channel": "chrome"}, {"channel": "msedge"}, {}]
    for opt in tries:
        try:
            return p.chromium.launch(headless=True, args=args, **opt)
        except Exception:
            continue
    log("  AcademicPositions: no Chrome or Edge found - skipped")
    return None


def _ap_load(pg, u):
    """Open a page, wait out Cloudflare's check and any redirect, return the HTML (or None)."""
    for attempt in range(2):
        try:
            pg.goto(u, timeout=60000, wait_until="domcontentloaded")
        except Exception:
            continue
        for _ in range(20):
            time.sleep(1.5)
            try:
                if "moment" in pg.title().lower():
                    continue
                pg.wait_for_load_state("domcontentloaded", timeout=15000)
                h = pg.content()
                if "/ad/" in u or "/jobs/" in u:
                    return h
            except Exception:
                continue    # page was still navigating - try again
    return None


def _ap_text(pg, h):
    """The ad's own text. Standard ads keep it in <section class=description>; 'premium' ads use their own
    layout, so fall back to the visible page text between the employer intro and the similar-jobs list."""
    s = BeautifulSoup(h, "html.parser")
    sec = s.find("section", class_="description")
    if sec and len(sec.get_text(strip=True)) > 400:
        return pc.html_text(str(sec))
    try:
        t = pg.inner_text("body")
    except Exception:
        return pc.html_text(h)
    start = max(t.find("About the employer"), 0)
    ends = [i for i in (t.find(k, start) for k in ("Similar jobs", "Related jobs", "You may also like",
                                                    "Create job alert", "Popular searches")) if i > start]
    return " ".join(t[start:min(ends) if ends else len(t)].split())


def _ap_cards(h, cards):
    s = BeautifulSoup(h, "html.parser")
    for a in s.find_all("a", href=True):
        if not re.search(r"/ad/[^/]+/\d{4}/", a["href"]):
            continue
        url = a["href"] if a["href"].startswith("http") else AP + a["href"]
        if url in cards:
            continue
        card = a
        for _ in range(6):
            card = card.parent
            if len(card.get_text(strip=True)) > 150:
                break
        cards[url] = [x.strip(" ,") for x in card.get_text(" | ", strip=True).split(" | ")]


def academicpositions(known, log):
    src = "AcademicPositions"
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        log("  AcademicPositions: needs the 'playwright' package (run Start JobScan.bat once more) - skipped")
        return [], False
    rows, complete = [], True
    with sync_playwright() as p:
        b = _browser(p, log)
        if not b:
            return [], False
        pg = b.new_context(user_agent=AP_UA, viewport={"width": 1400, "height": 900}).new_page()

        def load(u):
            return _ap_load(pg, u)

        cards = {}
        for fld in AP_FIELDS:
            for page in range(1, 11):
                h = load(f"{AP}/jobs/position/phd/field/{fld}?page={page}")
                if not h and page == 1:
                    complete = False
                    log(f"  AcademicPositions {fld}: blocked or unreachable")
                n_before = len(cards)
                _ap_cards(h or "", cards)
                if len(cards) == n_before:
                    break
                time.sleep(1)
        log(f"  AcademicPositions: {len(cards)} PhD ads in engineering fields")
        for url, parts in cards.items():
            org = parts[0] if parts else ""
            loc = ", ".join(parts[1:3]) if len(parts) > 2 else ""
            title = parts[3] if len(parts) > 3 else ""
            country = pc.find_country(loc) or pc.find_country(" ".join(parts[:4]))
            if not country:
                continue
            if not pc.PHD.search(" ".join(parts)) or re.search(r"post-?doc|professor|lecturer", title, re.I):
                continue
            if not any(rx.search(" ".join(parts)) for _, rx in pc.TOPICS):
                continue      # listing text mentions none of your areas - don't open it
            if url in known:
                rows.append(_finish(_row(url, title, org, loc, src), title, "", known))
                continue
            h = load(url)
            time.sleep(1)
            if not h:
                complete = False
                continue
            text = _ap_text(pg, h)
            if pc.relevance(title, text) == 0:
                continue
            r = _finish(_row(url, title, org, loc, src), title, text, known)
            r["extra"]["country"] = country
            try:   # the ad header shows the closing date as "2026-11-15 (Europe/Amsterdam)"
                m = re.search(r"(\d{4}-\d{2}-\d{2}) \([A-Za-z_]+/[A-Za-z_]+\)", pg.inner_text("body"))
            except Exception:
                m = None
            if m:
                r["extra"]["deadline"] = m.group(1)
            rows.append(r)
        b.close()
    log(f"  AcademicPositions: {len(rows)} in your fields")
    return rows, complete


# ---------------- NTNU (Norway) - list on ntnu.no, ads on Jobbnorge (browser) ----------------
def ntnu(known, log):
    from searches.browser import Browser
    src = "NTNU (Jobbnorge)"
    rows, complete = [], True
    with Browser(log) as br:
        if not br.ok or br.load("https://www.ntnu.no/ledige-stillinger", wait=4) is None:
            log("  NTNU: unreachable")
            return [], False
        try:
            br.page.get_by_text(re.compile(r"Vis alle stillinger|Show all", re.I)).first.click(timeout=8000)
            time.sleep(5)
        except Exception:
            pass
        for _ in range(8):
            br.page.mouse.wheel(0, 6000)
            time.sleep(1)
        items = br.js("""() => [...document.querySelectorAll('a[href*="jobbnorge.no/ledige-stillinger/stilling/"]')]
                         .map(a => [a.href.split('?')[0], a.innerText.trim()])""") or []
        cards = {}
        for url, txt in items:
            lines = [x.strip() for x in txt.split("\n") if x.strip()]
            if lines:
                cards.setdefault(url, lines)
        for url, lines in cards.items():
            title = lines[0]
            dept = next((l.split(" - ", 1)[1] for l in lines[1:] if " - " in l), "")
            deadline = next((l for l in lines if re.search(r"\d{1,2}\.\s*\w{3}\s*\d{4}", l)), "")
            if not re.search(r"ph\.?d|stipendiat|doctoral", title, re.I):
                continue
            if url in known:
                rows.append(_finish(_row(url, title, "NTNU", "Trondheim", src), title, "", known))
                continue
            text = ""
            if br.load(url, wait=4):
                text = br.text()
                text = text if len(text) > 800 else ""
            if pc.relevance(title, text or (title + " " + dept)) == 0:
                continue
            r = _finish(_row(url, title, "NTNU" + (f" - {dept}" if dept else ""), "Trondheim", src), title,
                        text, known)
            r["fit"] = max(r.get("fit") or 0, pc.relevance(title, text or title))
            r["extra"].update(country="Norway", deadline=deadline or r["extra"].get("deadline", ""))
            if r["fit"]:
                rows.append(r)
    log(f"  NTNU: {len(cards)} vacancies, {len(rows)} PhDs in your fields")
    return rows, complete


# ---------------- EPFL (Switzerland) ----------------
def epfl(known, log):
    src = "EPFL"
    links = {}
    for start in (0, 25, 50, 75, 100):
        h = pc.get("https://careers.epfl.ch/go/Personnel-Scientifique/504674/" + (f"{start}/" if start else ""))
        if not h:
            break
        new = 0
        for a in BeautifulSoup(h, "html.parser").find_all("a", href=re.compile(r"^/job/")):
            u = "https://careers.epfl.ch" + a["href"]
            t = a.get_text(" ", strip=True)
            if t and u not in links:
                links[u] = t
                new += 1
        if not new:
            break
        time.sleep(0.6)
    rows = []
    for url, title in links.items():
        if not pc.PHD.search(title) or pc.NOT_PHD.search(title):
            continue
        if url in known:
            rows.append(_finish(_row(url, title, "EPFL", "Lausanne", src), title, "", known))
            continue
        h = pc.get(url)
        time.sleep(0.5)
        text = pc.html_text(h) if h else ""
        if pc.relevance(title, text) == 0:
            continue
        r = _finish(_row(url, title, "EPFL", "Lausanne", src), title, text, known)
        r["extra"]["country"] = "Switzerland"
        rows.append(r)
    log(f"  EPFL: {len(links)} scientific vacancies, {len(rows)} PhDs in your fields")
    return rows, True
