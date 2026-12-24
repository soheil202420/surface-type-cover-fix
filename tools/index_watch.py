#!/usr/bin/env python3
"""
Watch whether the search engines have actually indexed surface.soheil.best.

Being indexed is the only thing that matters for visibility; a 200 from IndexNow
means "accepted", not "indexed". This asks each engine for real results and only
reports when something changes, so it stays quiet until it has news.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

STATE_DIR = "/root/surface-type-cover-fix/.state"
STATE = os.path.join(STATE_DIR, "indexwatch.json")
LOG = os.path.join(STATE_DIR, "indexwatch.log")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

QUERIES = [
    # (query, what must appear inside a result block for it to count as ours)
    ("site:surface.soheil.best", "surface.soheil.best"),
    ("surface type cover keyboard only works when held", "surface.soheil.best"),
    ("surface serial hub code 10 fix", "surface.soheil.best"),
    ("کیبورد سرفیس کار نمی‌کند", "surface.soheil.best"),
    ("soheil202420 surface type cover", "github.com/soheil202420"),
]


def log(msg):
    os.makedirs(STATE_DIR, exist_ok=True)
    line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}  {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def bing_count(query, needle):
    """Return how many organic Bing results carry `needle` (empty string = count all)."""
    url = "https://www.bing.com/search?q=" + urllib.parse.quote(query) + "&setlang=en&count=20"
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            html = r.read().decode("utf-8", "ignore")
    except Exception as e:
        return None, f"{type(e).__name__}"
    blocks = re.findall(r'<li class="b_algo".*?</li>', html, re.S)
    if not blocks:
        return None, "no-result-block"      # layout change or a block page
    hits = sum(1 for b in blocks if needle in b) if needle else len(blocks)
    return hits, None


def main():
    log("index watch start")
    results = {}
    for q, needle in QUERIES:
        n, err = bing_count(q, needle)
        results[q] = {"hits": n, "error": err, "needle": needle}
        log(f"  bing {q[:44]:46} hits={n if n is not None else err}")
        time.sleep(2.5)   # be polite, avoid a rate-limit that looks like zero

    try:
        with open(STATE) as f:
            prev = json.load(f)
    except Exception:
        prev = {}

    prev_results = prev.get("results", {})
    total = sum(v["hits"] or 0 for v in results.values())
    prev_total = sum((prev_results.get(q, {}) or {}).get("hits") or 0
                     for q, _ in QUERIES)
    errors = [q for q, v in results.items() if v["error"]]

    state = {"last_check": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "results": results, "total": total,
             "indexed": total > 0,
             "announced_indexed": prev.get("announced_indexed", False),
             "checks": prev.get("checks", 0) + 1}

    announce = None
    if total > 0 and not state["announced_indexed"]:
        state["announced_indexed"] = True
        announce = ("INDEXED: surface.soheil.best now appears in Bing search results "
                    f"({total} result link(s) across {len(QUERIES)} queries)")
    elif total > prev_total and prev_total > 0:
        announce = f"More pages indexed: {prev_total} -> {total} results"

    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE)

    if announce:
        log(announce)
        print(announce)
        return 0

    log(f"no change (total={total}, check #{state['checks']}, errors={len(errors)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
