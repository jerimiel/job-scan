"""JobScan - view, track and refresh job / PhD searches.  Start with:  streamlit run app.py"""
import os, subprocess, sys, time
import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import store  # noqa: E402
from searches import all_searches  # noqa: E402
import run_search  # noqa: E402  (for lock/log paths)

st.set_page_config(page_title="JobScan", page_icon="🔎", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 1.6rem; padding-bottom: 1rem;}
div[data-testid="stMetricValue"] {font-size: 1.6rem;}
</style>""", unsafe_allow_html=True)

SEARCHES = all_searches()
if not SEARCHES:
    st.error("No searches found in the searches folder.")
    st.stop()

# ---------------- sidebar: choose search ----------------
with st.sidebar:
    st.title("🔎 JobScan")
    keys = list(SEARCHES)
    want = st.query_params.get("search")
    key = st.selectbox("Search", keys, index=keys.index(want) if want in keys else 0,
                       format_func=lambda k: SEARCHES[k].LABEL)
    st.query_params["search"] = key   # the address bar now opens this search directly (bookmarkable)
mod = SEARCHES[key]
buckets = list(mod.BUCKETS)
extra_cols = list(getattr(mod, "EXTRA_COLUMNS", []))
lang = getattr(mod, "LOCAL_LANGUAGE", None)   # None = no language column (e.g. Ireland, UK)


def console_error(k):
    """If the search process crashed before it could log anything, return its error text."""
    try:
        with open(os.path.join(os.path.dirname(run_search.log_path(k)), f"{k}_console.log"), encoding="utf-8") as f:
            txt = f.read()
        return txt[-1500:] if "Traceback" in txt else ""
    except OSError:
        return ""


def is_running(k):
    lock, log = run_search.lock_path(k), run_search.log_path(k)
    if os.path.exists(lock) and console_error(k):
        os.remove(lock)
        return False
    return run_search.is_running(k)


def launch(k, rebuild=False, wipe_applied=False):
    args = [sys.executable, os.path.join(HERE, "run_search.py"), k, "--from-app"]
    if rebuild:
        args.append("--rebuild")
    if wipe_applied:
        args.append("--wipe-applied")
    # make sure the log exists immediately so the app shows "running" straight away
    with open(run_search.log_path(k), "w", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S") + "  starting...\n")
    with open(run_search.lock_path(k), "w") as f:
        f.write("{}")
    flags = 0x08000000 if sys.platform.startswith("win") else 0  # CREATE_NO_WINDOW
    console = open(os.path.join(os.path.dirname(run_search.log_path(k)), f"{k}_console.log"), "w", encoding="utf-8")
    subprocess.Popen(args, cwd=HERE, stdout=console, stderr=subprocess.STDOUT, creationflags=flags)


# ---------------- sidebar: run controls ----------------
with st.sidebar:
    st.divider()
    st.subheader("Search again")
    running = is_running(key)
    lr = store.last_run(key)
    if lr:
        st.caption(f"Last search: {lr['finished'][:16].replace('T', ' ')}  \n{lr['message']}")
    else:
        st.caption("Not searched yet.")

    if st.button("Update list", type="primary", width="stretch", disabled=running,
                 help="Keeps everything you already have, adds new roles, marks roles that disappeared as Closed."):
        launch(key)
        st.rerun()

    with st.expander("Clear and start over"):
        st.caption("Deletes the current list and searches from scratch. Notes on deleted entries are lost.")
        wipe = st.checkbox("Also delete my Applied records", value=False)
        sure = st.checkbox("Yes, clear the list")
        if st.button("Clear and rebuild", disabled=running or not sure, width="stretch"):
            launch(key, rebuild=True, wipe_applied=wipe)
            st.rerun()

    st.divider()
    st.download_button("Download Excel", data=store.export_xlsx(key, mod.LABEL, buckets, extra_cols),
                       file_name=f"{key}_jobs_{store.today()}.xlsx", width="stretch",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@st.fragment(run_every=3)
def progress_panel():
    if is_running(key):
        st.session_state["was_running"] = True
        st.info("Searching... this takes about 5-20 minutes. You can keep using the app.", icon="⏳")
        try:
            with open(run_search.log_path(key), encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError:
            lines = []
        st.code("\n".join(lines[-12:]) or "starting...", language=None)
    elif st.session_state.pop("was_running", False):
        st.rerun()  # finished: reload the whole page with the new results


with st.sidebar:
    progress_panel()
    failed = store.last_run(key, only_ok=False)
    if failed and failed["status"] == "failed" and not is_running(key):
        st.error(f"Last search failed: {failed['message']}")
    err = console_error(key)
    if err and not is_running(key):
        st.error("The search could not start:")
        st.code(err, language=None)

# ---------------- data ----------------
rows = store.load(key)
df = pd.DataFrame(rows)
if df.empty:
    st.header(mod.LABEL)
    st.info("Nothing here yet. Click **Update list** in the sidebar to run the first search.")
    st.stop()

df["fit"] = df["fit"].fillna(0).astype(int)
df["applied"] = df["applied"].fillna(0).astype(bool)
df["notes"] = df["notes"].fillna("")
df["new"] = df["is_new"].map(lambda v: "NEW" if v else "")
open_df = df[(df.list_status == "open") & (~df.applied)]
applied_df = df[df.applied]
closed_df = df[(df.list_status == "closed") & (~df.applied)]

st.header(mod.LABEL)
m1, m2, m3, m4 = st.columns(4)
m1.metric(f"{buckets[0]}", int((open_df.bucket == buckets[0]).sum()))
m2.metric("New in last search", int(open_df["is_new"].sum()))
m3.metric("Applied", len(applied_df))
m4.metric("Closed (no longer listed)", len(closed_df))

# ---------------- table helpers ----------------
BASE_COLS = {
    "applied": st.column_config.CheckboxColumn("Applied", help="Tick when you've applied - it moves to the Applied tab",
                                               width=70),
    "new": st.column_config.TextColumn("", width=45),
    "fit": st.column_config.NumberColumn("Fit", format="%d", width=50,
                                         help="How many of your core topics appear in the ad"),
    "org": st.column_config.TextColumn("Organisation", width=140),
    "title": st.column_config.TextColumn("Role", width=290),
    "location": st.column_config.TextColumn("Location", width=110),
    "experience": st.column_config.TextColumn("Experience", width=130),
    "lang_required": st.column_config.TextColumn(f"{lang or 'Language'} needed", width=100),
    "id": st.column_config.LinkColumn("Ad", display_text="Open ↗", width=70),
    "notes": st.column_config.TextColumn("Notes", width=230, help="Double-click to type - saved automatically"),
    "first_seen": st.column_config.DateColumn("Found", format="D MMM", width="small"),
    "applied_date": st.column_config.DateColumn("Applied on", format="D MMM YYYY", width="small"),
    "source": st.column_config.TextColumn("Source", width="small"),
    "bucket": st.column_config.TextColumn("Category", width=170),
    "list_status": st.column_config.TextColumn("Still listed?", width=100),
}
for c in extra_cols:
    if c.endswith("_link"):
        BASE_COLS[c] = st.column_config.LinkColumn(c[:-5].replace("_", " ").capitalize(), display_text="Salaries ↗",
                                                   width=90, help="Search this employer on Glassdoor")
    elif c.startswith("pay"):
        BASE_COLS[c] = st.column_config.TextColumn("Pay / month", width=170)
    else:
        BASE_COLS[c] = st.column_config.TextColumn(c.replace("_", " ").capitalize(), width=130)


def editor(view, cols, editable, tag):
    """Editable table; ticks and notes are written to the database as soon as they change."""
    view = view.reset_index(drop=True)
    for c in ("first_seen", "applied_date"):
        if c in cols:
            view[c] = pd.to_datetime(view[c], errors="coerce")
    ver = st.session_state.get(f"ver_{tag}", 0)
    ek = f"ed_{key}_{tag}_{ver}"

    def save():
        changes = st.session_state[ek]["edited_rows"]
        for i, ch in changes.items():
            jid = view.loc[int(i), "id"]
            store.update_user_fields(key, jid, applied=ch.get("applied"), notes=ch.get("notes"))
        # rebuild the table after every save so row positions never go stale
        st.session_state[f"ver_{tag}"] = ver + 1
        if any("applied" in ch for ch in changes.values()):
            st.toast("Moved to Applied" if any(ch.get("applied") for ch in changes.values()) else "Moved back")
        elif changes:
            st.toast("Note saved")

    st.data_editor(view[cols], key=ek, on_change=save, hide_index=True, width="stretch",
                   column_config={c: BASE_COLS[c] for c in cols if c in BASE_COLS},
                   disabled=[c for c in cols if c not in editable], height=min(38 + 35 * max(len(view), 1), 640))


order = {b: i for i, b in enumerate(buckets)}


def sort(v):
    return v.assign(_o=v.bucket.map(order).fillna(99), _n=~v.is_new).sort_values(["_o", "_n", "fit"],
                                                                                 ascending=[True, True, False])


extra_present = [c for c in extra_cols if c in df.columns]
tab1, tab2, tab3 = st.tabs([f"To apply ({len(open_df)})", f"Applied ({len(applied_df)})", f"Closed ({len(closed_df)})"])

with tab1:
    f1, f2, f3, f4 = st.columns([3, 1.2, 2, 1.4])
    chosen = f1.multiselect("Category", buckets, default=getattr(mod, "DEFAULT_BUCKETS", None) or
                           (buckets if getattr(mod, "KIND", "jobs") == "phd" else [buckets[0]]), help="\n".join(
        f"**{b}**: {mod.BUCKET_HELP.get(b, '')}" for b in buckets) if hasattr(mod, "BUCKET_HELP") else None)
    only_new = f2.toggle("Only new", value=False)
    q = f3.text_input("Search", placeholder="company, role, city...")
    min_fit = f4.slider("Min fit", 0, int(max(df.fit.max(), 1)), 0)
    v = open_df[open_df.bucket.isin(chosen or buckets)]
    if only_new:
        v = v[v.is_new]
    if q:
        hay = v[["org", "title", "location", "notes"] + extra_present].astype(str).agg(" ".join, axis=1).str.lower()
        v = v[hay.str.contains(q.lower(), regex=False)]
    v = v[v.fit >= min_fit]
    st.caption(f"{len(v)} shown. Tick **Applied** to move a role to the Applied tab. Notes save automatically.")
    job_cols = ["experience"] if getattr(mod, "KIND", "jobs") != "phd" else ["bucket"]
    pay = [c for c in extra_present if c.startswith("pay")]
    rest = [c for c in extra_present if c not in pay]
    editor(sort(v), ["applied", "new", "fit", "org", "title"] + pay + ["id", "notes", "location"] + job_cols + rest +
           (["lang_required"] if lang else []) + ["first_seen"], ["applied", "notes"], "open")

with tab2:
    st.caption("Untick to move a role back to To apply.")
    editor(applied_df.sort_values("applied_date", ascending=False),
           ["applied", "applied_date", "org", "title", "id", "notes", "location"] + extra_present + ["list_status"],
           ["applied", "notes"], "applied")

with tab3:
    st.caption("No longer listed on the source site. Kept so your notes aren't lost.")
    editor(sort(closed_df), ["org", "title", "id", "notes", "location", "bucket", "first_seen"], ["notes"], "closed")
