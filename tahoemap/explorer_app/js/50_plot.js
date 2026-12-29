// Scatter plots (SVG): every point drawn; axis ranges from the finite values by loops (no Math.min.apply over G
// arguments; LOOKUPS-EXPLORER-142). The volcano plots z against -log10 q taken from the stored log10_q (no clamp,
// a q below the float32 range is drawn at its value; LOOKUPS-EXPLORER-192). Points without a value on an axis are
// counted under the plot.
//
// TM.scatter(o) -> element. o: {n, x(i), y(i), xLabel, yLabel, title, href(i), label(i), maxPoints, name}
TM.scatter = function (o) {
  var NS = 'http://www.w3.org/2000/svg', W = o.width || 640, H = o.height || 380, M = {l: 56, r: 12, t: 12, b: 40};
  var xs = new Float64Array(o.n), ys = new Float64Array(o.n), nBad = 0;
  for (var i = 0; i < o.n; i++) {
    xs[i] = o.x(i);
    ys[i] = o.y(i);
    if (!isFinite(xs[i]) || !isFinite(ys[i])) nBad++;
  }
  var ex = TM.extent(xs), ey = TM.extent(ys);
  var box = TM.h('div', {class: 'plot', dataset: {plot: o.name || '', n: o.n, nan: nBad}});
  if (o.title) box.appendChild(TM.h('h3', null, o.title));
  if (isNaN(ex[0]) || isNaN(ey[0])) {
    box.appendChild(TM.p('No point has a finite value on both axes (' + TM.fmt.int(nBad) + ' of ' +
      TM.fmt.int(o.n) + ' without one).'));
    return box;
  }
  if (ex[0] === ex[1]) { ex[0] -= 1; ex[1] += 1; }
  if (ey[0] === ey[1]) { ey[0] -= 1; ey[1] += 1; }
  function sx(v) { return M.l + (v - ex[0]) / (ex[1] - ex[0]) * (W - M.l - M.r); }
  function sy(v) { return H - M.b - (v - ey[0]) / (ey[1] - ey[0]) * (H - M.t - M.b); }
  var svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
  svg.setAttribute('class', 'scatter');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', (o.title || 'scatter') + ': ' + o.n + ' points');
  function el(tag, at, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in at) e.setAttribute(k, at[k]);
    if (text !== undefined) e.textContent = text;
    svg.appendChild(e);
    return e;
  }
  el('line', {x1: M.l, y1: H - M.b, x2: W - M.r, y2: H - M.b, class: 'axis'});
  el('line', {x1: M.l, y1: M.t, x2: M.l, y2: H - M.b, class: 'axis'});
  [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
    var vx = ex[0] + f * (ex[1] - ex[0]), vy = ey[0] + f * (ey[1] - ey[0]);
    el('text', {x: sx(vx), y: H - M.b + 14, class: 'tick', 'text-anchor': 'middle'}, TM.fmt.short(vx));
    el('text', {x: M.l - 4, y: sy(vy) + 4, class: 'tick', 'text-anchor': 'end'}, TM.fmt.short(vy));
  });
  el('text', {x: (W + M.l) / 2, y: H - 6, class: 'axlabel', 'text-anchor': 'middle'}, o.xLabel || 'x');
  el('text', {x: 12, y: (H - M.b) / 2, class: 'axlabel', 'text-anchor': 'middle',
    transform: 'rotate(-90 12 ' + ((H - M.b) / 2) + ')'}, o.yLabel || 'y');
  if (ex[0] < 0 && ex[1] > 0) el('line', {x1: sx(0), y1: M.t, x2: sx(0), y2: H - M.b, class: 'zero'});
  var g = el('g', {class: 'pts'});
  for (i = 0; i < o.n; i++) {
    if (!isFinite(xs[i]) || !isFinite(ys[i])) continue;
    var c = document.createElementNS(NS, 'circle');
    c.setAttribute('cx', sx(xs[i]).toFixed(1));
    c.setAttribute('cy', sy(ys[i]).toFixed(1));
    c.setAttribute('r', 2.2);
    if (o.label) {
      var t = document.createElementNS(NS, 'title');
      t.textContent = o.label(i) + ': ' + (o.xLabel || 'x') + ' ' + TM.fmt.short(xs[i]) + ', ' + (o.yLabel || 'y') +
        ' ' + TM.fmt.short(ys[i]);
      c.appendChild(t);
    }
    if (o.href) {
      (function (k) { c.addEventListener('click', function () { location.hash = o.href(k); }); })(i);
      c.setAttribute('class', 'pt link');
    }
    g.appendChild(c);
  }
  box.appendChild(svg);
  box.appendChild(TM.p({class: 'small muted'}, TM.fmt.int(o.n - nBad) + ' of ' + TM.fmt.int(o.n) +
    ' points drawn; ' + TM.fmt.int(nBad) + ' without a finite value on an axis.'));
  return box;
};
