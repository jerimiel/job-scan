"""Netherlands extra sources: Lely careers site, and Glassdoor (kept only if the employer is an IND recognised sponsor)."""
import re, time
from bs4 import BeautifulSoup
from searches import nl_magnet, glassdoor, phd_common as pc

_MATCH = None


def matcher(log):
    global _MATCH
    if _MATCH is None:
        reg = nl_magnet.load_register()
        _MATCH = nl_magnet.make_matcher(reg) if reg else (lambda c: (None, ""))
    return _MATCH


def lang_fields(text):
    nl, en = len(nl_magnet.NL_WORDS.findall(text)), len(nl_magnet.EN_WORDS.findall(text))
    lang = "Dutch" if nl > en * 1.2 else "English"
    return lang, ("yes" if (lang == "Dutch" or nl_magnet.DUTCH_REQ.search(text)) else "not stated")


def _ok_title(t):
    return not nl_magnet.EXCLUDE.search(t) and bool(nl_magnet.FIELD.search(t))


# ---------------- Lely (Maassluis) - IND recognised sponsor ----------------
LELY = "https://www.lely.com/nl/vacatures/"


def lely(known, log):
    src = "Lely careers site"
    links, complete = {}, True
    for page in range(1, 12):
        h = pc.get(LELY + (f"?page={page}" if page > 1 else ""))
        if not h:
            complete = page > 1
            break
        s = BeautifulSoup(h, "html.parser")
        new = 0
        for a in s.find_all("a", href=True):
            u = a["href"] if a["href"].startswith("http") else "https://www.lely.com" + a["href"]
            if re.fullmatch(r"https://www\.lely\.com/nl/vacatures/[a-z0-9-]+/", u) and u not in links:
                t = a.get_text(" ", strip=True)
                if t:
                    links[u] = t
                    new += 1
        if not new:
            break
        time.sleep(0.6)
    rows = []
    for url, title in links.items():
        if not _ok_title(title):
            continue
        k = known.get(url)
        if k and k.get("ad_language"):
            rows.append(pc.from_known(k))
            continue
        h = pc.get(url)
        time.sleep(0.5)
        if not h:
            complete = False
            continue
        text = pc.html_text(h)
        m = re.search(r"(\d{1,2})\s*(?:-|tot|to)?\s*\d{0,2}\s*(?:jaar|years?)", text, re.I)
        yrs = int(m.group(1)) if m else None
        if yrs is not None and yrs > 2 and not re.search(r"junior|graduate|starter", title, re.I):
            continue
        sal = re.search(r"€?\s?(\d[\d.]{3,})\s*-\s*€?\s?(\d[\d.]{3,})", text)
        lang, req = lang_fields(text)
        rows.append({"id": url, "title": title, "org": "Lely", "location": "Maassluis",
                     "experience": f"min {yrs} yrs mentioned" if yrs is not None else "not stated", "education": "",
                     "salary": f"€{sal.group(1)} - €{sal.group(2)} /month" if sal else "", "ad_language": lang,
                     "lang_required": req, "fit": len(set(m.lower()[:6] for m in nl_magnet.CORE.findall(text))),
                     "sponsor": "confirmed", "sponsor_entity": "Lely Industries N.V.", "source": src, "posted": ""})
    log(f"  Lely: {len(links)} vacancies, {len(rows)} relevant")
    return rows, complete


# ---------------- Glassdoor (Netherlands) ----------------
GD_QUERIES = ["mechatronics engineer", "control engineer", "automation engineer", "process engineer",
              "embedded engineer", "robotics engineer", "mechanical engineer", "systems engineer",
              "field service engineer", "graduate engineer", "junior engineer", "test engineer"]


def glassdoor_nl(known, log):
    log("Glassdoor (Netherlands)...")
    match = matcher(log)
    cards, complete = glassdoor.search("Netherlands", GD_QUERIES, log)
    rows = []
    for c in cards:
        if not _ok_title(c["title"]):
            continue
        sponsor, how = match(c["org"])
        if not sponsor:
            continue
        snippet = c.get("snippet", "")
        lang, req = lang_fields(c["title"] + " " + snippet)
        rows.append({"id": c["url"], "title": c["title"], "org": c["org"], "location": c["location"],
                     "experience": "not stated", "education": "", "salary": c.get("salary", ""),
                     "ad_language": lang, "lang_required": req if lang == "Dutch" else "not stated (open ad)",
                     "fit": len(set(m.lower()[:6] for m in nl_magnet.CORE.findall(c["title"] + " " + snippet))),
                     "sponsor": how, "sponsor_entity": sponsor, "source": glassdoor.SOURCE, "posted": c.get("age", "")})
    log(f"  Glassdoor (Netherlands): {len(rows)} at recognised sponsors")
    return rows, complete
