/* StartUpTrading live overlay logic.

   Where the settings come from, later wins:
     1. defaults below
     2. URL parameters (for running the file offline or a fixed OBS source)
     3. the control room (/admin/overlay), polled from /overlay/state.json every 3 s when served online
        (or from ?api=https://activate.startuptrading.com when opened as a local file)
     4. the OBS scene name: a token in square brackets switches scene or focus without touching the
        control room, e.g. a scene called "Chart [scanner]" or "Break [brb]". Tokens:
        [starting] [brb] [ending] [scanner] [atr] [squawk] [membership]

   URL parameters (all optional):
     scene=live|starting|brb|ending   focus=auto|scanner|atr|squawk|membership
     url=startuptrading.com/live      squawk=1 (Jack is on the squawk now)
     trend=ES:up:strong,NQ:up,CL:down:weak
     risk=ES:24:1:300                 (market:stop ticks:contracts:planned $ risk)
     prop=Apex Trader Funding|Take Profit Trader   code=SUT   label=Prop firm · affiliate
     alert=Text to show for 60 s       start=2026-12-10T09:15:00-05:00 (countdown on Starting)
     cam=0 (hide the webcam frame)     rc=lb (Risk Card bottom-left instead of top-left)
     layout=side (chart fills the left 1440x960; camera, clock, trend read, Risk Card and the
                  membership rundown in a column on the right; the free offer as a banner under the chart)
     still=1 (freeze rotation; with h= m= s= picking the item shown, for screenshots)
     api=https://activate.startuptrading.com   poll=0 (never poll)

   A saved copy of this page (e.g. an OBS "Local file" source, which can't take URL parameters) can
   set defaults before this script loads: window.SUT_OVERLAY = { layout: 'side', api: 'https://…' }.

   Copy rules: this is public marketing. Nothing here may state results, P&L, win rates or
   income, and every view carries the risk line (marketing/compliance.py). */
(function () {
  'use strict';

  var RISK_LINE = 'Futures trading involves substantial risk of loss and is not suitable for every investor. Education only, not financial advice.';
  var TICK = { ES: .25, MES: .25, NQ: .25, MNQ: .25, YM: 1, MYM: 1, RTY: .1, M2K: .1, CL: .01, MCL: .01, GC: .1, MGC: .1,
    SI: .005, SIL: .005, NG: .001, ZN: .015625, ZB: .03125, '6E': .00005, M6E: .0001 };
  var ROTATE = { hero: 26, member: 16, side: 20 };   // seconds per item

  var ICONS = {
    scanner: '<svg viewBox="0 0 48 48"><path d="M6 40h36"/><path d="M10 34V24"/><path d="M18 34V18"/><path d="M26 34V12"/><path d="M34 34V20"/><path d="M8 20l9-7 8 4 15-11"/><path d="M34 6h6v6"/></svg>',
    atr: '<svg viewBox="0 0 48 48"><path d="M8 12h32"/><path d="M8 36h32"/><path d="M14 30V18"/><path d="M11 18h6"/><path d="M11 30h6"/><path d="M24 24h18"/><path d="M36 18l6 6-6 6"/></svg>',
    squawk: '<svg viewBox="0 0 48 48"><rect x="18" y="6" width="12" height="22" rx="6"/><path d="M11 22a13 13 0 0 0 26 0"/><path d="M24 35v7"/><path d="M17 42h14"/></svg>',
    membership: '<svg viewBox="0 0 48 48"><path d="M8 14h32v24H8z"/><path d="M8 20h32"/><path d="M15 30h8"/><path d="M33 8l-4 6"/><path d="M15 8l4 6"/></svg>'
  };

  var MEMBER = {
    scanner: { title: 'Trend Scanner & Market Selector', sub: 'Daily trend strength and direction for every market on the watchlist.' },
    atr: { title: 'ATR Order Automation', sub: 'Sizes each trade from ATR and places the stop and target automatically.' },
    squawk: { title: 'The live squawk', sub: 'Jack\'s read in your ear, in real time, while he trades.' },
    membership: { title: 'Licensed in about 3 minutes', sub: 'Both NinjaTrader 8 tools and the live squawk. Cancel anytime.' }
  };

  function heroItems(url) {
    return [
      { eyebrow: 'Free · no card needed', title: 'Jack\'s ATR indicator + risk calculator' },
      { eyebrow: 'Free · any platform · no sign-up', title: 'Futures position size calculator' },
      { eyebrow: 'Free · trading an evaluation?', title: 'Size from the drawdown you have left' }
    ];
  }

  // ---------- state ----------
  var state = {
    scene: 'live', focus: 'auto', url: 'startuptrading.com/live', squawk_live: false, start_at: 0,
    trend: [], risk: { show: false, m: 'ES', stop: 0, qty: 0, risk: 0 },
    prop: { show: false, label: 'Prop firm · affiliate', code: 'SUT', firms: [] },
    alert: { text: '', until: 0 }
  };
  var clockSkew = 0;          // server now - local now, seconds
  var obsScene = '';
  var q = new URLSearchParams(location.search);
  var still = q.get('still') === '1';
  var defaults = window.SUT_OVERLAY || {};
  var layout = (q.get('layout') || defaults.layout) === 'side' ? 'side' : 'bottom';
  // Side layout: the membership tools as a rundown, the one in the member card lit.
  var RUNDOWN = [['scanner', 'Trend Scanner & Market Selector'], ['atr', 'ATR Order Automation'], ['squawk', 'Live squawk']];

  function nowS() { return Math.floor(Date.now() / 1000) + clockSkew; }
  function $(id) { return document.getElementById(id); }

  function fromParams() {
    if (q.get('scene')) state.scene = q.get('scene');
    if (q.get('focus')) state.focus = q.get('focus');
    if (q.get('url')) state.url = q.get('url').replace(/^https?:\/\//, '').replace(/\/$/, '');
    if (q.get('squawk')) state.squawk_live = q.get('squawk') === '1';
    if (q.get('trend')) state.trend = q.get('trend').split(',').map(function (t) {
      var p = t.split(':'); return { m: (p[0] || '').toUpperCase().slice(0, 6), dir: p[1] || 'flat', strength: p[2] || '' };
    }).filter(function (t) { return t.m; }).slice(0, 6);
    if (q.get('risk')) {
      var r = q.get('risk').split(':');
      state.risk = { show: true, m: (r[0] || 'ES').toUpperCase(), stop: +r[1] || 0, qty: +r[2] || 0, risk: +r[3] || 0 };
    }
    if (q.get('prop')) state.prop = { show: true, firms: q.get('prop').split('|').slice(0, 3),
      code: q.get('code') || 'SUT', label: q.get('label') || state.prop.label };
    if (q.get('alert')) state.alert = { text: q.get('alert').slice(0, 90), until: nowS() + 60 };
    if (q.get('start')) { var t = Date.parse(q.get('start')); if (t) state.start_at = Math.floor(t / 1000); }
  }

  // ---------- OBS scene tokens ----------
  function obsTokens() {
    var m = (obsScene || '').toLowerCase().match(/\[(starting|brb|ending|scanner|atr|squawk|membership)\]/g) || [];
    var out = {};
    m.forEach(function (t) {
      t = t.slice(1, -1);
      if (['starting', 'brb', 'ending'].indexOf(t) >= 0) out.scene = t; else out.focus = t;
    });
    return out;
  }
  if (window.obsstudio) {
    try { window.obsstudio.getCurrentScene(function (s) { obsScene = (s && s.name) || ''; render(); }); } catch (e) {}
    window.addEventListener('obsSceneChanged', function (e) { obsScene = (e.detail && e.detail.name) || ''; render(); });
  }

  // ---------- rotation ----------
  // Each slot holds a list of items and swaps with a fade. The timer bar shows time to the next swap.
  function Slot(name, apply) { this.name = name; this.apply = apply; this.items = []; this.i = 0; this.key = ''; this.t = null; }
  Slot.prototype.set = function (items, key) {
    if (key === this.key) return;
    this.key = key; this.items = items;
    var pick = parseInt(q.get(this.name[0]), 10);
    this.i = still && isFinite(pick) ? pick % items.length : 0;
    this.show(true);
  };
  Slot.prototype.show = function (instant) {
    var self = this, item = this.items[this.i], el = $(this.name).querySelector('[data-swap]');
    clearTimeout(this.t);
    var go = function () { self.apply(item); el.classList.remove('out'); };
    if (instant) go(); else { el.classList.add('out'); setTimeout(go, 360); }
    var bar = $(this.name + '-timer');
    bar.classList.remove('run'); void bar.offsetWidth;
    if (this.items.length > 1 && !still) {
      bar.style.animationDuration = ROTATE[this.name] + 's'; bar.classList.add('run');
      this.t = setTimeout(function () { self.i = (self.i + 1) % self.items.length; self.show(false); }, ROTATE[this.name] * 1000);
    }
  };

  var hero = new Slot('hero', function (it) {
    $('hero-eyebrow').textContent = it.eyebrow; $('hero-title').textContent = it.title;
  });
  var member = new Slot('member', function (it) {
    $('member-eyebrow').textContent = it.eyebrow; $('member-title').textContent = it.title; $('member-sub').textContent = it.sub;
    $('member-icon').innerHTML = ICONS[it.icon];     // constant SVG, never operator text
    $('rd-head').textContent = it.head;
    Array.prototype.forEach.call($('rundown').children, function (li) { li.classList.toggle('on', li.dataset.k === it.icon); });
  });
  var side = new Slot('side', function (it) {
    var card = $('side');
    card.classList.toggle('prop', !!it.code);
    $('side-eyebrow').textContent = it.eyebrow; $('side-title').textContent = it.title; $('side-sub').textContent = it.sub;
    $('side-code').hidden = !it.code;
    if (it.code) $('side-code').lastChild.textContent = it.code;
  });

  // ---------- render ----------
  function effective() {
    var t = obsTokens();
    return { scene: t.scene || (['live', 'starting', 'brb', 'ending'].indexOf(state.scene) >= 0 ? state.scene : 'live'),
             focus: t.focus || (MEMBER[state.focus] ? state.focus : 'auto') };
  }

  function chips(list, ul) {
    var key = JSON.stringify(state.trend);
    if (ul.dataset.key === key) return;
    ul.dataset.key = key; ul.textContent = '';
    state.trend.forEach(function (t, i) {
      var li = document.createElement('li'); li.className = 'chip ' + (['up', 'down', 'flat'].indexOf(t.dir) >= 0 ? t.dir : 'flat');
      li.style.animationDelay = (i * 80) + 'ms';
      var m = document.createElement('span'); m.textContent = t.m;
      var tri = document.createElement('i'); tri.className = 'tri';
      li.appendChild(m); li.appendChild(tri);
      if (t.strength) { var st = document.createElement('span'); st.className = 'st'; st.textContent = t.strength; li.appendChild(st); }
      ul.appendChild(li);
    });
  }

  function render() {
    var e = effective(), stage = $('stage');
    stage.dataset.scene = e.scene;

    // URL everywhere
    $('hero-url').textContent = state.url;
    Array.prototype.forEach.call(document.querySelectorAll('[data-url]'), function (n) { n.textContent = state.url; });
    Array.prototype.forEach.call(document.querySelectorAll('[data-risk]'), function (n) { n.textContent = RISK_LINE; });

    // Trend read
    $('trend').hidden = !state.trend.length; chips(state.trend, $('trend-chips'));
    $('full-trend').hidden = !state.trend.length; chips(state.trend, $('full-trend-chips'));

    // Camera + squawk
    $('cam').hidden = q.get('cam') === '0';
    stage.classList.toggle('has-cam', !$('cam').hidden);
    $('np-squawk').hidden = !state.squawk_live;

    // Risk Card (plan only)
    var r = state.risk || {}, showRc = !!(r.show && r.stop > 0 && r.qty > 0);
    $('riskcard').hidden = !showRc;
    stage.classList.toggle('rc-on', showRc);
    stage.classList.toggle('has-rc', showRc && q.get('rc') !== 'lb');
    $('riskcard').classList.toggle('left-bottom', q.get('rc') === 'lb');
    if (showRc) {
      var tick = TICK[r.m];
      $('rc-mkt').textContent = r.m;
      $('rc-stop').textContent = r.stop + (r.stop === 1 ? ' tick ' : ' ticks ');
      if (tick) {
        var pts = document.createElement('small'); pts.textContent = '(' + +(r.stop * tick).toFixed(4) + ' pts)';
        $('rc-stop').appendChild(pts);
      }
      $('rc-qty').textContent = r.qty + (r.qty === 1 ? ' contract' : ' contracts');
      $('rc-risk-row').hidden = !(r.risk > 0);
      $('rc-risk').textContent = '$' + Math.round(r.risk).toLocaleString('en-US');
    }

    // Alert
    var a = state.alert || {};
    var showAlert = !!(a.text && a.until > nowS());
    $('alert').hidden = !showAlert;
    stage.classList.toggle('alert-on', showAlert);
    if (showAlert && $('alert-text').textContent !== a.text) {
      $('alert-text').textContent = a.text;
      $('alert').classList.toggle('long', a.text.length > 34);
      var al = $('alert'); al.style.animation = 'none'; void al.offsetWidth; al.style.animation = '';
    }

    // Slots
    hero.set(heroItems(state.url), state.url);

    var PLANNER = { eyebrow: 'Free · trading an evaluation?', title: 'Prop-firm risk planner', sub: 'Size from the drawdown you have left. Same free link.' };
    var prop = state.prop || {}, propOn = !!(prop.show && prop.firms && prop.firms.length);
    var sideItems = [];
    if (propOn) {
      prop.firms.forEach(function (f) {
        sideItems.push({ eyebrow: prop.label, title: f, sub: prop.code ? 'Use code ' + prop.code + ' at checkout' : 'Link in the description', code: prop.code });
      });
      sideItems.push(PLANNER);
    } else {
      // No prop slot: the squawk (unless it's already the on-screen focus) alternates with the free planner.
      if (e.focus !== 'squawk') sideItems.push({ eyebrow: 'Live squawk · members', title: 'Jack\'s read in your ear, in real time', sub: 'While he trades. Included in the membership.' });
      sideItems.push(PLANNER);
    }
    side.set(sideItems, JSON.stringify([prop, state.url, e.focus === 'squawk']));

    var order = propOn ? ['scanner', 'atr', 'squawk', 'membership'] : ['scanner', 'atr', 'membership'];
    var memberItems = e.focus !== 'auto'
      ? [{ icon: e.focus, head: e.focus === 'membership' ? 'The membership' : 'On screen now', eyebrow: e.focus === 'membership' ? 'The membership · $99/month · startuptrading.com/join' : 'On screen now · in the membership · startuptrading.com/join', title: MEMBER[e.focus].title, sub: MEMBER[e.focus].sub }]
      : order.map(function (k) { return { icon: k, head: 'In the membership', eyebrow: 'In the membership · $99/month · startuptrading.com/join', title: MEMBER[k].title, sub: MEMBER[k].sub }; });
    member.set(memberItems, e.focus + '|' + propOn);

    // Ticker (rebuilt only when its text changes, so the scroll doesn't jump)
    var items = [RISK_LINE];
    if (propOn) items.push('Affiliate disclosure: we earn a commission when you use the prop-firm links and codes shown here.');
    items.push('Free tools and the prop-firm risk planner: ' + state.url);
    items.push('Jack talks through his own trading for education. Nothing on this stream is a recommendation to trade.');
    items.push('In chat: !free  ·  !join  ·  !squawk');
    var track = $('ticker-track'), key = items.join('|');
    if (track.dataset.key !== key) {
      track.dataset.key = key; track.textContent = '';
      for (var rep = 0; rep < 2; rep++) items.forEach(function (t, i) {
        var s = document.createElement('span'); s.textContent = t; if (i === 0) s.className = 'risk'; track.appendChild(s);
      });
    }
  }

  // ---------- clock, session, countdown ----------
  var fmt = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour12: false, weekday: 'short',
    hour: '2-digit', minute: '2-digit', second: '2-digit' });
  function tick() {
    var parts = {}; fmt.formatToParts(new Date(nowS() * 1000)).forEach(function (p) { parts[p.type] = p.value; });
    var h = +parts.hour % 24, m = +parts.minute, mins = h * 60 + m, wd = parts.weekday;
    $('clock').textContent = (h < 10 ? '0' : '') + h + ':' + parts.minute + ':' + parts.second;
    var label = 'Globex', open = false;
    var weekend = wd === 'Sat' || (wd === 'Sun' && mins < 18 * 60) || (wd === 'Fri' && mins >= 17 * 60);
    if (weekend) label = 'Weekend';
    else if (mins >= 17 * 60 && mins < 18 * 60) label = 'Daily halt';
    else if (mins >= 9 * 60 + 30 && mins < 16 * 60) { label = 'NY session'; open = true; }
    else if (mins >= 4 * 60 && mins < 9 * 60 + 30) label = 'Pre-market';
    else if (mins >= 16 * 60 && mins < 17 * 60) label = 'After hours';
    $('session').textContent = label; $('session').classList.toggle('open', open);

    var cd = $('countdown'), left = (state.start_at || 0) - nowS();
    cd.hidden = !(left > 0 && left < 86400);
    if (!cd.hidden) {
      var mm = Math.floor(left / 60), ss = left % 60;
      cd.textContent = '';
      var lab = document.createElement('small'); lab.textContent = 'Live in'; cd.appendChild(lab);
      cd.appendChild(document.createTextNode((mm < 10 ? '0' : '') + mm + ':' + (ss < 10 ? '0' : '') + ss));
    }
    if (state.alert && state.alert.text && state.alert.until <= nowS() && !$('alert').hidden) render();
  }

  // ---------- background candles for the full-screen scenes ----------
  function candles() {
    var w = 3840, h = 420, n = 120, step = w / n, seed = 11, y = 220, out = [];
    function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
    for (var i = 0; i < n / 2; i++) {
      var o = y, c = o + (rnd() - .48) * 46, hi = Math.min(o, c) - rnd() * 22, lo = Math.max(o, c) + rnd() * 22;
      y = Math.max(60, Math.min(360, c)); out.push([o, c, hi, lo]);
    }
    out = out.concat(out);   // the second half repeats the first, so the drift loops seamlessly
    var svg = '<svg class="full-candles" viewBox="0 0 ' + w + ' ' + h + '" width="' + w + '" height="' + h + '" preserveAspectRatio="none">';
    out.forEach(function (k, i) {
      var x = i * step + step / 2, up = k[1] < k[0], col = up ? '#3ddc97' : '#ff6a1a';
      svg += '<line x1="' + x + '" x2="' + x + '" y1="' + k[2].toFixed(1) + '" y2="' + k[3].toFixed(1) + '" stroke="' + col + '" stroke-width="2"/>' +
             '<rect x="' + (x - step * .3).toFixed(1) + '" y="' + Math.min(k[0], k[1]).toFixed(1) + '" width="' + (step * .6).toFixed(1) +
             '" height="' + Math.max(2, Math.abs(k[1] - k[0])).toFixed(1) + '" fill="' + col + '" rx="2"/>';
    });
    svg += '</svg>';
    Array.prototype.forEach.call(document.querySelectorAll('.full-bg'), function (bg) { bg.insertAdjacentHTML('beforeend', svg); });
  }

  // ---------- polling ----------
  var apiBase = q.get('api') || defaults.api;
  var api = apiBase ? apiBase.replace(/\/$/, '') : (/^https?:$/.test(location.protocol) ? '' : null);
  function poll() {
    if (api === null || q.get('poll') === '0') return;
    fetch(api + '/overlay/state.json', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (s) {
      if (!s) return;
      if (s.now) clockSkew = s.now - Math.floor(Date.now() / 1000);
      ['scene', 'focus', 'url', 'squawk_live', 'start_at', 'trend', 'risk', 'prop', 'alert'].forEach(function (k) { if (k in s) state[k] = s[k]; });
      render();
    }).catch(function () { /* keep showing the last good state */ });
  }

  fromParams();
  if (layout === 'side') $('stage').classList.add('layout-side');
  RUNDOWN.forEach(function (r) {
    var li = document.createElement('li'); li.dataset.k = r[0]; li.textContent = r[1]; $('rundown').appendChild(li);
  });
  candles();
  render();
  tick();
  setInterval(tick, 1000);
  poll();
  setInterval(poll, 3000);
})();
