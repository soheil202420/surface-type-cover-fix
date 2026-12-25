/* Membership form for surface.soheil.best
 *
 * The site is static GitHub Pages, so the form posts cross-origin to
 * members.soheil.best (a Worker with D1). Everything here degrades safely: with
 * JS disabled the form is a normal POST to the Worker, which answers with the
 * same human-readable page it would show after a click.
 *
 * Kept in one file so all four pages (en/fa × index/hold-keys) share exactly the
 * same behaviour. The bilingual copy lives in data attributes on the form.
 */
(function () {
  'use strict';

  var API = 'https://members.soheil.best/api/subscribe';

  function init() {
    var form = document.getElementById('member-form');
    if (!form) return;

    var msg = document.getElementById('member-msg');
    var btn = form.querySelector('button[type=submit]');
    var lang = form.getAttribute('data-lang') || 'en';

    var T = {
      en: {
        sending: 'Adding you…',
        pending: 'Check your inbox — click the link in the email to finish. Nothing is sent until you do.',
        already: 'You are already on the list. Nothing more to do.',
        badEmail: 'That email address does not look right.',
        tooMany: 'Too many attempts. Please try again later.',
        failed: 'Could not reach the server. Please try again in a minute.',
      },
      fa: {
        sending: 'در حال ثبت…',
        pending: 'ایمیل خود را ببینید — برای تکمیل، روی لینک داخل ایمیل بزنید. تا آن لحظه هیچ ایمیلی نمی‌آید.',
        already: 'شما قبلاً عضو شده‌اید. کار دیگری لازم نیست.',
        badEmail: 'این ایمیل درست به نظر نمی‌رسد.',
        tooMany: 'تلاش‌های زیاد. لطفاً بعداً دوباره امتحان کنید.',
        failed: 'ارتباط با سرور برقرار نشد. یک دقیقه بعد دوباره تلاش کنید.',
      },
    }[lang] || {};

    function say(text, kind) {
      if (!msg) return;
      msg.textContent = text;
      msg.className = 'member-msg ' + (kind || '');
      msg.hidden = false;
    }

    // Ask the browser to validate the address before we ever hit the network: a
    // round trip per typo is a bad experience on a page that promises "a minute".
    function looksLikeEmail(v) {
      return /^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(v);
    }

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var email = (form.email.value || '').trim();
      if (!looksLikeEmail(email)) {
        say(T.badEmail, 'bad');
        form.email.focus();
        return;
      }

      var payload = {
        email: email,
        fault: (form.fault && form.fault.value) || null,
        model: (form.model && form.model.value || '').trim() || null,
      };

      var old = btn ? btn.textContent : '';
      if (btn) { btn.disabled = true; btn.textContent = T.sending; }
      say(T.sending, '');

      fetch(API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        // Same-origin is not possible (static site), so the Worker holds an
        // allow-list of the two origins this site can be served from.
        mode: 'cors',
        body: JSON.stringify(payload),
      })
        .then(function (r) { return r.json().catch(function () { return {}; }); })
        .then(function (d) {
          if (d && d.ok) {
            if (d.already) say(T.already, 'ok');
            else say(T.pending, 'ok');
            form.reset();
          } else if (d && d.error === 'invalid_email') {
            say(T.badEmail, 'bad');
          } else if (d && d.error === 'too_many_requests') {
            say(T.tooMany, 'bad');
          } else {
            say(T.failed, 'bad');
          }
        })
        .catch(function () { say(T.failed, 'bad'); })
        .finally(function () {
          if (btn) { btn.disabled = false; btn.textContent = old; }
        });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
