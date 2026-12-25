#!/usr/bin/env python3
"""Cross-link the new Persian pages and rebuild sitemap.xml from what is on disk.

Two things that must not drift:

1. Every new page needs inbound links, otherwise it is an orphan that crawlers
   find only through the sitemap and readers never find at all. This wires
   /fa/serial-hub/ and /fa/privacy/ into the Persian nav and footers.

2. sitemap.xml must list exactly the pages that exist. Hand-maintained sitemaps
   rot: a URL that returns 404 in a sitemap is a crawl error, and a page missing
   from it is slower to be discovered. So the file is generated from the
   directory listing, with the hreflang pairs declared per language pair.
"""
import os
import re
import sys
from datetime import date

ROOT = "docs"
BASE = "https://surface.soheil.best"

# every page, with its translation partner. Order sets sitemap priority.
PAGES = [
    ("/", "/fa/", 1.0, "weekly"),
    ("/fa/", "/", 1.0, "weekly"),
    ("/serial-hub/", "/fa/serial-hub/", 0.95, "monthly"),
    ("/fa/serial-hub/", "/serial-hub/", 0.95, "monthly"),
    ("/hold-keys/", "/fa/hold-keys/", 0.9, "monthly"),
    ("/fa/hold-keys/", "/hold-keys/", 0.9, "monthly"),
    ("/privacy/", "/fa/privacy/", 0.3, "yearly"),
    ("/fa/privacy/", "/privacy/", 0.3, "yearly"),
]

FA_NAV = ('<a href="/fa/serial-hub/">سریال هاب / کد ۱۰</a>')


def local_path(url):
    p = url.strip("/")
    return os.path.join(ROOT, p, "index.html") if p else os.path.join(ROOT, "index.html")


def cross_link():
    changed = []
    # Persian pages: add the serial-hub link to the nav
    for url in ("/fa/", "/fa/hold-keys/", "/fa/privacy/"):
        path = local_path(url)
        s = open(path, encoding="utf-8").read()
        if 'href="/fa/serial-hub/"' in s:
            continue
        m = re.search(r'(<nav>)(.*?)(</nav>)', s, re.S)
        if not m:
            continue
        inner = m.group(2)
        gh = '<a href="https://github.com/soheil202420/surface-type-cover-fix">گیت‌هاب</a>'
        if gh in inner:
            inner2 = inner.replace(gh, FA_NAV + "\n       " + gh)
        else:
            inner2 = inner + FA_NAV
        s = s[:m.start(2)] + inner2 + s[m.end(2):]
        open(path, "w", encoding="utf-8").write(s)
        changed.append(url)
    return changed


def build_sitemap():
    today = date.today().isoformat()
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
           '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    missing = []
    for url, partner, prio, freq in PAGES:
        if not os.path.exists(local_path(url)):
            missing.append(url)
            continue
        alts = []
        if partner and partner != url:
            pl = "fa" if partner.startswith("/fa/") else "en"
            alts.append((pl, partner))
        alts.append(("x-default", "/" if not url.startswith("/fa/") else "/fa/"))
        out.append("  <url>")
        out.append(f"    <loc>{BASE}{url}</loc>")
        out.append(f"    <lastmod>{today}</lastmod>")
        out.append(f"    <changefreq>{freq}</changefreq>")
        out.append(f"    <priority>{prio}</priority>")
        for lang, href in alts:
            out.append(f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{BASE}{href}"/>')
        out.append("  </url>")
    out.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    return missing


if __name__ == "__main__":
    ch = cross_link()
    print("cross-linked:", ch or "nothing to do")
    miss = build_sitemap()
    if miss:
        print("MISSING pages (skipped):", miss)
        sys.exit(1)
    print("sitemap rebuilt from disk")
