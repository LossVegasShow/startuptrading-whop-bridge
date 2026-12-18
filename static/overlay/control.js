/* Live overlay control room (/admin/overlay). Saves the whole state to POST /admin/overlay;
   the overlay polls /overlay/state.json. The server validates every field (overlay.py). */
(function () {
  'use strict';
  var root = document.getElementById('ov');
  if (!root) return;
  var state = JSON.parse(root.dataset.state || '{}');
  var $ = function (id) { return document.getElementById(id); };
  var status = $('ov-status');

  function setStatus(text, kind) { status.textContent = text; status.className = 'ov-status ' + (kind || ''); }

  var saving = null, again = false;
  function save(extra) {
    var body = JSON.parse(JSON.stringify(state));
    // Keep a running alert running: send its end time, not a new duration.
    body.alert = state.alert && state.alert.text ? { text: state.alert.text, until: state.alert.until } : { text: '' };
    if (extra) Object.keys(extra).forEach(function (k) { body[k] = extra[k]; });
    if (saving) { again = extra || again || true; return saving; }
    setStatus('Saving…');
    saving = fetch('/admin/overlay', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin', body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok) { setStatus(res.j.error || res.j.detail || 'Not saved', 'err'); return; }
        // Keep local edits made while this save was in flight; take only what the server computes.
        state.alert = res.j.state.alert; paint();
        setStatus('Saved ' + new Date().toLocaleTimeString() + ' · live in ~3 s', 'ok');
      })
      .catch(function () { setStatus('Not saved: connection problem. Try again.', 'err'); })
      .then(function () { saving = null; if (again) { var x = again === true ? null : again; again = false; save(x); } });
    return saving;
  }

  // ---------- segmented buttons ----------
  Array.prototype.forEach.call(document.querySelectorAll('.seg[data-field]'), function (seg) {
    seg.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state[seg.dataset.field] = b.dataset.v; paint(); save();
    });
  });
  var FOCUS = ['auto', 'scanner', 'atr', 'squawk', 'membership'];
  document.addEventListener('keydown', function (e) {
    if (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
    var n = parseInt(e.key, 10);
    if (n >= 1 && n <= 5) { state.focus = FOCUS[n - 1]; paint(); save(); }
  });

  $('squawk_live').addEventListener('change', function () { state.squawk_live = this.checked; save(); });

  // ---------- countdown ----------
  function toLocalInput(ts) {
    if (!ts) return '';
    var d = new Date(ts * 1000), p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
  }
  $('start_at').addEventListener('change', function () {
    var t = Date.parse(this.value); state.start_at = t ? Math.floor(t / 1000) : 0; save();
  });
  $('start-clear').addEventListener('click', function () { state.start_at = 0; save(); });

  // ---------- trend rows ----------
  var rows = $('trend-rows');
  for (var i = 0; i < 6; i++) {
    var row = document.createElement('div'); row.className = 'trend-row';
    row.innerHTML = '<input maxlength="6" placeholder="' + (['ES', 'NQ', 'CL', 'GC', 'YM', 'RTY'][i]) + '" aria-label="Market ' + (i + 1) + '">' +
      '<select aria-label="Direction ' + (i + 1) + '"><option value="up">▲ Up</option><option value="down">▼ Down</option><option value="flat">◆ Flat</option></select>' +
      '<select aria-label="Strength ' + (i + 1) + '"><option value="">—</option><option value="strong">Strong</option><option value="moderate">Moderate</option><option value="weak">Weak</option></select>';
    rows.appendChild(row);
  }
  function readTrend() {
    state.trend = [];
    Array.prototype.forEach.call(rows.children, function (r) {
      var f = r.querySelectorAll('input,select'), m = f[0].value.trim().toUpperCase();
      if (m) state.trend.push({ m: m, dir: f[1].value, strength: f[2].value });
    });
  }
  rows.addEventListener('change', function () { readTrend(); save(); });
  $('trend-clear').addEventListener('click', function () { state.trend = []; paint(); save(); });

  // ---------- risk card ----------
  function readRisk(show) {
    state.risk = { show: show, m: ($('rc-m').value || 'ES').trim().toUpperCase(), stop: +$('rc-stop').value || 0,
      qty: +$('rc-qty').value || 0, risk: +$('rc-risk').value || 0 };
  }
  ['rc-m', 'rc-stop', 'rc-qty', 'rc-risk'].forEach(function (id) {
    $(id).addEventListener('change', function () { readRisk(!!(state.risk && state.risk.show)); save(); });
  });
  $('rc-show').addEventListener('click', function () { readRisk(true); save(); });
  $('rc-hide').addEventListener('click', function () { readRisk(false); save(); });

  // ---------- alert ----------
  $('presets').addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (b) { $('alert-text').value = b.textContent; $('alert-text').focus(); }
  });
  $('alert-send').addEventListener('click', function () {
    var text = $('alert-text').value.trim(); if (!text) { setStatus('Type the alert first.', 'err'); return; }
    save({ alert: { text: text, seconds: +$('alert-secs').value } });
  });
  $('alert-text').addEventListener('keydown', function (e) { if (e.key === 'Enter') $('alert-send').click(); });
  $('alert-clear').addEventListener('click', function () { state.alert = { text: '', until: 0 }; save(); });

  // ---------- prop ----------
  function readProp() {
    state.prop = { show: $('prop-show').checked, code: $('prop-code').value.trim(), label: $('prop-label').value.trim(),
      firms: [$('prop-f0').value.trim(), $('prop-f1').value.trim()].filter(Boolean) };
  }
  ['prop-show', 'prop-f0', 'prop-f1', 'prop-code', 'prop-label'].forEach(function (id) {
    $(id).addEventListener('change', function () { readProp(); save(); });
  });

  // ---------- link ----------
  $('url').addEventListener('change', function () { state.url = this.value.trim(); save(); });

  // ---------- paint the form from state ----------
  function paint() {
    Array.prototype.forEach.call(document.querySelectorAll('.seg[data-field]'), function (seg) {
      Array.prototype.forEach.call(seg.children, function (b) { b.classList.toggle('on', b.dataset.v === state[seg.dataset.field]); });
    });
    $('rc-show').classList.toggle('on', !!(state.risk && state.risk.show));
    var a = state.alert || {};
    $('alert-clear').disabled = !(a.text && a.until * 1000 > Date.now());
  }

  // Inputs are filled from the saved state once, on load. Repainting them after every save would wipe
  // a field the operator is still typing in.
  function fillInputs() {
    $('squawk_live').checked = !!state.squawk_live;
    $('start_at').value = toLocalInput(state.start_at);
    var t = state.trend || [];
    Array.prototype.forEach.call(rows.children, function (r, i) {
      var f = r.querySelectorAll('input,select'), v = t[i] || { m: '', dir: 'up', strength: '' };
      f[0].value = v.m; f[1].value = v.dir; f[2].value = v.strength;
    });
    var rc = state.risk || {};
    $('rc-m').value = rc.m || ''; $('rc-stop').value = rc.stop || ''; $('rc-qty').value = rc.qty || ''; $('rc-risk').value = rc.risk || '';
    var p = state.prop || {};
    $('prop-show').checked = !!p.show; $('prop-code').value = p.code || ''; $('prop-label').value = p.label || '';
    $('prop-f0').value = (p.firms || [])[0] || ''; $('prop-f1').value = (p.firms || [])[1] || '';
    $('url').value = state.url || '';
  }

  // ---------- scaled preview ----------
  var frame = $('ov-iframe');
  function fit() { var w = frame.parentNode.clientWidth; frame.style.transform = 'scale(' + (w / 1920) + ')'; frame.parentNode.style.height = (w * 1080 / 1920) + 'px'; }
  window.addEventListener('resize', fit); fit();

  // ---------- preview layout ----------
  // The layout belongs to the OBS source address (?layout=side), not to the saved state: switching it here
  // only changes this preview and the address shown, and is remembered on this device.
  var obsUrl = $('ov-obs-url'), obsBase = obsUrl.textContent;
  function setLayout(l) {
    var suffix = l === 'side' ? '?layout=side' : '', src = '/static/overlay/live.html' + suffix;
    if (frame.getAttribute('src') !== src) frame.setAttribute('src', src);
    obsUrl.textContent = obsBase + suffix;
    Array.prototype.forEach.call($('ov-layout').children, function (b) { b.classList.toggle('on', b.dataset.layout === l); });
    try { localStorage.setItem('ov-layout', l); } catch (e) { /* private mode: just don't remember */ }
  }
  $('ov-layout').addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) setLayout(b.dataset.layout); });
  var savedLayout = 'bottom';
  try { savedLayout = localStorage.getItem('ov-layout') === 'side' ? 'side' : 'bottom'; } catch (e) { /* default */ }
  setLayout(savedLayout);

  fillInputs();
  paint();
})();
