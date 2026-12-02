"""Run a search from the terminal (or from the app's Update button).

    python run_search.py                      list available searches
    python run_search.py netherlands          update: keep existing entries, add new ones, mark closed ones
    python run_search.py netherlands --rebuild            clear the list (keeps Applied) and search from scratch
    python run_search.py netherlands --rebuild --wipe-applied   clear everything, including Applied
"""
import argparse, json, os, sys, threading, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import store  # noqa: E402
from searches import all_searches  # noqa: E402

LOCK_DIR = os.path.join(store.DATA, "locks")
LOG_DIR = os.path.join(store.DATA, "logs")
os.makedirs(LOCK_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)


def lock_path(key):
    return os.path.join(LOCK_DIR, f"{key}.lock")


def log_path(key):
    return os.path.join(LOG_DIR, f"{key}_latest.log")


STALE_AFTER = 180   # seconds without a heartbeat before a lock left by a crashed/shut-down run is ignored


def is_running(key):
    """True if a run of this search is alive (its heartbeat touches the log every minute)."""
    lp = log_path(key)
    return os.path.exists(lock_path(key)) and os.path.exists(lp) and time.time() - os.path.getmtime(lp) < STALE_AFTER


def main():
    searches = all_searches()
    ap = argparse.ArgumentParser(description="Run a JobScan search")
    ap.add_argument("search", nargs="?", choices=list(searches))
    ap.add_argument("--rebuild", action="store_true", help="clear the list first and search from scratch")
    ap.add_argument("--wipe-applied", action="store_true", help="with --rebuild: also delete Applied entries")
    ap.add_argument("--from-app", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not a.search:
        print("Available searches:")
        for k, m in searches.items():
            print(f"  {k:20s} {m.LABEL}")
        return
    mod = searches[a.search]
    lp = log_path(a.search)
    if not a.from_app and is_running(a.search):
        print("This search already seems to be running. Wait for it to finish.")
        sys.exit(1)

    logf = open(log_path(a.search), "w", encoding="utf-8")

    def log(msg):
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    with open(lock_path(a.search), "w") as f:
        json.dump({"pid": os.getpid(), "started": store.now()}, f)

    def heartbeat():          # keeps the log fresh during long quiet steps, so a live run is never mistaken for a dead one
        while not logf.closed:
            try:
                os.utime(lp)
            except OSError:
                pass
            time.sleep(60)
    threading.Thread(target=heartbeat, daemon=True).start()
    mode = "rebuild" if a.rebuild else "update"
    run_id = store.start_run(a.search, mode)
    try:
        log(f"{mod.LABEL}: {mode} started")
        if a.rebuild:
            store.clear(a.search, keep_applied=not a.wipe_applied)
            log("List cleared" + ("" if a.wipe_applied else " (Applied entries kept)"))
        known = store.known_jobs(a.search)
        rows, ok = mod.run(known, log)
        added, kept, closed = store.merge(a.search, rows, ok, run_id)
        msg = f"{added} new, {kept} still listed, {closed} closed"
        store.finish_run(run_id, "ok", added, kept, closed, msg)
        log(f"Done: {msg}")
        path = store.write_export_file(a.search, mod.LABEL, mod.BUCKETS, getattr(mod, "EXTRA_COLUMNS", []))
        log(f"Excel export saved: {path}" if path else
            "Excel export not saved - the file is open in Excel. Use Download Excel in the app instead.")
    except Exception as e:
        log("FAILED: " + (str(e) or e.__class__.__name__))
        logf.write(traceback.format_exc())
        store.finish_run(run_id, "failed", message=str(e)[:500])
        sys.exit(1)
    finally:
        logf.close()
        try:
            os.remove(lock_path(a.search))
        except OSError:
            pass


if __name__ == "__main__":
    main()
