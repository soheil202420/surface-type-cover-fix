#!/usr/bin/env python3
"""Add FAQPage JSON-LD to the two hub/guide pages that have real Q&A sections.

The pages already answer real questions, but without FAQPage markup search
engines have to infer that from prose. The markup is built from the same text
that is on the page — never invent an answer here, because a FAQPage entry that
does not match visible content is a structured-data violation, not just untidy.

The block is inserted before the member form so it does not sit after the
`</main>` boundary, and the script is idempotent: a page that already carries an
FAQPage graph is left alone.
"""
import json
import re
import sys

PAGES = {
    "docs/serial-hub/index.html": [
        ("Will reinstalling Windows fix it?",
         "Usually not, and it costs hours. Code 10 is a state or firmware problem; "
         "a clean install resets the state once, so the fault often returns after "
         "the same update. Try the power cycle and device reset first."),
        ("My pen stopped working at the same time — is that a clue?",
         "Yes, and a useful one. The pen and the Type Cover share the hub. If both "
         "stopped together, the hub is the single explanation and the cover is "
         "fine. If only the keyboard stopped and the pen is fine, look at the "
         "cover and its connector instead."),
        ("Device Manager shows no Surface Serial Hub at all",
         "Then this is not a Code 10 fault. With the cover attached, a hub that "
         "does not appear even under Show hidden devices points to a physical "
         "connection problem or a missing driver package."),
        ("Can I use the on-screen keyboard meanwhile?",
         "Yes: Settings, Accessibility, Keyboard, On-screen keyboard, or press "
         "Win+Ctrl+O. It is not a fix, but it keeps the machine usable while you "
         "work through the steps."),
    ],
    "docs/fa/serial-hub/index.html": [
        ("نصب دوباره ویندوز درستش می‌کند؟",
         "معمولاً نه، و چند ساعت وقت می‌برد. کد ۱۰ مشکل وضعیت یا فریمور است؛ نصب "
         "تمیز وضعیت را یک بار ریست می‌کند، پس خطا بعد از همان آپدیت برمی‌گردد. "
         "اول خاموشی واقعی و ریست دستگاه را امتحان کنید."),
        ("قلم هم همزمان از کار افتاد — این نشانه است؟",
         "بله، و نشانه مفیدی است. قلم و تایپ‌کاور از یک هاب استفاده می‌کنند. اگر "
         "هر دو با هم افتادند، هاب تنها توضیح است و کاور سالم است. اگر فقط کیبورد "
         "افتاد و قلم سالم است، به کاور و کانکتورش نگاه کنید."),
        ("Device Manager اصلاً Surface Serial Hub نشان نمی‌دهد",
         "پس این خطای کد ۱۰ نیست. هابی که حتی زیر Show hidden devices ظاهر نمی‌شود، "
         "به مشکل اتصال فیزیکی یا بسته درایور گمشده اشاره دارد."),
        ("در این فاصله از کیبورد روی صفحه استفاده کنم؟",
         "بله: Settings, Accessibility, Keyboard, On-screen keyboard یا کلیدهای "
         "Win+Ctrl+O. این راه‌حل نیست، ولی تا وقتی مراحل را طی می‌کنید دستگاه را "
         "قابل استفاده نگه می‌دارد."),
    ],
}

MARKER = "<!-- faq-jsonld -->"


def build(faqs, url, lang):
    graph = {
        "@context": "https://schema.org",
        "@graph": [{
            "@type": "FAQPage",
            "inLanguage": lang,
            "url": url,
            "mainEntity": [
                {"@type": "Question",
                 "name": q,
                 "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faqs
            ],
        }],
    }
    return ('<script type="application/ld+json">\n'
            + json.dumps(graph, ensure_ascii=False, indent=2)
            + "\n</script>")


def main():
    changed = 0
    for path, faqs in PAGES.items():
        s = open(path, encoding="utf-8").read()
        if '"FAQPage"' in s:
            print(f"---  {path} already has FAQPage")
            continue
        lang = "fa" if 'lang="fa"' in s[:400] else "en"
        url = ("https://surface.soheil.best/fa/serial-hub/" if lang == "fa"
               else "https://surface.soheil.best/serial-hub/")
        block = MARKER + "\n" + build(faqs, url, lang) + "\n"
        # before the membership block, so it stays inside <main>
        anchor = "<!-- member-block:start -->"
        if anchor in s:
            s = s.replace(anchor, block + anchor, 1)
        else:
            s = s.replace("</body>", block + "</body>", 1)
        # validate our own output before writing
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
        json.loads(m.group(1))
        open(path, "w", encoding="utf-8").write(s)
        print(f"OK   {path} ({len(faqs)} Q&A, {lang})")
        changed += 1
    print(f"\n{changed} file(s) changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
