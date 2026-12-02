"""Search: PhD positions in control, system modelling & identification (and their applications), Europe + Australia."""
from searches import phd_common as pc, phd_sources as ps

LABEL = "PhD - Control, optimisation, mechatronics & product dev"
KIND = "phd"
LOCAL_LANGUAGE = None
BUCKETS = pc.CATEGORIES
BUCKET_HELP = pc.CATEGORY_HELP
EXTRA_COLUMNS = ["topic", "deadline", "asks_for", "country", "eligibility"]

SOURCES = [  # (function, source names it reports) - order: cheapest first
    ps.academictransfer, ps.eth, ps.epfl, ps.varbi, ps.ntnu, ps.jobsacuk, ps.academicpositions, ps.statespace,
    ps.euraxess,
]


def run(known, log):
    rows, ok = [], []
    for fn in SOURCES:
        try:
            r, complete = fn(known, log)
        except Exception as e:  # one broken source must not stop the others
            log(f"  {fn.__name__}: failed ({e}) - skipped")
            continue
        rows += r
        if complete is True:
            ok += sorted({x["source"] for x in r}) or []
        elif isinstance(complete, list):
            ok += complete
    # same position on several sites: keep one, preferring the university's own listing over EURAXESS
    import re
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())[:60]
    # sources with the full ad text first (their category is more reliable), short feeds and EURAXESS last
    rank = {"AcademicPositions": 0, "AcademicTransfer (NL)": 0, "ETH Zurich": 0, "EPFL": 0, "jobs.ac.uk": 1,
            "NTNU (Jobbnorge)": 1, "EURAXESS": 3}
    rows.sort(key=lambda j: rank.get(j.get("source"), 2))
    seen, unique = set(), []
    for j in rows:
        k = norm(j.get("title", ""))
        if k in seen:
            continue
        seen.add(k)
        unique.append(j)
    rows = unique
    for j in rows:
        j.setdefault("extra", {})
        if j.get("bucket") not in BUCKETS:
            j["bucket"] = BUCKETS[-1]
        j["sponsor"] = j["extra"].get("eligibility", "")
    return rows, ok
