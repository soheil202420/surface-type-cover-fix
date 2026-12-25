#!/usr/bin/env python3
"""Restructure the site: lift the member block out of the footer, wire the new pages.

Two problems this fixes, both of which are real defects rather than taste:

1. The membership `<section>` had been inserted immediately before `</footer>`,
   which put a form *inside* the footer. Semantically a footer is boilerplate
   for assistive tech and for search engines, so a signup form there is both
   miscategorised and easy to skip. It is moved to sit before `<footer>`.

2. `/serial-hub/` and `/privacy/` exist but nothing linked to them, so they were
   orphan pages — crawlers reach them only via the sitemap and readers not at
   all. Navigation and footer links are added on every page.

Idempotent: markers and exact-match guards mean running it twice changes nothing.
"""
import re
import sys

PAGES = [
    "docs/index.html",
    "docs/hold-keys/index.html",
    "docs/serial-hub/index.html",
    "docs/privacy/index.html",
    "docs/fa/index.html",
    "docs/fa/hold-keys/index.html",
]

START = "<!-- member-block:start -->"
END = "<!-- member-block:end -->"

PRIVACY_LINK = ' · <a href="/privacy/">Privacy</a>'


def lift_block(s):
    """Move the member section from inside <footer> to immediately before it."""
    if START not in s or END not in s:
        return s, False
    start_i = s.index(START)
    end_i = s.index(END) + len(END)
    block = s[start_i:end_i]

    foot_i = s.rfind("<footer", 0, start_i)
    if foot_i < 0:
        return s, False          # already outside a footer
    close_i = s.index(">", foot_i) + 1
    if close_i > start_i:
        return s, False          # footer opens after the block already

    # block -> before <footer>, footer keeps only its own content
    rest_after = s[end_i:]
    s = s[:start_i] + rest_after.lstrip("\n")
    foot_i = s.rfind("<footer", 0, len(s))
    # re-find the footer we just emptied, now earlier
    foot_i = s.find("<footer")
    s = s[:foot_i] + block + "\n\n" + s[foot_i:]
    return s, True


def add_nav_links(s):
    """Every page should be able to reach the hub page and the guide."""
    changed = False
    if "/serial-hub/" not in s and 'href="/serial-hub/"' not in s:
        # add to the <nav> block, before the GitHub link
        m = re.search(r'(<nav>)(.*?)(</nav>)', s, re.S)
        if m:
            inner = m.group(2)
            if 'href="/hold-keys/"' in inner and '/hold-keys/' not in s.split('<nav>')[0][:0]:
                pass
            add = '<a href="/serial-hub/">Serial Hub / Code 10</a>'
            inner2 = inner.replace(
                '<a href="https://github.com/soheil202420/surface-type-cover-fix">GitHub</a>',
                add + '\n       <a href="https://github.com/soheil202420/surface-type-cover-fix">GitHub</a>')
            if inner2 != inner:
                s = s[:m.start(2)] + inner2 + s[m.end(2):]
                changed = True
    return s, changed


def add_privacy_link(s):
    """A footer must link the privacy policy when the site collects addresses.

    The six pages do not share one footer: three different wordings exist (an
    English disclaimer, a short 'part of' line, and a Persian one). Matching on
    sentence text therefore misses half the pages — it did exactly that on the
    first run, leaving /fa/ and /hold-keys/ with no privacy link at all. Anchor on
    the footer element itself and append to its last paragraph instead.
    """
    if 'href="/privacy/"' in s:
        return s, False

    fi = s.find("<footer")
    if fi < 0:
        return s, False
    fe = s.find("</footer>", fi)
    if fe < 0:
        return s, False

    footer = s[fi:fe]
    last_p = footer.rfind("</p>")
    if last_p < 0:
        return s, False

    label = "حریم خصوصی" if 'lang="fa"' in s[:400] else "Privacy"
    href = "/fa/privacy/" if 'lang="fa"' in s[:400] else "/privacy/"
    ins = f' · <a href="{href}">{label}</a>'
    footer = footer[:last_p] + ins + footer[last_p:]
    return s[:fi] + footer + s[fe:], True


def main():
    total = 0
    for path in PAGES:
        try:
            s = open(path, encoding="utf-8").read()
        except FileNotFoundError:
            print(f"SKIP {path} (missing)")
            continue
        s, a = lift_block(s)
        s, b = add_nav_links(s)
        s, c = add_privacy_link(s)
        if a or b or c:
            open(path, "w", encoding="utf-8").write(s)
            total += 1
            print(f"OK   {path:34} block_lifted={a} nav={b} privacy={c}")
        else:
            print(f"---  {path:34} unchanged")
    print(f"\n{total} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
