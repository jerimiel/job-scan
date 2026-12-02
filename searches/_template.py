"""TEMPLATE for a new search. Copy to e.g. germany.py or phd_control.py, fill in, restart the app.

Each job/position you return is a dict. Required keys:
    id          unique and stable - use the ad's URL
    title       role or project title
    org         company / university / group
    bucket      one of BUCKETS below
    source      where it came from, e.g. "StepStone" - used to decide which old entries are now closed
Optional keys (shown when present):
    location, experience, education, salary, ad_language, lang_required, fit (int), sponsor,
    sponsor_entity, posted
Anything listed in EXTRA_COLUMNS (e.g. "supervisor", "deadline") is also shown as a column.
"""

LABEL = "Example search (template - not active)"
KIND = "jobs"                 # "jobs" or "phd"
LOCAL_LANGUAGE = "German"
BUCKETS = ["Apply first", "Local language required"]
BUCKET_HELP = {"Apply first": "Best matches", "Local language required": "Needs the local language"}
EXTRA_COLUMNS = []            # PhD example: ["supervisor", "deadline", "funding"]


def run(known, log):
    """known: {id: stored entry} from earlier runs - reuse its details to avoid reopening every ad.
    log(text): progress messages shown in the app.
    Return (rows, sources_completed). Only list a source as completed if it was read fully;
    entries from completed sources that are no longer listed get marked Closed."""
    rows, completed = [], []
    return rows, completed
