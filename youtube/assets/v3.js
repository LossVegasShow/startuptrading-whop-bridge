// Shared drawing for the v3 channel art. Decorative price line (not market data), fixed seed so renders repeat.
window.V3 = {
  rng: function (seed) { var s = (Math.abs(seed) % 2147483646) + 1; return function () { s = (s * 16807) % 2147483647; return s / 2147483647; }; },
  esc: function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); },
  mark: function (color) {
    var c = color || '#ff6a1a';
    return '<svg class="mark" viewBox="5 6.5 38 35" aria-hidden="true"><path d="M11 23 L17 16 C18.8 13.6 21 12 24 12 H38" fill="none" stroke="' + c + '" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><path d="M37 25 L31 32 C29.2 34.4 27 36 24 36 H10" fill="none" stroke="' + c + '" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  },
  // o: { w, h, seed, n, y0, amp, drift, x0, x1, color, stopY, shock:{i, dy}, candles:true }
  line: function (svg, o) {
    var r = V3.rng(o.seed || 7), n = o.n || 60, x0 = o.x0 || 0, x1 = o.x1 || o.w, y = o.y0, pts = [];
    for (var i = 0; i < n; i++) {
      y += (r() - 0.5) * o.amp + (o.drift || 0);
      if (o.shock && i === o.shock.i) y += o.shock.dy;
      y = Math.max(o.h * 0.12, Math.min(o.h * 0.92, y));
      pts.push([x0 + (x1 - x0) * i / (n - 1), y]);
    }
    var d = 'M' + pts[0][0] + ',' + pts[0][1];
    for (var k = 0; k < pts.length - 1; k++) {
      var p0 = pts[k - 1] || pts[k], p1 = pts[k], p2 = pts[k + 1], p3 = pts[k + 2] || p2;
      d += ' C' + (p1[0] + (p2[0] - p0[0]) / 6) + ',' + (p1[1] + (p2[1] - p0[1]) / 6) + ' ' + (p2[0] - (p3[0] - p1[0]) / 6) + ',' + (p2[1] - (p3[1] - p1[1]) / 6) + ' ' + p2[0] + ',' + p2[1];
    }
    var col = o.color || '#ff6a1a', id = 'g' + (o.seed || 7), out = '';
    out += '<defs><linearGradient id="' + id + 's" x1="0" x2="1"><stop offset="0" stop-color="' + col + '" stop-opacity="0"/><stop offset=".35" stop-color="' + col + '" stop-opacity=".9"/><stop offset="1" stop-color="' + col + '"/></linearGradient>' +
      '<linearGradient id="' + id + 'a" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="' + col + '" stop-opacity=".16"/><stop offset="1" stop-color="' + col + '" stop-opacity="0"/></linearGradient>' +
      '<filter id="' + id + 'b" x="-10%" y="-50%" width="120%" height="200%"><feGaussianBlur stdDeviation="' + (o.blur || 10) + '"/></filter></defs>';
    if (o.candles) {
      var cw = (x1 - x0) / n;
      pts.forEach(function (p, i) {
        if (!i) return; var a = pts[i - 1][1], b = p[1], up = b < a, top = Math.min(a, b), h = Math.max(2, Math.abs(b - a));
        var wick = (r() * 0.6 + 0.2) * (o.amp * 0.5);
        out += '<g opacity=".22" fill="' + (up ? '#3ddc97' : '#ff6b6b') + '" stroke="' + (up ? '#3ddc97' : '#ff6b6b') + '"><line x1="' + p[0] + '" x2="' + p[0] + '" y1="' + (top - wick) + '" y2="' + (top + h + wick) + '" stroke-width="' + Math.max(1.5, cw * 0.08) + '"/><rect x="' + (p[0] - cw * 0.28) + '" y="' + top + '" width="' + (cw * 0.56) + '" height="' + h + '" stroke="none" rx="1"/></g>';
      });
    }
    out += '<path d="' + d + ' L' + x1 + ',' + o.h + ' L' + x0 + ',' + o.h + ' Z" fill="url(#' + id + 'a)"/>';
    out += '<path d="' + d + '" fill="none" stroke="' + col + '" stroke-width="' + (o.sw || 4) * 3 + '" opacity=".55" filter="url(#' + id + 'b)"/>';
    out += '<path d="' + d + '" fill="none" stroke="url(#' + id + 's)" stroke-width="' + (o.sw || 4) + '" stroke-linecap="round"/>';
    var last = pts[pts.length - 1];
    if (o.dot !== false) out += '<circle cx="' + last[0] + '" cy="' + last[1] + '" r="' + (o.sw || 4) * 2.2 + '" fill="' + col + '"/><circle cx="' + last[0] + '" cy="' + last[1] + '" r="' + (o.sw || 4) * 5 + '" fill="' + col + '" opacity=".18"/>';
    if (o.stopY) out += '<line x1="0" x2="' + o.w + '" y1="' + o.stopY + '" y2="' + o.stopY + '" stroke="#ff6b6b" stroke-width="' + Math.max(2, (o.sw || 4) * 0.7) + '" stroke-dasharray="14 10" opacity=".85"/>';
    if (o.extra) out += o.extra(pts);
    svg.innerHTML = out;
    return pts;
  }
};
