"""Shared real-browser helper for sites that block plain downloads (Cloudflare etc.).

Uses the Chrome installed on your PC, else Edge (on every Windows PC), else Playwright's own Chromium.
Set the environment variable JOBSCAN_CHROME to a browser .exe path to force a specific one.
"""
import os, re, time

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0.0.0 Safari/537.36")
CHALLENGE = re.compile(r"just a moment|attention required|checking your browser|verify you are human|one more step", re.I)


class Browser:
    """with Browser(log) as br: html = br.load(url) ... (br.ok is False if no browser could start)."""

    def __init__(self, log=print):
        self.log, self.ok = log, False
        self._p = self._b = self._ctx = self.page = None

    def __enter__(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.log("  (browser sources need the 'playwright' package - start JobScan with Start JobScan.bat)")
            return self
        self._p = sync_playwright().start()
        args = ["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        tries = ([{"executable_path": os.environ["JOBSCAN_CHROME"]}] if os.environ.get("JOBSCAN_CHROME") else []) + \
                [{"channel": "chrome"}, {"channel": "msedge"}, {}]
        for opt in tries:
            try:
                self._b = self._p.chromium.launch(headless=True, args=args, **opt)
                break
            except Exception:
                continue
        if not self._b:
            self.log("  (no Chrome or Edge found - browser sources skipped)")
            return self
        self._ctx = self._b.new_context(user_agent=UA, locale="en-US", viewport={"width": 1400, "height": 900})
        self.page = self._ctx.new_page()
        self.ok = True
        return self

    def __exit__(self, *a):
        for x in (self._ctx, self._b):
            try:
                x and x.close()
            except Exception:
                pass
        try:
            self._p and self._p.stop()
        except Exception:
            pass

    def load(self, url, wait=4, scroll=False, tries=2):
        """Open url, wait out bot checks, return the page HTML (None if it never got through)."""
        if not self.ok:
            return None
        pg = self.page
        for attempt in range(tries):
            try:
                pg.goto(url, timeout=60000, wait_until="domcontentloaded")
            except Exception:
                self._fresh_page()
                pg = self.page
                continue
            passed = False
            for _ in range(25):                     # up to ~40 s for Cloudflare's check
                time.sleep(1.5)
                try:
                    if not CHALLENGE.search(pg.title() or ""):
                        passed = True
                        break
                except Exception:
                    pass
            if not passed:
                time.sleep(5 * (attempt + 1))
                continue
            time.sleep(wait)
            if scroll:
                for _ in range(4):
                    pg.mouse.wheel(0, 5000)
                    time.sleep(1)
            for _ in range(5):
                try:
                    pg.wait_for_load_state("domcontentloaded", timeout=10000)
                    return pg.content()
                except Exception:
                    time.sleep(1.5)        # still navigating - try again
        return None

    def text(self):
        try:
            return self.page.inner_text("body")
        except Exception:
            return ""

    def js(self, script, arg=None):
        try:
            return self.page.evaluate(script, arg) if arg is not None else self.page.evaluate(script)
        except Exception:
            return None

    def _fresh_page(self):
        try:
            self.page.close()
        except Exception:
            pass
        self.page = self._ctx.new_page()
