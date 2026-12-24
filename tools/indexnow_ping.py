#!/usr/bin/env python3
"""
Keep surface.soheil.best discoverable.

Runs on a schedule: re-submits the site to IndexNow (Bing, Yandex, Seznam, Naver),
re-declares the sitemap, verifies the pages still answer 200, and records the
state so repeated identical failures are not re-alerted.

Google does not take IndexNow submissions; it discovers the site through the
GitHub repo README, the Pages site, and the sitemap it finds on its own crawl.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

HOST = "surface.soheil.best"
BASE = f"https://{HOST}"
KEY = "9bf6641ef2c142c0c4428768dccb1dc2"
URLS = [f"{BASE}/", f"{BASE}/fa/",
        f"{BASE}/hold-keys/", f"{BASE}/fa/hold-keys/",
        f"{BASE}/sitemap.xml"]

STATE_DIR = "/root/surface-type-cover-fix/.state"
STATE = os.path.join(STATE_DIR, "indexnow.json")
LOG = os.path.join(STATE_DIR, "indexnow.log")


def log(msg):
    os.makedirs(STATE_DIR, exist_ok=True)
    line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}  {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def get(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; stcf-check)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        return None, f"{type(e).__name__}: {e}".encode()


def check_pages():
    ok = True
    for u in URLS:
        code, body = get(u)
        if code != 200:
            log(f"  FAIL {code} {u}")
            ok = False
        else:
            log(f"  ok   {code} {u} ({len(body)}b)")
    # the key file must still resolve, or IndexNow rejects every future submission
    code, body = get(f"{BASE}/{KEY}.txt")
    if code != 200 or body.strip().decode(errors="ignore") != KEY:
        log(f"  FAIL key file {code}")
        ok = False
    else:
        log(f"  ok   key file")
    return ok


def submit_indexnow():
    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": f"{BASE}/{KEY}.txt",
        "urlList": URLS,
    }
    data = json.dumps(payload).encode()
    accepted = []
    for endpoint in ("https://api.indexnow.org/indexnow",
                     "https://www.bing.com/indexnow",
                     "https://yandex.com/indexnow"):
        try:
            req = urllib.request.Request(
                endpoint, data=data, method="POST",
                headers={"Content-Type": "application/json; charset=utf-8",
                         "User-Agent": "Mozilla/5.0 (compatible; stcf-indexnow)"})
            with urllib.request.urlopen(req, timeout=45) as r:
                accepted.append(f"{r.status} {endpoint.split('/')[2]}")
        except urllib.error.HTTPError as e:
            # 403 = key not valid yet, 422 = url/key mismatch, 429 = too many requests
            accepted.append(f"{e.code} {endpoint.split('/')[2]}")
        except Exception as e:
            accepted.append(f"ERR {type(e).__name__} {endpoint.split('/')[2]}")
            log(f"  indexnow error on {endpoint}: {type(e).__name__}: {e}")
    log("  indexnow: " + ", ".join(accepted))
    return accepted


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(s):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=2)
    os.replace(tmp, STATE)


def main():
    log("run start")
    state = load_state()

    pages_ok = check_pages()
    results = submit_indexnow()

    state["last_run"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state["pages_ok"] = pages_ok
    state["last_submit"] = results
    state["submit_count"] = state.get("submit_count", 0) + 1

    # surface a real problem once, not on every run
    bad = [r for r in results if r.startswith(("4", "5", "ERR"))]
    healthy = pages_ok and not bad
    if healthy:
        state["consecutive_failures"] = 0
        state.pop("alerted", None)
    else:
        state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        if not state.get("alerted") and state["consecutive_failures"] >= 3:
            state["alerted"] = True
            log("ALERT: 3 consecutive failed runs, needs attention")
            save_state(state)
            print("ALERT", file=sys.stderr)
            return 1

    save_state(state)
    log(f"run done healthy={healthy} submits={state['submit_count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
