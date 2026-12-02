"""Shared logic for PhD searches: topic relevance, what the application asks for, deadline, location."""
import re, time
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126 Safari/537.36"}


def get(url, as_json=False, params=None, headers=None):
    h = dict(UA, **(headers or {}))
    for i in range(3):
        try:
            r = requests.get(url, params=params, headers=h, timeout=40)
            if r.status_code == 200:
                return r.json() if as_json else r.text
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def html_text(h):
    s = BeautifulSoup(h or "", "html.parser")
    for t in s(["script", "style", "nav", "footer", "header", "noscript"]):
        t.decompose()
    return " ".join(s.stripped_strings)


# ---------- is it a PhD? ----------
PHD = re.compile(r"\bph\.?\s?d\b|doctoral|doctorate|promovendus|promotieplaats|doktorand|studentship|"
                 r"early[- ]stage researcher|doctoral candidate|dottorato|doctorant|th[eè]se de doctorat", re.I)
NOT_PHD = re.compile(r"\b(post-?doc|postdoctoral|post[- ]?phd|senior researcher|phd required|professor|lecturer|tenure|research fellow|research associate|"
                     r"research assistant|engineer\b(?!ing)|technician|manager|internship|master'?s? (thesis|project)|"
                     r"exjobb|examensarbete|bachelor)", re.I)

# ---------- is it in your field? ----------
STRONG = re.compile(
    r"control engineering|control systems?|control theory|automatic control|feedback control|systems? and control|"
    r"model predictive|\bMPC\b|optimal control|robust control|nonlinear control|adaptive control|stochastic control|"
    r"data[- ]driven control|learning[- ]based control|safe control|predictive control|distributed control|"
    r"networked control|control of (robot|autonomous|vehicle|power|energy|grid|drone|uav|manipulator|legged|soft robot)|"
    r"system identification|systemidentifi|identification of dynamical|state estimation|kalman|observer design|"
    r"estimation and control|control and (estimation|optimi[sz]ation|learning|identification)|"
    r"dynamical systems?|motion control|controller (design|synthesis)|control design|control algorithms?|"
    r"(design|modell?ing|monitoring|planning|estimation|optimi[sz]ation),? and control|converter control|"
    r"prognostics|predictive maintenance|condition monitoring|"
    r"reinforcement learning (for|and) control|mechatronic|cyber[- ]physical|multi-?agent systems?|"
    r"autonomous systems?|autonoma (system|multiagent)|multiagentsystem|"
    r"reglerteknik|reglersystem|regelungstechnik|regeltechniek|regelsystemen|systeem- en regeltechniek|"
    r"automatique|commande (optimale|robuste|pr[ée]dictive)", re.I)
OFF_TOPIC = re.compile(r"quality control|pest control|weed|infection control|vector control|disease control|access control|"
                       r"financial control|crossover control|tumou?r|cancer|gene (expression|regulation)|"
                       r"birth control|arms control|social control|border control", re.I)


# Your other areas. Optimisation only counts in an engineering context (not finance / pure ML).
OPTIM = re.compile(r"optimi[sz]ation|optimal design|design optimi[sz]|topology optimi[sz]|shape optimi[sz]|"
                   r"multi-?disciplinary design|\bMDO\b|operations research|mixed[- ]integer|convex optimi[sz]|"
                   r"scheduling|trajectory optimi[sz]|energy management|optimi[sz]ation under uncertainty", re.I)
PRODUCT = re.compile(r"product development|product design|engineering design|design engineering|design methodolog|"
                     r"new product|integrated product|design for (manufactur|assembly|x)|\bDfX\b|systems engineering|"
                     r"model-based systems engineering|\bMBSE\b|requirements engineering|"
                     r"human-centred design|design science", re.I)
MECHA = re.compile(r"mechatronic|robot|precision engineering|motion systems?|servo|electro-?mechanical|"
                   r"high-tech systems|embedded control|drive systems?|vehicle dynamics|exoskeleton|"
                   r"micro-?electromechanical|\bMEMS\b|smart machines?|industrial automation|factory automation", re.I)
ENG_CTX = re.compile(r"engineering|mechanical|electrical|energy|power|manufactur|robot|vehicle|aerospace|structur|"
                     r"process|chemical|industrial|mechatron|system|machine|device", re.I)
TOPICS = [("Control / system ID", STRONG), ("Optimisation", OPTIM), ("Mechatronics", MECHA),
          ("Product development", PRODUCT)]


def topic_hits(title, text):
    """{topic: set of matched terms} for the title and the full text."""
    out = {}
    eng = bool(ENG_CTX.search(title + " " + text))
    for name, rx in TOPICS:
        if name == "Optimisation" and not eng:
            continue
        t = set(m.group(0).lower() for m in rx.finditer(title))
        x = set(m.group(0).lower() for m in rx.finditer(text))
        out[name] = (t, x)
    return out


def relevance(title, text):
    """0 = not your field. Higher = more of your topics in the ad."""
    hits = topic_hits(title, text)
    in_title = any(t for t, _ in hits.values())
    all_terms = set().union(*[t | x for t, x in hits.values()]) if hits else set()
    if OFF_TOPIC.search(title) and not in_title:
        return 0
    if (in_title or len(all_terms) >= 3) and topics(title, text):
        return len(all_terms)
    return 0


def topics(title, text):
    """Which of your areas the ad is about, strongest first, e.g. 'Control / system ID, Optimisation'."""
    hits = topic_hits(title, text)
    score = {k: 3 * len(t) + len(x) for k, (t, x) in hits.items() if t or len(x) >= 2}
    return ", ".join(sorted(score, key=score.get, reverse=True))


# ---------- what the application asks for -> your 4 categories ----------
CATEGORIES = [
    "1 - CV + motivation letter",
    "2 - Needs referees",
    "3 - Needs finished thesis",
    "4 - Needs publications",
    "Check the ad",
]
CATEGORY_HELP = {
    CATEGORIES[0]: "Only CV, motivation letter (and transcripts/degree) asked for",
    CATEGORIES[1]: "Asks for reference letters or referee contacts",
    CATEGORIES[2]: "Asks for your master's thesis, or a completed master's when you apply",
    CATEGORIES[3]: "Asks for a publication list / published papers / publication record",
    CATEGORIES[4]: "Couldn't read the application requirements - open the ad",
}
DOCS = re.compile(r"\bCV\b|curriculum vitae|r[ée]sum[ée]|cover(ing)? letter|motivation(al)? letter|letter of motivation|"
                  r"personal statement|statement of (purpose|motivation|interest)|research statement|transcripts?|"
                  r"personligt brev|motivatiebrief|anschreiben|lebenslauf", re.I)
OPTIONAL = re.compile(r"if (any|applicable|available)|optional|where available|if you have", re.I)
PUBS = re.compile(r"(list of|record of|track record (of|in)|peer[- ]reviewed|first[- ]author(ed)?|scientific) publications?|"
                  r"publication (list|record)|published (papers?|articles?|work)|publications in (international |peer|leading|top)|"
                  r"publikationslista|publicatielijst", re.I)
THESIS = re.compile(r"(copy|pdf|abstract|summary|draft|electronic version) of (your |the )?((master'?s?|msc|m\.sc\.?|diploma) )?thesis|"
                    r"(master'?s?|msc|m\.sc\.?|diploma|degree) thesis|examensarbete|scriptie|"
                    r"(must|should|need to) (have|hold) (already )?(completed|obtained|been awarded|finished) (a|an|your|the) master|"
                    r"completed master'?s degree (at the time of|when) (application|applying)|"
                    r"(master'?s? )?degree certificate|copy of (your )?(master'?s? )?(degree|diploma)", re.I)
REFEREES = re.compile(r"(letters?|names?|contact (details|information)|e-?mail addresses|contacts?) (of|for) "
                      r"(two|three|2|3|one or two|two or three|at least (one|two|2)|up to (two|three))?\s*(academic |professional )?"
                      r"(references?|referees?|recommenders?)|reference letters?|recommendation letters?|"
                      r"letters? of (recommendation|reference|support)|\breferees?\b|referenser|referenties|"
                      r"(two|three|2|3) references", re.I)


def _hits(rx, text):
    out = []
    for m in rx.finditer(text):
        around = text[max(0, m.start() - 60): m.end() + 60]
        if not OPTIONAL.search(around):
            out.append(m.group(0))
    return out


def categorise(text):
    """Returns (category, what it asks for)."""
    if not text or len(text) < 300:
        return CATEGORIES[4], ""
    asks = []
    pubs, thesis, refs = _hits(PUBS, text), _hits(THESIS, text), _hits(REFEREES, text)
    docs = DOCS.search(text)
    # 'thesis' alone is too common ("PhD thesis") - only count master's-level or submission phrasing
    thesis = [t for t in thesis if not re.search(r"\b(ph\.?d|doctoral)\b", t, re.I)]
    if refs:
        asks.append("referees")
    if thesis:
        asks.append("thesis/degree")
    if pubs:
        asks.append("publications")
    if pubs:
        cat = CATEGORIES[3]
    elif thesis:
        cat = CATEGORIES[2]
    elif refs:
        cat = CATEGORIES[1]
    elif docs:
        cat = CATEGORIES[0]
    else:   # the ad doesn't say what to send - usually "apply via the university's online system"
        return CATEGORIES[4], "not listed in the ad"
    return cat, ", ".join(asks) or "CV + letter"


# ---------- deadline ----------
MONTHS = ("january|february|march|april|may|june|july|august|september|october|november|december|"
          "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec")
DATE = (rf"(\d{{1,2}}(?:st|nd|rd|th)?\.?\s+(?:{MONTHS})\.?,?\s+\d{{4}}|(?:{MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|"
        r"\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4})")
DEADLINE = re.compile(rf"(deadline|apply (by|before|no later than)|closing date|closes|application period ends|last day|"
                      rf"applications? (must be|should be)? ?(received|submitted) (by|before)|sista ansökningsdag|"
                      rf"sluitingsdatum|bewerbungsschluss|until)[^.\n]{{0,40}}?{DATE}", re.I)


def deadline(text):
    m = DEADLINE.search(text or "")
    return m.group(m.lastindex) if m else ""


# ---------- where ----------
EUROPE = ["Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czech", "Denmark", "Estonia", "Finland", "France",
          "Germany", "Greece", "Hungary", "Iceland", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
          "Netherlands", "Norway", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
          "Switzerland", "United Kingdom", "UK", "England", "Scotland", "Wales", "Europe"]
REGION_OK = EUROPE + ["Australia"]
CITY_COUNTRY = {  # common control-group cities, for posts that only name the city
    "delft": "Netherlands", "eindhoven": "Netherlands", "twente": "Netherlands", "enschede": "Netherlands",
    "groningen": "Netherlands", "leuven": "Belgium", "ghent": "Belgium", "zurich": "Switzerland",
    "zürich": "Switzerland", "lausanne": "Switzerland", "epfl": "Switzerland", "eth ": "Switzerland",
    "stockholm": "Sweden", "kth": "Sweden", "lund": "Sweden", "uppsala": "Sweden", "linköping": "Sweden",
    "chalmers": "Sweden", "trondheim": "Norway", "ntnu": "Norway", "copenhagen": "Denmark", "dtu": "Denmark",
    "aalborg": "Denmark", "aalto": "Finland", "stuttgart": "Germany", "munich": "Germany", "tum ": "Germany",
    "aachen": "Germany", "karlsruhe": "Germany", "kit ": "Germany", "berlin": "Germany", "freiburg": "Germany",
    "cambridge": "United Kingdom", "oxford": "United Kingdom", "imperial college": "United Kingdom",
    "sheffield": "United Kingdom", "manchester": "United Kingdom", "bristol": "United Kingdom",
    "grenoble": "France", "toulouse": "France", "paris": "France", "milan": "Italy", "politecnico": "Italy",
    "padova": "Italy", "pisa": "Italy", "sevilla": "Spain", "seville": "Spain", "barcelona": "Spain",
    "vienna": "Austria", "linz": "Austria", "graz": "Austria", "prague": "Czech",
    "sydney": "Australia", "melbourne": "Australia", "newcastle, australia": "Australia", "monash": "Australia",
    "canberra": "Australia", "anu": "Australia", "brisbane": "Australia", "adelaide": "Australia", "perth": "Australia",
}
NOT_REGION = re.compile(r"\b(USA|United States|U\.S\.|Canada|China|Hong Kong|Singapore|Japan|Korea|India|Taiwan|"
                        r"Saudi|UAE|Qatar|Israel|Brazil|Mexico)\b")


def find_country(text):
    for c in REGION_OK:
        if re.search(rf"\b{re.escape(c)}\b", text):
            return "United Kingdom" if c in ("UK", "England", "Scotland", "Wales") else c
    low = text.lower()
    for k, c in CITY_COUNTRY.items():
        if k in low:
            return c
    return ""


HOME_ONLY = re.compile(r"(only|solely) (open|available) to (uk|home)|home (fee|student)s? only|uk (students|nationals) only|"
                       r"(must|need to) (qualify for|be eligible for) home fee|international (students|applicants) "
                       r"(are|will be) not eligible|not available to international", re.I)


def eligibility(text):
    return "UK/home students only" if HOME_ONLY.search(text or "") else ""


def assess(title, text, base):
    """Fill in the PhD fields on a row dict from the ad text."""
    cat, asks = categorise(text)
    base.update({
        "bucket": cat,
        "fit": relevance(title, text),
        "experience": "",
        "lang_required": "",
        "ad_language": "English",
        "extra": dict(base.get("extra", {}), deadline=deadline(text), asks_for=asks,
                      eligibility=eligibility(text), topic=topics(title, text)),
    })
    return base


KEEP = ("id", "title", "org", "location", "experience", "education", "salary", "ad_language", "lang_required",
        "fit", "sponsor", "sponsor_entity", "source", "posted", "bucket")


def from_known(k):
    """Rebuild a row from a stored entry (so known ads aren't re-opened)."""
    import json
    row = {key: k.get(key, "") for key in KEEP}
    try:
        row["extra"] = json.loads(k.get("extra") or "{}")
    except ValueError:
        row["extra"] = {}
    return row
