"""Search: entry-level engineering jobs in the Netherlands at IND recognised visa sponsors."""
from searches import nl_magnet, nl_workday, nl_extra
from searches.dedupe import dedupe

LABEL = "Netherlands - visa-sponsor jobs"
KIND = "jobs"               # "jobs" or "phd" - the app adapts its columns to this
LOCAL_LANGUAGE = "Dutch"
# Buckets the app offers as filters, in display order.
BUCKETS = ["Apply first", "English ad, Dutch required", "Dutch-language ad"]
BUCKET_HELP = {
    "Apply first": "English ad, no Dutch requirement found, employer can sponsor your visa",
    "English ad, Dutch required": "Written in English but asks for Dutch",
    "Dutch-language ad": "Ad is in Dutch - Dutch almost certainly needed",
}
EXTRA_COLUMNS = []          # e.g. ["supervisor", "deadline"] for a PhD search


def bucket(job):
    if job.get("ad_language") == "English" and job.get("lang_required") != "yes":
        return BUCKETS[0]
    if job.get("ad_language") == "English":
        return BUCKETS[1]
    return BUCKETS[2]


def run(known, log):
    """known: {id: stored job}. Returns (rows, sources_completed)."""
    rows, ok = [], []
    r, complete = nl_magnet.run(known, log)
    rows += r
    if complete:
        ok.append(nl_magnet.SOURCE)
    r, ok_wd = nl_workday.run(known, log)
    rows += r
    ok += ok_wd
    for fn in (nl_extra.lely, nl_extra.glassdoor_nl):     # Glassdoor last: other sources have fuller details
        try:
            r, complete = fn(known, log)
        except Exception as e:
            log(f"  {fn.__name__}: failed ({e}) - skipped")
            continue
        rows += r
        if complete:
            ok += sorted({x["source"] for x in r})
    rows = dedupe(rows)
    for j in rows:
        j["bucket"] = bucket(j)
    return rows, ok
