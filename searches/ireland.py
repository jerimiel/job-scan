"""Search: entry-level engineering jobs in Ireland (Critical Skills Employment Permit route).

Engineering roles are on Ireland's Critical Skills list; the employer applies for the permit.
2026 minimum salary with a relevant degree: EUR 40,904. There is no public register of sponsoring
employers. Sources: careers sites of large engineering / med-tech / semiconductor employers (all hire on
permits routinely), plus gradireland, Jobs.ie and Glassdoor for every other employer - smaller firms may
not be set up to sponsor, so ask early.
"""
import re
from searches import workday, ie_extra
from searches.dedupe import dedupe

# Roles that won't qualify for a Critical Skills permit (not degree-level / on the ineligible list)
NOT_ELIGIBLE = re.compile(r"\b(operator|apprentice|apprenticeship|team member|fitter|reviewer|contract)\b", re.I)

LABEL = "Ireland - Critical Skills permit jobs"
KIND = "jobs"
LOCAL_LANGUAGE = None      # ads are in English - no language column
BUCKETS = ["Entry-level", "Experience not stated"]
BUCKET_HELP = {
    "Entry-level": "Junior/graduate title, or the ad asks for 2 years or less",
    "Experience not stated": "No experience level given - open the ad to check",
}
EXTRA_COLUMNS = []

# (company, tenant, Workday data centre, site) - add more employers here
COMPANIES = [
    ("Intel", "intel", "wd1", "External"),
    ("Analog Devices", "analogdevices", "wd1", "External"),
    ("Stryker", "stryker", "wd1", "StrykerCareers"),
    ("Medtronic", "medtronic", "wd1", "MedtronicCareers"),
    ("Abbott", "abbott", "wd5", "abbottcareers"),
    ("Johnson & Johnson", "jj", "wd5", "JJ"),
    ("Takeda", "takeda", "wd502", "external"),
    ("Eli Lilly", "lilly", "wd115", "CMP"),
    ("Pfizer", "pfizer", "wd1", "PfizerCareers"),
    ("Roquette", "roquette", "wd3", "External"),
    ("Ipsen", "ipsen", "wd103", "ipsen_careers"),
]


def bucket(job):
    exp = job.get("experience", "")
    if exp.startswith("junior") or exp.startswith("min 0") or exp.startswith("min 1") or exp.startswith("min 2"):
        return BUCKETS[0]
    return BUCKETS[1]


def run(known, log):
    log("Reading company careers sites (Ireland)...")
    rows, ok = [], []
    for name, tenant, wd, site in COMPANIES:
        r, complete = workday.run_company(name, tenant, wd, site, "Ireland", known, log,
                                          exclude_locations=("Northern Ireland", "Belfast"))
        rows += [j for j in r if not NOT_ELIGIBLE.search(j["title"])]
        if complete:
            ok.append(f"{name} careers site")
    for fn in (ie_extra.gradireland, ie_extra.jobsie, ie_extra.glassdoor_ie):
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
        j["sponsor"] = "Critical Skills permit (employer applies)"
        j["bucket"] = bucket(j)
    return rows, ok
