/* /affiliates link builder. An affiliate pastes the link Whop gave them (it ends in
   ?a=THEIR_USERNAME) or types their Whop username; this makes startuptrading.com links
   that carry the same ?a= code, which affiliate.js then keeps for 30 days and passes to
   Whop at checkout. Everything happens in the browser: nothing is sent anywhere. The
   affiliate's own code is remembered in this browser (sut_aff_mine), separately from
   the visitor attribution in sut_aff. Runs after affiliate.js, which defines sutAffClean. */
/*aff-links-core*/
// The affiliate code in what was typed: a Whop username ("@name" works too), or any
// link that carries ?a=name. Anything else (a link without ?a=, several words) is ''.
function sutAffCodeFrom(input) {
  var v = String(input == null ? '' : input).trim();
  var m = v.match(/[?&#]a=([^&#\s]*)/);
  if (m) {
    try { v = decodeURIComponent(m[1].replace(/\+/g, ' ')); } catch (e) { v = m[1]; }
  } else if (/[\/\s:?#=&]/.test(v)) {
    return '';
  }
  return sutAffClean(v.replace(/^@/, ''));
}

// The page at `base` with ?a=CODE (any other ?a= replaced, everything else kept).
function sutAffLinkFor(base, code) {
  var url = new URL(base);
  url.searchParams.set('a', code);
  return url.toString();
}
/*end-aff-links-core*/

(function () {
  var box = document.querySelector('.sut [data-aff-builder]');
  if (!box) return;
  var KEY = 'sut_aff_mine';
  var form = box.querySelector('form');
  var input = form.elements.code;
  var msg = box.querySelector('[data-aff-msg]');
  var rows = box.querySelectorAll('[data-aff-base]');
  var posts = document.querySelectorAll('.sut [data-aff-post]');

  function fill(code) {
    Array.prototype.forEach.call(rows, function (row) {
      var out = row.querySelector('[data-aff-url]');
      var btn = row.querySelector('[data-aff-copy]');
      if (!row.hasAttribute('data-aff-example')) row.setAttribute('data-aff-example', out.textContent);
      var url = code ? sutAffLinkFor(row.getAttribute('data-aff-base'), code) : '';
      out.textContent = url || row.getAttribute('data-aff-example');
      row.classList.toggle('is-ready', !!url);
      btn.disabled = !url;
    });
    Array.prototype.forEach.call(posts, function (post) {
      var slot = post.querySelector('[data-aff-post-link]');
      slot.textContent = code ? sutAffLinkFor(post.getAttribute('data-aff-post'), code) : '[your link]';
    });
  }

  function ready(code, saved) {
    msg.innerHTML = '';
    var b = document.createElement('b');
    b.textContent = 'Links ready for ' + code;
    var s = document.createElement('span');
    s.textContent = saved ? 'Saved in this browser from last time. Type a different username to change it.'
                          : 'Copy the ones you need. This browser remembers your code for next time.';
    msg.appendChild(b); msg.appendChild(s);
  }

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var raw = input.value;
    var code = sutAffCodeFrom(raw);
    if (!code) {
      msg.textContent = raw.trim()
        ? "That isn't a Whop username or a Whop affiliate link. Your link from Whop ends in ?a= and your username."
        : 'Paste your Whop affiliate link, or type your Whop username.';
      fill('');
      input.focus();
      return;
    }
    input.value = code;
    try { window.localStorage.setItem(KEY, code); } catch (e) { /* this visit only */ }
    fill(code);
    ready(code, false);
  });

  function copy(text, btn, label) {
    var done = function () {
      btn.textContent = 'Copied';
      setTimeout(function () { btn.textContent = label; }, 1600);
    };
    var fallback = function () {
      var t = document.createElement('textarea');
      t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select();
      try { document.execCommand('copy'); done(); } catch (e) { /* select it by hand */ }
      document.body.removeChild(t);
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, fallback);
    else fallback();
  }

  document.addEventListener('click', function (ev) {
    var btn = ev.target.closest && ev.target.closest('.sut [data-aff-copy], .sut [data-aff-copy-post]');
    if (!btn || btn.disabled) return;
    if (btn.hasAttribute('data-aff-copy')) {
      copy(btn.closest('[data-aff-base]').querySelector('[data-aff-url]').textContent, btn, 'Copy');
    } else {
      copy(btn.closest('[data-aff-post]').querySelector('[data-aff-post-text]').textContent.trim(), btn, 'Copy post');
    }
  });

  var saved = '';
  try { saved = sutAffClean(window.localStorage.getItem(KEY) || ''); } catch (e) { /* storage blocked */ }
  if (saved) {
    input.value = saved;
    fill(saved);
    ready(saved, true);
  }
})();
