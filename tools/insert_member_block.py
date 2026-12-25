#!/usr/bin/env python3
"""Insert the membership block into the four site pages, idempotently.

The block goes immediately before the footer, because that is where a reader who
has actually used the tool ends up — a newsletter box at the top of a "fix your
keyboard" page competes with the download button and helps nobody.

Running this twice is a no-op: the markers make the region replaceable instead of
additive.
"""
import re
import sys

PAGES = [
    ("docs/index.html", "en"),
    ("docs/hold-keys/index.html", "en"),
    ("docs/fa/index.html", "fa"),
    ("docs/fa/hold-keys/index.html", "fa"),
]

START = "<!-- member-block:start -->"
END = "<!-- member-block:end -->"

COPY = {
    "en": {
        "title": "Get told when this tool changes",
        "sub": ("Windows updates break this in new ways every few months. Leave your "
                "address and you will get one short email when the tool or this page "
                "is updated — nothing else, ever."),
        "email": "Email address",
        "fault": "Which fault did you have?",
        "fault_any": "Not sure / both",
        "fault_hold": "Keyboard only types while held (FilterKeys)",
        "fault_hub": "Surface Serial Hub / Code 10",
        "model": "Surface model (optional)",
        "model_ph": "Surface Pro 7",
        "btn": "Keep me posted",
        "fine": ("Double opt-in: you will get one email asking you to confirm. No "
                 "tracking pixels, no sharing, unsubscribe in one click."),
    },
    "fa": {
        "title": "از تغییرات این ابزار باخبر شوید",
        "sub": ("آپدیت‌های ویندوز هر چند ماه این مشکل را به شکل تازه‌ای برمی‌گردانند. "
                "ایمیلتان را بگذارید تا فقط وقتی ابزار یا این صفحه به‌روز شد یک ایمیل "
                "کوتاه بگیرید — نه چیز دیگری."),
        "email": "ایمیل",
        "fault": "کدام مشکل را داشتید؟",
        "fault_any": "مطمئن نیستم / هر دو",
        "fault_hold": "کیبورد فقط وقتی کلید را نگه می‌دارم تایپ می‌کند (FilterKeys)",
        "fault_hub": "Surface Serial Hub / کد ۱۰",
        "model": "مدل سرفیس (اختیاری)",
        "model_ph": "Surface Pro 7",
        "btn": "مرا باخبر کن",
        "fine": ("تأیید دومرحله‌ای: یک ایمیل برای تأیید می‌آید. بدون پیکسل ردیابی، "
                 "بدون دادن آدرس به کسی، لغو با یک کلیک."),
    },
}


def block(lang):
    c = COPY[lang]
    return f"""{START}
<section class="member" lang="{lang}"{" dir=\"rtl\"" if lang == "fa" else ""}>
  <h2>{c['title']}</h2>
  <p class="member-sub">{c['sub']}</p>
  <form id="member-form" data-lang="{lang}" method="post"
        action="https://members.soheil.best/api/subscribe">
    <div class="row">
      <div class="field">
        <label for="member-email-{lang}">{c['email']}</label>
        <input id="member-email-{lang}" name="email" type="email" required
               autocomplete="email" inputmode="email" placeholder="you@example.com">
      </div>
      <div class="field">
        <label for="member-fault-{lang}">{c['fault']}</label>
        <select id="member-fault-{lang}" name="fault">
          <option value="">{c['fault_any']}</option>
          <option value="hold-keys">{c['fault_hold']}</option>
          <option value="serial-hub">{c['fault_hub']}</option>
        </select>
      </div>
      <div class="field">
        <label for="member-model-{lang}">{c['model']}</label>
        <input id="member-model-{lang}" name="model" type="text" maxlength="60"
               placeholder="{c['model_ph']}">
      </div>
    </div>
    <button type="submit">{c['btn']}</button>
    <p id="member-msg" class="member-msg" hidden></p>
    <p class="member-fine">{c['fine']}</p>
  </form>
</section>
{END}"""


def insert(path, lang):
    with open(path, encoding="utf-8") as f:
        s = f.read()

    new = block(lang)

    if START in s and END in s:
        s = re.sub(re.escape(START) + r".*?" + re.escape(END), new, s, flags=re.S)
    else:
        # before </footer> so it sits at the end of the reading flow
        idx = s.rfind("</footer>")
        if idx < 0:
            return False, "no </footer> to anchor on"
        s = s[:idx] + new + "\n\n" + s[idx:]

    # link the shared assets once
    if "member-form.css" not in s:
        s = s.replace("</style>", "</style>\n<link rel=\"stylesheet\" href=\"/assets/member-form.css\">", 1)
    if "member-form.js" not in s:
        s = s.replace("</body>", "<script src=\"/assets/member-form.js\" defer></script>\n</body>", 1)

    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    return True, "ok"


if __name__ == "__main__":
    bad = 0
    for path, lang in PAGES:
        try:
            ok, why = insert(path, lang)
        except FileNotFoundError:
            ok, why = False, "missing file"
        print(f"{'OK  ' if ok else 'FAIL'} {path:38} {why}")
        if not ok:
            bad += 1
    sys.exit(1 if bad else 0)
