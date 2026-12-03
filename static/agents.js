// Agent control room: refresh the live feed and counters every 20 seconds.
(function () {
  var feed = document.getElementById('ag-feed');
  var live = document.getElementById('ag-live');
  if (!feed) return;
  function when(ts) {
    if (!ts) return '';
    return new Date(ts * 1000).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
  }
  function setText(id, v) { var el = document.getElementById(id); if (el) el.textContent = v; }
  function render(data) {
    setText('ag-pending', data.counts.pending);
    setText('ag-approved', data.counts.approved);
    setText('ag-lessons', data.counts.lessons);
    feed.textContent = '';
    if (!data.feed.length) {
      var empty = document.createElement('li'); empty.className = 'muted'; empty.textContent = 'No activity yet.';
      feed.appendChild(empty); return;
    }
    data.feed.forEach(function (e) {
      var li = document.createElement('li');
      var t = document.createElement('span'); t.className = 'ag-when'; t.textContent = when(e.at);
      var b = document.createElement('b'); b.textContent = e.agent;
      var s = document.createElement('span');
      s.textContent = e.type === 'run' ? (e.text || 'Finished a run')
        : (e.status ? e.status.charAt(0).toUpperCase() + e.status.slice(1) : '') + ': ' + e.text;
      li.appendChild(t); li.appendChild(b); li.appendChild(s); feed.appendChild(li);
    });
  }
  function tick() {
    fetch('/admin/agents/feed.json', { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { render(d); live.textContent = 'Live · ' + new Date().toLocaleTimeString(); })
      .catch(function () { live.textContent = 'Paused'; });
  }
  setInterval(tick, 20000);
})();
