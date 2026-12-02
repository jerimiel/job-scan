"""Shared helper: Glassdoor job search for one country (read through a real browser).

Gives title, employer, location, a short snippet and Glassdoor's salary estimate for each job.
The job page itself is on a local Glassdoor domain (glassdoor.nl/.de/.ie) that you open in your own browser.
"""
import re, time
from searches.browser import Browser

COUNTRIES = {  # name in URL, Glassdoor country id
    "Netherlands": ("netherlands", 178), "Germany": ("germany", 96), "Ireland": ("ireland", 70), "Nigeria": ("nigeria", 177),
}
SOURCE = "Glassdoor"

CARDS_JS = """() => [...document.querySelectorAll('li[data-test="jobListing"]')].map(li => {
  const q = s => { const e = li.querySelector(s); return e ? e.innerText.trim() : ''; };
  const a = li.querySelector('a[href*="job-listing"]');
  const wrap = q('[data-test="job-card-wrapper"]').split('\\n').map(x => x.trim()).filter(Boolean);
  return { url: a ? a.href.split('&')[0] : '', title: q('[data-test="job-title"]'), org: wrap[0] || '',
           location: q('[data-test="emp-location"]'), salary: q('[data-test="detailSalary"]'),
           snippet: q('[data-test="descSnippet"]'), age: q('[data-test="job-age"]') };
})"""


def search_url(country, query, page=1):
    name, cid = COUNTRIES[country]
    kw = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
    n = len(name)
    return (f"https://www.glassdoor.com/Job/{name}-{kw}-jobs-SRCH_IL.0,{n}_IN{cid}_KO{n + 1},{n + 1 + len(kw)}"
            + (f"_IP{page}" if page > 1 else "") + ".htm")


def search(country, queries, log, pages=2):
    """Returns (cards, complete). Each card: url, title, org, location, salary, snippet, age."""
    cards, complete, failed = {}, True, 0
    with Browser(log) as br:
        if not br.ok:
            return [], False
        for q in queries:
            for page in range(1, pages + 1):
                h = br.load(search_url(country, q, page), wait=3)
                if h is None:
                    failed += 1
                    complete = False
                    break
                got = br.js(CARDS_JS) or []
                new = 0
                for c in got:
                    if c.get("url") and c.get("title") and c["url"] not in cards:
                        c["salary"] = c.get("salary", "").replace("\xa0", " ").replace("(Glassdoor est.)", "(est.)")
                        cards[c["url"]] = c
                        new += 1
                if new < 10:
                    break
                time.sleep(2)
            time.sleep(1.5)
    log(f"  Glassdoor ({country}): {len(cards)} listings from {len(queries)} searches"
        + (f" ({failed} searches blocked)" if failed else ""))
    return list(cards.values()), complete
