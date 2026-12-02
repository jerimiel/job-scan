"""Search: entry-level engineering jobs in Germany (EU Blue Card route - any employer can hire you)."""
from searches import de_ba, smartrecruiters, de_extra
from searches.dedupe import dedupe

LABEL = "Germany - EU Blue Card jobs"
KIND = "jobs"
LOCAL_LANGUAGE = "German"
BUCKETS = ["Apply first", "English ad, German required", "German-language ad"]
BUCKET_HELP = {
    "Apply first": "English ad, no German requirement found",
    "English ad, German required": "Written in English but asks for German",
    "German-language ad": "Ad is in German - German almost certainly needed",
}
EXTRA_COLUMNS = ["blue_card_pay"]   # does the advertised salary meet the 2026 Blue Card minimum (EUR 45,934)?

SMARTRECRUITERS = [("BoschGroup", "Bosch")]


def bucket(job):
    if job.get("ad_language") == "English" and job.get("lang_required") != "yes":
        return BUCKETS[0]
    if job.get("ad_language") == "English":
        return BUCKETS[1]
    return BUCKETS[2]


def run(known, log):
    rows, ok = [], []
    r, complete = de_ba.run(known, log)
    rows += r
    if complete:
        ok.append(de_ba.SOURCE)
    log("Reading company careers sites...")
    for cid, name in SMARTRECRUITERS:
        r, complete = smartrecruiters.run_company(cid, name, "de", "German", de_ba.GERMAN_REQ, known, log)
        rows += r
        if complete:
            ok.append(f"{name} careers site")
    for fn in (de_extra.stepstone, de_extra.glassdoor_de):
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
        j.setdefault("extra", {}).setdefault("blue_card_pay", "not stated")
        j["bucket"] = bucket(j)
    return rows, ok
