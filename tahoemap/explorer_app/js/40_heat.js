// Heatmap: one cell per stored value, never aggregated, drawn with putImageData in canvases of at most TILE_PX pixels
// wide each (a browser canvas holds at most 32,767 px: a per-line heatmap of every token at real width is drawn in
// ceil(columns x zoom / 16,384) tiles; LOOKUPS-EXPLORER-141). Colours: blue < 0, grey = 0, red > 0; values beyond
// +-clip drawn at the clip colour; an empty value (NaN) is hatched. No colour depends on a flag. The table beside a
// heatmap is the full view; a click shows the exact stored value.
//
// TM.heat(o) -> {el, draw()}
// o: {rows, cols, value(r, c), text(r, c) -> exact text, rowLabel(r), colLabel(c), clip, unit, zoom, rowH, name}
TM.heat = (function () {
  var TILE_PX = 16384;
  function hex(h) { return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]; }
  var LUT = null;
  function lut() {                          // 257 colours for t in [-1, 1], linear in sRGB from blue to grey to red
    if (LUT) return LUT;
    var lo = hex('#1c5cab'), mid = hex('#e8e7e3'), hi = hex('#b3261e');
    LUT = [];
    for (var k = 0; k <= 256; k++) {
      var t = k / 128 - 1, a = t < 0 ? lo : hi, f = Math.abs(t);
      LUT.push([0, 1, 2].map(function (j) { return Math.round(mid[j] + (a[j] - mid[j]) * f); }));
    }
    return LUT;
  }
  function color(v, clip) {
    var t = Math.max(-1, Math.min(1, v / clip));
    return lut()[Math.round((t + 1) * 128)];
  }
  var NA = [205, 204, 199], NA_INK = [140, 139, 134];
  function make(o) {
    var R = o.rows, C = o.cols, clip = o.clip || 2, rowH = o.rowH || 10;
    var avail = Math.max(300, (document.getElementById('main') || document.body).clientWidth - 260);
    var zoom = o.zoom || Math.max(1, Math.min(6, Math.floor(avail / Math.max(1, C))));
    var root = TM.h('div', {class: 'heat', dataset: {heat: o.name || '', rows: R, cols: C}});
    var tools = TM.h('div', {class: 'heat-tools'});
    var legend = TM.h('div', {class: 'heat-legend'});
    var scroll = TM.h('div', {class: 'heat-scroll'});
    var detail = TM.h('div', {class: 'heat-detail', 'aria-live': 'polite'}, 'Click a cell for its stored value.');
    root.appendChild(tools);
    root.appendChild(legend);
    root.appendChild(scroll);
    root.appendChild(detail);
    var clipIn = TM.h('input', {type: 'range', min: 0.25, max: o.clipMax || 10, step: 0.25, value: clip,
      'aria-label': 'colour clip', oninput: function () { clip = +clipIn.value; draw(); }});
    var zoomSel = TM.h('select', {'aria-label': 'pixels per column', onchange: function () {
      zoom = +zoomSel.value; draw();
    }}, [1, 2, 3, 4, 6, 8].map(function (z) { return TM.h('option', {value: z, selected: z === zoom}, z + ' px'); }));
    tools.appendChild(TM.h('label', {class: 'ctl'}, 'Colour clip +-', clipIn));
    tools.appendChild(TM.h('label', {class: 'ctl'}, ' Width per column ', zoomSel));
    function legendDraw() {
      TM.clear(legend);
      legend.appendChild(TM.h('span', {class: 'lg'}, (o.unit ? o.unit + ': ' : '') + 'blue < 0, grey = 0, red > 0; ' +
        'values beyond +-' + clip + ' drawn at the clip; hatched: no value (NaN). ' + TM.fmt.int(R) + ' rows x ' +
        TM.fmt.int(C) + ' columns, every value drawn.'));
    }
    function draw() {
      var t0 = TM.now();
      TM.clear(scroll);
      var perTile = Math.max(1, Math.floor(TILE_PX / zoom)), nt = Math.ceil(C / perTile), H = R * rowH;
      scroll.dataset.tiles = nt;
      for (var tIdx = 0; tIdx < nt; tIdx++) {
        var c0 = tIdx * perTile, c1 = Math.min(C, c0 + perTile), W = (c1 - c0) * zoom;
        var cv = TM.h('canvas', {class: 'heat-canvas', width: W, height: Math.max(1, H), dataset: {c0: c0, c1: c1},
          role: 'img', 'aria-label': (o.name || 'heatmap') + ' columns ' + c0 + '-' + (c1 - 1)});
        cv.style.width = W + 'px';
        cv.style.height = Math.max(1, H) + 'px';
        var g = cv.getContext('2d'), im = g.createImageData(W, Math.max(1, H)), d = im.data;
        for (var r = 0; r < R; r++) {
          for (var c = c0; c < c1; c++) {
            var v = o.value(r, c), nan = v === null || v === undefined || isNaN(v);
            var col = nan ? NA : color(v, clip);
            for (var y = r * rowH; y < (r + 1) * rowH; y++) {
              for (var x = (c - c0) * zoom; x < (c - c0 + 1) * zoom; x++) {
                var p = (y * W + x) * 4, k = nan && ((x + y) % 4 === 0) ? NA_INK : col;
                d[p] = k[0]; d[p + 1] = k[1]; d[p + 2] = k[2]; d[p + 3] = 255;
              }
            }
          }
        }
        g.putImageData(im, 0, 0);
        (function (cvs, cc0) {
          cvs.addEventListener('click', function (e) {
            var rect = cvs.getBoundingClientRect(), cc = cc0 + Math.floor((e.clientX - rect.left) / zoom);
            var rr = Math.floor((e.clientY - rect.top) / rowH);
            if (rr < 0 || rr >= R || cc < cc0 || cc >= C) return;
            TM.clear(detail);
            detail.appendChild(TM.h('span', null, (o.rowLabel ? o.rowLabel(rr) : 'row ' + rr) + ' x ',
              o.colLabel ? o.colLabel(cc) : 'column ' + cc, ': ', TM.h('strong', {class: 'mono'},
                o.text ? o.text(rr, cc) : String(o.value(rr, cc)))));
          });
        })(cv, c0);
        scroll.appendChild(cv);
      }
      legendDraw();
      TM.time('heat.draw.' + (o.name || ''), TM.now() - t0);
    }
    draw();
    return {el: root, draw: draw, tiles: function () { return +scroll.dataset.tiles; }};
  }
  return make;
})();
TM.heat.TILE_PX = 16384;
