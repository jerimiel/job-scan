"""SQLite store for all searches, merge logic, and Excel export."""
import datetime, io, json, os, sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
DB_PATH = os.path.join(DATA, "jobs.db")
os.makedirs(DATA, exist_ok=True)

SCRAPED = ["title", "org", "location", "experience", "education", "salary", "ad_language", "lang_required",
           "fit", "sponsor", "sponsor_entity", "source", "posted", "bucket", "extra"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    search TEXT NOT NULL, id TEXT NOT NULL,
    title TEXT, org TEXT, location TEXT, experience TEXT, education TEXT, salary TEXT,
    ad_language TEXT, lang_required TEXT, fit INTEGER DEFAULT 0, sponsor TEXT, sponsor_entity TEXT,
    source TEXT, posted TEXT, bucket TEXT, extra TEXT DEFAULT '{}',
    first_seen TEXT, last_seen TEXT, first_run INTEGER,
    list_status TEXT DEFAULT 'open',          -- open | closed (no longer listed)
    applied INTEGER DEFAULT 0, applied_date TEXT, notes TEXT DEFAULT '',
    PRIMARY KEY (search, id)
);
CREATE TABLE IF NOT EXISTS runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT, search TEXT, mode TEXT,
    started TEXT, finished TEXT, status TEXT,
    added INTEGER DEFAULT 0, kept INTEGER DEFAULT 0, closed INTEGER DEFAULT 0, message TEXT
);
"""


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def today():
    return datetime.date.today().isoformat()


def connect():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


# ---------- runs ----------
def start_run(search, mode):
    with connect() as con:
        cur = con.execute("INSERT INTO runs (search, mode, started, status) VALUES (?,?,?, 'running')",
                          (search, mode, now()))
        return cur.lastrowid


def finish_run(run_id, status, added=0, kept=0, closed=0, message=""):
    with connect() as con:
        con.execute("UPDATE runs SET finished=?, status=?, added=?, kept=?, closed=?, message=? WHERE run_id=?",
                    (now(), status, added, kept, closed, message, run_id))


def last_run(search, only_ok=True):
    with connect() as con:
        q = "SELECT * FROM runs WHERE search=?" + (" AND status='ok'" if only_ok else "") + " ORDER BY run_id DESC LIMIT 1"
        r = con.execute(q, (search,)).fetchone()
        return dict(r) if r else None


# ---------- jobs ----------
def known_jobs(search):
    with connect() as con:
        return {r["id"]: dict(r) for r in con.execute("SELECT * FROM jobs WHERE search=?", (search,))}


def clear(search, keep_applied=True):
    with connect() as con:
        if keep_applied:
            con.execute("DELETE FROM jobs WHERE search=? AND applied=0", (search,))
        else:
            con.execute("DELETE FROM jobs WHERE search=?", (search,))


def merge(search, rows, sources_ok, run_id):
    """Add new jobs, refresh existing ones (keeping notes/applied), mark ones no longer listed as closed.
    Closing only applies to sources that were read completely this run."""
    d = today()
    added = kept = closed = 0
    seen = set()
    with connect() as con:
        existing = {r["id"]: dict(r) for r in con.execute("SELECT id, list_status FROM jobs WHERE search=?", (search,))}
        for j in rows:
            jid = j["id"]
            if jid in seen:
                continue
            seen.add(jid)
            vals = {k: j.get(k, "") for k in SCRAPED}
            vals["fit"] = int(vals["fit"] or 0)
            vals["extra"] = json.dumps(j.get("extra", {}) or {})
            if jid in existing:
                sets = ", ".join(f"{k}=?" for k in SCRAPED)
                con.execute(f"UPDATE jobs SET {sets}, last_seen=?, list_status='open' WHERE search=? AND id=?",
                            [vals[k] for k in SCRAPED] + [d, search, jid])
                kept += 1
            else:
                cols = ["search", "id"] + SCRAPED + ["first_seen", "last_seen", "first_run", "list_status"]
                con.execute(f"INSERT INTO jobs ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                            [search, jid] + [vals[k] for k in SCRAPED] + [d, d, run_id, "open"])
                added += 1
        for jid, r in existing.items():
            if jid in seen or r["list_status"] == "closed":
                continue
            src = con.execute("SELECT source FROM jobs WHERE search=? AND id=?", (search, jid)).fetchone()["source"]
            if src in sources_ok:
                con.execute("UPDATE jobs SET list_status='closed' WHERE search=? AND id=?", (search, jid))
                closed += 1
    return added, kept, closed


def load(search):
    """All entries for a search as a list of dicts, with extra fields expanded and an is_new flag."""
    lr = last_run(search)
    new_run = lr["run_id"] if lr else None
    with connect() as con:
        out = []
        for r in con.execute("SELECT * FROM jobs WHERE search=?", (search,)):
            r = dict(r)
            try:
                r.update(json.loads(r.pop("extra") or "{}"))
            except ValueError:
                pass
            r["is_new"] = bool(new_run is not None and r["first_run"] == new_run)
            out.append(r)
        return out


def update_user_fields(search, jid, applied=None, notes=None):
    with connect() as con:
        if applied is not None:
            con.execute("UPDATE jobs SET applied=?, applied_date=? WHERE search=? AND id=?",
                        (1 if applied else 0, today() if applied else None, search, jid))
        if notes is not None:
            con.execute("UPDATE jobs SET notes=? WHERE search=? AND id=?", (notes, search, jid))


# ---------- Excel export ----------
def export_xlsx(search, label, buckets, extra_cols=()):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    rows = load(search)
    A = Font(name="Arial", size=10)
    H = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    HF = PatternFill("solid", fgColor="1F4E78")
    NEWF = PatternFill("solid", fgColor="C6EFCE")
    cols = [("New", lambda r: "NEW" if r["is_new"] else "", 7), ("Fit", lambda r: r["fit"], 6),
            ("Category", lambda r: r["bucket"], 24), ("Organisation", lambda r: r["org"], 22),
            ("Role", lambda r: r["title"], 44), ("Location", lambda r: r["location"], 16),
            ("Experience", lambda r: r["experience"], 20)]
    cols += [(("Pay / month" if c.startswith("pay") else c.replace("_link", "").replace("_", " ").capitalize()),
              (lambda r, c=c: r.get(c, "")), 18) for c in extra_cols]
    cols += [("Local language needed", lambda r: r["lang_required"], 14), ("Source", lambda r: r["source"], 20),
             ("First seen", lambda r: r["first_seen"], 11), ("Applied on", lambda r: r["applied_date"] or "", 11),
             ("Notes", lambda r: r["notes"] or "", 40), ("Link", lambda r: r["id"], 10)]
    order = {b: i for i, b in enumerate(buckets)}
    sheets = [("To apply", [r for r in rows if r["list_status"] == "open" and not r["applied"]]),
              ("Applied", [r for r in rows if r["applied"]]),
              ("Closed", [r for r in rows if r["list_status"] == "closed" and not r["applied"]])]
    wb = Workbook()
    wb.remove(wb.active)
    for name, sel in sheets:
        ws = wb.create_sheet(name)
        ws.append([c[0] for c in cols])
        for c in ws[1]:
            c.font, c.fill, c.alignment = H, HF, Alignment(wrap_text=True, vertical="center")
        sel.sort(key=lambda r: (order.get(r["bucket"], 99), not r["is_new"], -(r["fit"] or 0)))
        for r in sel:
            ws.append([f(r) for _, f, _ in cols[:-1]] + ["Open"])
            n = ws.max_row
            for c in ws[n]:
                c.font = A
            ln = ws.cell(n, len(cols))
            ln.hyperlink, ln.font = r["id"], Font(name="Arial", size=10, color="0563C1", underline="single")
            if r["is_new"]:
                ws.cell(n, 1).fill = NEWF
        for i, (_, _, w) in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "E2"
        ws.auto_filter.ref = ws.dimensions
    info = wb.create_sheet("About")
    for line in [f"{label} - exported {now()}",
                 "To apply = still listed and not marked applied. Applied = you ticked it in the app. "
                 "Closed = no longer listed on the source site.",
                 "This file is an export. Edit notes and Applied ticks in the JobScan app, then export again."]:
        info.append([line])
        info.cell(info.max_row, 1).font = A
    info.column_dimensions["A"].width = 120
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def write_export_file(search, label, buckets, extra_cols=()):
    """Save the export next to the app. Returns path, or None if Excel has the file open."""
    path = os.path.join(DATA, f"{search}_jobs.xlsx")
    try:
        with open(path, "wb") as f:
            f.write(export_xlsx(search, label, buckets, extra_cols))
        return path
    except PermissionError:
        return None
