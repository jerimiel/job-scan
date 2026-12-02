"""Germany extra sources: StepStone (largest private German job board) and Glassdoor.

Neither gives the full ad without opening it, so language is judged from the job title:
StepStone writes its own German summaries even for English ads, so the snippet can't be trusted.
"""
import re, time
from bs4 import BeautifulSoup
from searches import de_ba, glassdoor, phd_common as pc

GERMAN_TITLE = re.compile(r"(ingenieur|:in\b|entwickl|techniker|mitarbeiter|fachkraft|leiter|sachbearbeiter|konstrukteur|"
                          r"projektleiter|elektro|maschinenbau|regelungstechnik|automatisierungstechnik|"
                          r"inbetriebnahme|instandhaltung|prüf|fertigung|steuerung|(m/w/d)|(w/m/d)|(m/w/x))", re.I)


def title_lang(title):
    return "German" if GERMAN_TITLE.search(title) and not re.search(r"\bengineer\b", title, re.I) else "English"


def _ok_title(t):
    return not de_ba.EXCLUDE.search(t) and bool(de_ba.FIELD.search(t)) and not re.search(
        r"monteur|mechatroniker\b|elektroniker\b|techniker\b|meister|azubi|ausbildung", t, re.I)


def _row(url, title, org, loc, salary, src, posted, snippet=""):
    lang = title_lang(title)
    return {"id": url, "title": title, "org": org, "location": loc, "experience": "not stated", "education": "",
            "salary": salary, "ad_language": lang,
            "lang_required": "yes" if lang == "German" else "not stated (open ad)",
            "fit": len(set(m.lower()[:6] for m in de_ba.CORE.findall(title + " " + snippet))),
            "sponsor": "Blue Card eligible employer", "sponsor_entity": "", "source": src, "posted": posted,
            "extra": {"blue_card_pay": de_ba_pay(salary)}}


def de_ba_pay(salary):
    nums = [int(x.replace(".", "").replace(",", "")) for x in re.findall(r"\d[\d.,]{3,}", salary or "")]
    if not nums:
        k = re.findall(r"(\d+)K", salary or "")
        nums = [int(x) * 1000 for x in k]
    if not nums:
        return "not stated"
    return "meets threshold" if min(nums) >= de_ba.BLUE_CARD_MIN else "below threshold"


# ---------------- StepStone ----------------
SS = "https://www.stepstone.de/jobs/"
SS_QUERIES = ["mechatronics-engineer", "control-engineer", "controls-engineer", "automation-engineer",
              "process-engineer", "embedded-systems-engineer", "robotics-engineer", "field-service-engineer",
              "commissioning-engineer", "systems-engineer", "test-engineer", "junior-engineer", "graduate-engineer",
              "hardware-engineer", "manufacturing-engineer"]


def stepstone(known, log):
    src = "StepStone"
    cards, complete = {}, True
    for q in SS_QUERIES:
        for page in (1, 2):
            h = pc.get(SS + q, params={"page": page} if page > 1 else None)
            if not h:
                complete = False
                break
            s = BeautifulSoup(h, "html.parser")
            new = 0
            for a in s.find_all("a", href=re.compile(r"stellenangebote--")):
                url = a["href"].split("?")[0]
                url = url if url.startswith("http") else "https://www.stepstone.de" + url
                art = a.find_parent("article")
                if url in cards or not art:
                    continue
                d = {x.get("data-at"): x.get_text(" ", strip=True) for x in art.find_all(attrs={"data-at": True})}
                if not d.get("job-item-title"):
                    continue
                sal = next((v for k, v in d.items() if "salary" in (k or "")), "")
                cards[url] = (d["job-item-title"], d.get("job-item-company-name", ""), d.get("job-item-location", ""),
                              sal, d.get("job-item-timeago", ""), d.get("jobcard-content", ""))
                new += 1
            if new < 15:
                break
            time.sleep(0.8)
    rows = [_row(u, t, o, l, s, src, p, sn) for u, (t, o, l, s, p, sn) in cards.items()
            if _ok_title(t) and not NOT_DE.search(l)]
    log(f"  StepStone: {len(cards)} ads from {len(SS_QUERIES)} searches, {len(rows)} relevant")
    return rows, complete


# ---------------- Glassdoor (Germany) ----------------
GD_QUERIES = ["mechatronics engineer", "control engineer", "automation engineer", "process engineer",
              "embedded engineer", "robotics engineer", "systems engineer", "field service engineer",
              "graduate engineer", "junior engineer", "test engineer"]


NOT_DE = re.compile(r"\b(bristol|london|united kingdom|uk|usa|united states|austria|österreich|wien|vienna|innsbruck|graz|linz|salzburg|"
                    r"switzerland|schweiz|zürich|zurich|basel|netherlands|amsterdam|poland|czech|france|paris)\b", re.I)


def glassdoor_de(known, log):
    log("Glassdoor (Germany)...")
    cards, complete = glassdoor.search("Germany", GD_QUERIES, log)
    rows = [_row(c["url"], c["title"], c["org"], c["location"], c.get("salary", ""), glassdoor.SOURCE,
                 c.get("age", ""), c.get("snippet", "")) for c in cards
            if _ok_title(c["title"]) and not NOT_DE.search(c.get("location", ""))]
    log(f"  Glassdoor (Germany): {len(rows)} relevant")
    return rows, complete
