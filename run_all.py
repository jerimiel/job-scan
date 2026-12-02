"""Run both scrapers, merge, flag new roles vs. last run, write the tracker workbook.
Usage: python3 run_all.py <work_dir> [seen_urls.json]"""
import csv, json, os, subprocess, sys, datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

D = sys.argv[1] if len(sys.argv) > 1 else "."
SEEN = sys.argv[2] if len(sys.argv) > 2 else os.path.join(D, "seen_urls.json")
HERE = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today().isoformat()

subprocess.run([sys.executable, os.path.join(HERE, "scrape.py"), D], check=True)
subprocess.run([sys.executable, os.path.join(HERE, "workday.py"), D], check=True)

rows = []
for x in csv.DictReader(open(os.path.join(D, "NL_matches.csv"), encoding="utf-8")):
    x["source"] = "Magnet.me"
    x["country"] = "Netherlands"
    rows.append(x)
rows += list(csv.DictReader(open(os.path.join(D, "workday_matches.csv"), encoding="utf-8")))

seen = json.load(open(SEEN)) if os.path.exists(SEEN) else {}
first_run = not seen
for x in rows:
    x["first_seen"] = seen.get(x["url"], TODAY)
    x["new"] = "NEW" if (not first_run and x["url"] not in seen) else ""
    seen.setdefault(x["url"], TODAY)
json.dump(seen, open(SEEN, "w"), indent=0)

def bucket(x):
    if x["language"] == "English" and x["dutch_required"] != "yes":
        return "Apply first"
    if x["language"] == "English":
        return "English, local language req."
    return "Local-language roles"

A = Font(name="Arial", size=10)
H = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HF = PatternFill("solid", fgColor="1F4E78")
INP = PatternFill("solid", fgColor="FFF2CC")
NEWF = PatternFill("solid", fgColor="C6EFCE")
cols = [("New", "new", 7), ("Fit", "fit_score", 6), ("Company", "company", 20), ("Role", "title", 44),
        ("Location", "location", 16), ("Country", "country", 12), ("Experience", "experience", 20), ("Salary", "salary", 20),
        ("Local language needed", "dutch_required", 12), ("Sponsor match", "sponsor_match", 13),
        ("Sponsor / permit note", "sponsor_entity", 30), ("Source", "source", 18), ("First seen", "first_seen", 11),
        ("Link", "url", 8)]
SHEETS = ["Apply first", "English, local language req.", "Local-language roles"]

wb = Workbook()
wb.remove(wb.active)
for name in SHEETS:
    ws = wb.create_sheet(name)
    ws.append([c[0] for c in cols] + ["Status", "Notes"])
    for c in ws[1]:
        c.font, c.fill, c.alignment = H, HF, Alignment(wrap_text=True, vertical="center")
    sel = [x for x in rows if bucket(x) == name]
    sel.sort(key=lambda x: (x["new"] != "NEW", -int(x["fit_score"] or 0)))
    for x in sel:
        ws.append([x.get(k, "") if k != "fit_score" else int(x[k] or 0) for _, k, _ in cols[:-1]] + ["Open", "", ""])
        r = ws.max_row
        for c in ws[r]:
            c.font = A
        link = ws.cell(r, len(cols))
        link.hyperlink, link.font = x["url"], Font(name="Arial", size=10, color="0563C1", underline="single")
        ws.cell(r, len(cols) + 1).fill = INP
        ws.cell(r, len(cols) + 2).fill = INP
        if x["new"]:
            ws.cell(r, 1).fill = NEWF
    for i, (_, _, w) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.column_dimensions[get_column_letter(len(cols) + 1)].width = 14
    ws.column_dimensions[get_column_letter(len(cols) + 2)].width = 30
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions

m = wb.create_sheet("How this was built")
for line in [
    f"Last run: {TODAY}.",
    "Sources: (1) IND Public Register of Recognised Sponsors (Work); (2) Magnet.me engineering jobs, matched against that register;",
    "(3) company careers sites on Workday: ASML, Philips, NXP, Shell, Signify, Vanderlande, Stedin, KONE (Netherlands roles, all IND recognised sponsors);",
    "(4) KONE Finland roles. Finland has no sponsor register: the permit depends on salary (Migri 2026: EUR 3,937/month specialist, EUR 1,600/month employed person).",
    "(5) Canada roles: Enbridge, TC Energy, CAE, Magna, plus the Canadian sites of Philips, Shell, Signify, Vanderlande and KONE.",
    "    A Canadian job offer needs an LMIA from the employer (high-wage stream for these roles). Check each employer on ESDC's positive-LMIA employers list.",
    "    Co-op, student and operator/trades roles are filtered out. 'Local language needed' for Canada means French (mostly Quebec roles).",
    "Kept: entry-level (0-2 yrs, or junior/graduate title) roles in process/control, automation, mechatronics, embedded, maintenance, production, graduate/trainee.",
    "Fit = how many of your core topics appear in the job text. NEW (green) = not seen in the previous run.",
    "Local language needed: 'yes' = ad in Dutch/Finnish or asks for it; 'not stated' = English ad, no requirement found (still read the ad).",
    "Sponsor match 'probable' = matched on company name only; check the entity on the IND register.",
    "Yellow columns (Status, Notes) are yours, e.g. Applied / Rejected / Interview. They are not carried between weekly files.",
]:
    m.append([line])
    m.cell(m.max_row, 1).font = A
m.column_dimensions["A"].width = 140

out = os.path.join(D, "NL_Sponsored_Jobs_Tracker.xlsx")
wb.save(out)
counts = {n: sum(1 for x in rows if bucket(x) == n) for n in SHEETS}
new_af = [x for x in rows if x["new"] and bucket(x) == "Apply first"]
print(json.dumps({"total": len(rows), **counts, "new_apply_first": len(new_af),
                  "new_apply_first_list": [f'{x["company"]} - {x["title"]}' for x in new_af]}))
