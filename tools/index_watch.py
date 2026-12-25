#!/usr/bin/env python3
"""Watch whether surface.soheil.best is indexed, using the only honest source.

WHY THIS IS SO COMPLICATED (every claim below measured 2026-12-25):

  bing.com from a raw server curl -> 10 unrelated blocks, even for a domain that
                                     cannot exist. A degraded/fallback SERP is
                                     served to that path. Useless.
  bing.com through this Chrome     -> an honest SERP: `surface.soheil.best` gave
                                     "There are no results" while
                                     `ifixit surface kickstand` gave 12,800
                                     results in the same session. Trustworthy.
  searxng (via 9Router)            -> 0 results even for "darumon", a site that
                                     has been indexed for a year. Useless for
                                     brand queries.
  mojeek / brave / marginalia      -> blocked from the server (0 bytes / 429 / 302).

So the probe drives the local Chrome over CDP, navigates a Bing search, and reads
`li.b_algo` blocks plus the "There are no results" banner. A control query (which
must return results) runs first; if it fails, every zero below is meaningless and
the run says so instead of pretending.

Probe shapes are chosen for what can actually flip. Broad keyword queries are
deliberately absent: they are owned by ifixit and The Verge, so they would stay 0
long after indexing and the watcher would report "not indexed" forever.

Requires `websocket-client`, so cron must use an interpreter that has it:
  /root/.hermes/tools/python-3.14.9+20261021-linux-x64/bin/python3
(the Hermes venv python3 has no pip and no websocket-client).
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

STATE_DIR = "/root/surface-type-cover-fix/.state"
STATE = os.path.join(STATE_DIR, "indexwatch.json")
LOG = os.path.join(STATE_DIR, "indexwatch.log")

HOST = "surface.soheil.best"
CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9333")

# A control query is the foundation of the whole measurement: it proves the SERP
# we read is a real one. That makes it a single point of failure, and on
# 2026-12-25 Bing started returning an empty shell for "ifixit surface
# kickstand" from this IP while a generic query still returned 10 results — a
# throttle, not a dead browser. One control query therefore cannot distinguish
# "Bing is throttling us" from "the site is not indexed", and that ambiguity is
# exactly what made this watcher useless in the first place. Try several; the
# first that paints a SERP is enough.
CONTROL_QUERIES = [
    ("microsoft surface pro 9", "microsoft"),
    ("ifixit surface kickstand", "ifixit"),
    ("surface type cover driver", "microsoft"),
]

PROBES = [
    ("site: bare domain", HOST, HOST),
    ("site: exact title",
     '"Surface Type Cover Not Working? Keyboard Only Types When Held"', HOST),
    # The hub page targets a query that gets real volume ("code 10"), so it is
    # the likeliest of our pages to be found independently of the brand. Title
    # match on it is a better early signal than a second brand-shaped query.
    ("site: hub page title",
     '"Surface Serial Hub Code 10"', HOST),
    ("repo: github", "soheil202420 surface-type-cover-fix", "github.com/soheil202420"),
]

# A hit on the GitHub repo or gist means the *project* is indexed, NOT the site.
# Reporting both together as "INDEXED" was a real false positive on 2026-12-25:
# Bing had the repo and the gist while both site probes returned zero.
SITE_PROBES = {"site: bare domain", "site: exact title", "site: hub page title"}

# True once Bing has actually painted a SERP. `readyState === 'complete'` is NOT
# a valid signal: results arrive by XHR after the document reports complete, so
# a naive readyState check reads an empty shell and every probe scores 0.
SERP_READY_JS = """
(()=>{
  const n = document.querySelectorAll('li.b_algo').length;
  const txt = (document.body && document.body.innerText) || '';
  return n > 0 || txt.includes('There are no results');
})()
"""


def log(msg):
    os.makedirs(STATE_DIR, exist_ok=True)
    line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}  {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")



def evaluate(ws_url, expr, timeout=70):
    """Run JS in a tab and return the value (or None)."""
    import websocket
    w = None
    try:
        w = websocket.create_connection(ws_url, timeout=timeout)
        w.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                           "params": {"expression": expr, "returnByValue": True,
                                      "awaitPromise": True}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = json.loads(w.recv())
            if msg.get("id") == 1:
                r = (msg.get("result") or {}).get("result") or {}
                return r.get("value")
        return None
    except Exception:
        return None
    finally:
        if w:
            try:
                w.close()
            except Exception:
                pass


def cdp_tabs():
    try:
        return json.load(urllib.request.urlopen(f"{CDP}/json/list", timeout=10))
    except Exception:
        return []


def cdp_new_tab(url):
    try:
        req = urllib.request.Request(f"{CDP}/json/new?{urllib.parse.quote(url, safe='')}",
                                     method="PUT")
        return json.load(urllib.request.urlopen(req, timeout=15))
    except Exception:
        return None


READ_SERP = """
(()=>{
  // Bing wraps every organic link in a click-tracking redirect:
  //   https://www.bing.com/ck/a?...&u=a1<base64url of the real URL>&ntb=1
  // Matching the raw href against our host therefore never hits; the base64
  // path segment must be decoded first. `cite` text is a useful fallback but
  // it renders as "host › path" and is not a real URL.
  const decode = (href) => {
    try {
      const u = new URL(href);
      const raw = u.searchParams.get('u');
      if (!raw) return href;
      if (!raw.startsWith('a1')) return raw;
      let b = raw.slice(2).replace(/-/g, '+').replace(/_/g, '/');
      while (b.length % 4) b += '=';
      return atob(b);
    } catch (e) { return href; }
  };
  const blocks = [...document.querySelectorAll('li.b_algo')];
  const urls = blocks.map(b => {
    const a = b.querySelector('h2 a') || b.querySelector('a');
    return a ? decode(a.href) : '';
  }).filter(Boolean);
  const txt = (document.body && document.body.innerText) || '';
  return JSON.stringify({
    href: location.href,
    no_results: txt.includes('There are no results'),
    n: blocks.length,
    urls: urls.slice(0, 20)
  });
})()
"""


def navigate(ws_url, url):
    """Navigate a tab and poll until the SERP is really rendered.

    Navigating from inside Runtime.evaluate destroys the execution context, so
    the promise that awaits the load never resolves and evaluate returns None
    (that is exactly how the first version of this file failed silently).
    Page.navigate returns immediately; the page is then polled separately.
    """
    import websocket
    w = None
    try:
        w = websocket.create_connection(ws_url, timeout=40)
        w.send(json.dumps({"id": 1, "method": "Page.navigate",
                           "params": {"url": url}}))
        for _ in range(40):
            msg = json.loads(w.recv())
            if msg.get("id") == 1:
                break
        # Wait for the SERP to actually render. `readyState === complete` fires
        # long before Bing paints results (its results arrive via XHR), so the
        # old check returned True on an empty shell and every probe read 0.
        # Poll for the real signal: organic blocks, or an explicit "no results".
        for _ in range(40):
            w.send(json.dumps({"id": 2, "method": "Runtime.evaluate",
                               "params": {"expression": SERP_READY_JS,
                                          "returnByValue": True}}))
            val = None
            while True:
                try:
                    msg = json.loads(w.recv())
                except Exception:
                    break
                if msg.get("id") == 2:
                    val = ((msg.get("result") or {}).get("result") or {}).get("value")
                    break
            if val:
                return True
            time.sleep(1.5)
        return False
    except Exception:
        return False
    finally:
        if w:
            try:
                w.close()
            except Exception:
                pass


def probe(tab, query):
    url = "https://www.bing.com/search?q=" + urllib.parse.quote_plus(query)
    # One retry: a single tab occasionally misses the SERP poll (slow XHR or a
    # transient navigation), and reporting "navigation failed" for a probe that
    # would work on the next try makes the watcher look broken.
    if not navigate(tab["webSocketDebuggerUrl"], url):
        time.sleep(2)
        if not navigate(tab["webSocketDebuggerUrl"], url):
            return [], "navigation failed"
    raw = evaluate(tab["webSocketDebuggerUrl"], READ_SERP)
    if not raw:
        return [], "read failed"
    try:
        d = json.loads(raw)
    except Exception:
        return [], "bad payload"
    return d.get("urls") or [], None


def main():
    log("index watch start (bing via local browser)")
    tabs = cdp_tabs()
    if not tabs:
        log(f"  SKIP: no CDP browser at {CDP}")
        return 0

    tab = next((t for t in tabs
                if t.get("type") == "page"
                and ("bing.com" in (t.get("url") or "")
                     or (t.get("url") or "").startswith("about:blank"))), None)
    if tab is None:
        created = cdp_new_tab("https://www.bing.com/")
        if not created:
            log("  SKIP: could not open a Bing tab")
            return 0
        time.sleep(5)
        tabs = cdp_tabs()
        tab = next((t for t in tabs if "bing.com" in (t.get("url") or "")), None)
    if tab is None:
        log("  SKIP: no usable tab")
        return 0

    # Control first: try each candidate until one paints a real SERP. The first
    # success proves the measurement channel, which is all we need from it.
    control_ok = False
    ctrl_err = None
    ctrl_used = None
    for cq, cneedle in CONTROL_QUERIES:
        ctrl_urls, ctrl_err = probe(tab, cq)
        if ctrl_err is None and any(cneedle in u for u in ctrl_urls):
            control_ok = True
            ctrl_used = cq
            log(f"  control ok ({len(ctrl_urls)} result(s) for '{cq}')")
            break
        log(f"  control miss ('{cq}'): "
            f"{ctrl_err or str(len(ctrl_urls)) + ' url(s), none matching'}")
        time.sleep(2)
    if not control_ok:
        log(f"  control FAILED on all {len(CONTROL_QUERIES)} candidates "
            f"-> probe unreliable")

    results = {}
    for label, q, needle in PROBES:
        urls, err = probe(tab, q)
        hits = sum(1 for u in urls if needle in u)
        results[label] = {"query": q, "hits": hits, "error": err,
                          "needle": needle, "n_serp": len(urls)}
        log(f"  {label:14} hits={hits if not err else err} (serp={len(urls)})")
        time.sleep(2)

    try:
        with open(STATE) as f:
            prev = json.load(f)
    except Exception:
        prev = {}

    prev_total = sum((v or {}).get("hits") or 0
                     for v in (prev.get("results") or {}).values())
    total = sum(v["hits"] or 0 for v in results.values())
    errors = [k for k, v in results.items() if v["error"]]

    state = {"last_check": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "probe": "bing-via-local-browser",
             "control_ok": control_ok,
             "control_query": ctrl_used,
             "results": results,
             "total": total,
             "indexed": total > 0,
             "announced_indexed": prev.get("announced_indexed", False),
             "checks": prev.get("checks", 0) + 1}

    site_total = sum(v["hits"] or 0 for k, v in results.items()
                     if k in SITE_PROBES)
    repo_total = total - site_total
    state["site_total"] = site_total
    state["repo_total"] = repo_total
    state["site_indexed"] = site_total > 0

    announce = None
    if site_total > 0 and not state["announced_indexed"]:
        state["announced_indexed"] = True
        which = ", ".join(k for k, v in results.items()
                         if v["hits"] and k in SITE_PROBES)
        announce = (f"INDEXED: surface.soheil.best now appears in Bing via "
                    f"{which} ({site_total} site link(s))")
    elif prev_total > 0 and total > prev_total:
        announce = f"More results: {prev_total} -> {total}"

    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(tmp, STATE)

    if announce:
        log(announce)
        print(announce)
        return 0

    note = "probe UNRELIABLE (control failed)" if not control_ok else f"errors={len(errors)}"
    log(f"no change (site={site_total} repo={repo_total}, "
        f"check #{state['checks']}, {note})")
    return 0


if __name__ == "__main__":
    # The Hermes cron runner executes this with its own venv python, which has
    # no websocket-client and no pip. Re-exec under the bundled interpreter that
    # does, otherwise every run would silently exit 0 with SKIP and the watcher
    # would look healthy while never probing anything.
    try:
        import websocket  # noqa: F401
    except ImportError:
        GOOD = "/root/.hermes/tools/python-3.14.9+20261021-linux-x64/bin/python3"
        if os.path.exists(GOOD) and sys.executable != GOOD:
            os.execv(GOOD, [GOOD, os.path.abspath(__file__)])
        print("FATAL: no interpreter with websocket-client available")
        sys.exit(0)
    sys.exit(main())
