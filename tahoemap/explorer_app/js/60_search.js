// Search (navigation only: it decides no number; R7). Finds gene tokens by label, symbol, token id and Ensembl id
// (d/search/<k>.js), drugs and drug-doses by label (d/keys.js), lines by cell line id (d/keys.js) and by cell name and
// DepMap id (the l files, read on the first search), plates by label, and every key form: col:<col>, dd:<dd>,
// drug:<drug_rank>, line:<line>, plate:<plate>, module:<module> (or M<module>), set:<cset>, unit:<geno_unit>.
// Matches rank by tier (whole value, start of the value, inside the value), then text length, then text, then key.
// Cross-reference terms (annotations, genotype records) are searched only when "search cross-references" is ticked:
// they come from xr/search.js and are listed under "Cross-reference:" (R1).
TM.search = (function () {
  var KINDS = [['gene', 'Gene tokens'], ['drug', 'Drugs'], ['dd', 'Drug-doses'], ['line', 'Cell lines'],
    ['plate', 'Plates'], ['module', 'Modules'], ['set', 'Line sets'], ['unit', 'Genotype units']];
  var PER_GROUP = 5;
  function norm(s) { return String(s === null || s === undefined ? '' : s).toLowerCase(); }
  function tier(v, q) {
    var t = norm(v);
    if (!t) return -1;
    if (t === q) return 0;
    if (t.indexOf(q) === 0) return 1;
    if (t.indexOf(q) > 0) return 2;
    return -1;
  }
  // every match of q: [{kind, key, text, field, tier}]
  function find(q) {
    var D = TM.data, out = [], qq = norm(q).trim();
    if (!qq) return out;
    function add(kind, key, field, value) {
      var t = tier(value, qq);
      if (t >= 0) out.push({kind: kind, key: key, field: field, text: String(value), tier: t});
    }
    var km = /^(col|dd|drug|line|plate|module|set|unit):(-?\d+)$/.exec(qq) || (/^m(\d+)$/.exec(qq) ?
      ['', 'module', /^m(\d+)$/.exec(qq)[1]] : null);
    if (km) {
      var kind = km[1] === 'col' ? 'gene' : km[1], k = +km[2], lim = {gene: D.G, dd: D.D, drug: D.DR, line: D.L,
        plate: D.P, module: Infinity, set: Infinity, unit: Infinity}[kind];
      if (k >= 0 && k < lim) out.push({kind: kind, key: k, field: 'key', text: km[1] + ':' + k, tier: 0});
      return out;
    }
    var G = D.gene;
    for (var c = 0; c < D.G; c++) {
      var best = null;
      [['label', G.label[c]], ['symbol', G.symbol[c]], ['token_id', G.token[c]], ['ensembl_id', G.ensembl[c]]]
        .forEach(function (f) {
          var t = tier(f[1], qq);
          if (t >= 0 && (!best || t < best.tier)) {
            best = {kind: 'gene', key: c, field: f[0], text: String(f[1]), tier: t};
          }
        });
      if (best) out.push(best);
    }
    D.drug.label.forEach(function (lab, r) { add('drug', r, 'drug', lab); });
    for (var dd = 0; dd < D.D; dd++) add('dd', dd, 'drug and dose', D.dd.label[dd]);
    for (var l = 0; l < D.L; l++) {
      var bl = null;
      [['cell_line_id', D.line.id[l]], ['cell_name', D.line.name[l]], ['depmap_id', D.line.depmap[l]]].forEach(
        function (f) {
          var t = tier(f[1], qq);
          if (t >= 0 && (!bl || t < bl.tier)) bl = {kind: 'line', key: l, field: f[0], text: String(f[1]), tier: t};
        });
      if (bl) out.push(bl);
    }
    D.plate.label.forEach(function (lab, p) { add('plate', p, 'plate_label', lab); });
    out.sort(function (a, b) {
      return a.tier - b.tier || a.text.length - b.text.length || (a.text < b.text ? -1 : a.text > b.text ? 1 : 0) ||
        a.key - b.key;
    });
    return out;
  }
  function href(m) {
    return {gene: TM.href.gene, drug: TM.href.drug, dd: TM.href.dd, line: TM.href.line, plate: TM.href.plate,
      module: TM.href.module, set: TM.href.set, unit: TM.href.unit}[m.kind](m.key);
  }
  function label(m) {
    return {gene: TM.geneLabel, drug: TM.drugLabel, dd: TM.ddLabel, line: TM.lineLabel, plate: TM.plateLabel,
      module: function (k) { return 'M' + k; }, set: function (k) { return 'set ' + k; },
      unit: function (k) { return 'unit ' + k; }}[m.kind](m.key);
  }
  function keyText(m) {
    return {gene: 'col:', drug: 'drug:', dd: 'dd:', line: 'line:', plate: 'plate:', module: 'module:', set: 'set:',
      unit: 'unit:'}[m.kind] + m.key;
  }
  function lev(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 3;
    var d = [], i, j;
    for (i = 0; i <= a.length; i++) d[i] = [i];
    for (j = 0; j <= b.length; j++) d[0][j] = j;
    for (i = 1; i <= a.length; i++) {
      for (j = 1; j <= b.length; j++) {
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      }
    }
    return d[a.length][b.length];
  }
  function suggest(q) {
    var qq = norm(q), out = [], D = TM.data;
    for (var c = 0; c < D.G && out.length < 10; c++) {
      if (lev(norm(D.gene.symbol[c]), qq) <= 2) out.push({kind: 'gene', key: c});
    }
    D.drug.label.forEach(function (lab, r) { if (out.length < 10 && lev(norm(lab), qq) <= 2) out.push({kind: 'drug',
      key: r}); });
    return out;
  }
  function box(o) {
    o = o || {};
    var wrap = TM.h('div', {class: 'searchbox' + (o.big ? ' big' : '')});
    var inp = TM.h('input', {type: 'search', class: 'sq', placeholder: 'gene, drug, line, plate or key (col:12)',
      'aria-label': 'search', autocomplete: 'off', spellcheck: 'false'});
    var drop = TM.h('div', {class: 'sdrop', hidden: true, role: 'listbox'});
    wrap.appendChild(inp);
    wrap.appendChild(drop);
    function render() {
      var q = inp.value.trim();
      TM.clear(drop);
      if (!q) { drop.hidden = true; return; }
      var ms = find(q), by = {};
      ms.forEach(function (m) { (by[m.kind] = by[m.kind] || []).push(m); });
      KINDS.forEach(function (k) {
        var list = by[k[0]];
        if (!list) return;
        drop.appendChild(TM.h('div', {class: 'sd-group'}, k[1]));
        list.slice(0, PER_GROUP).forEach(function (m) {
          drop.appendChild(TM.a(href(m), [label(m), ' ', TM.h('span', {class: 'sd-field'}, keyText(m),
            m.field !== 'key' ? [' (' + m.field + ': ', TM.h('span', {class: m.field === 'token_id' ? 'tm-token' :
            'tm-label'}, m.text), ')'] : '')]));
        });
        if (list.length > PER_GROUP) {
          drop.appendChild(TM.a(TM.href.search(q), PER_GROUP + ' of ' + TM.fmt.int(list.length) + ' shown - all ' +
            TM.fmt.int(list.length) + ' on the results page', {class: 'sd-more'}));
        }
      });
      if (!ms.length) drop.appendChild(TM.h('div', {class: 'sd-none'}, 'no label matches; ',
        TM.a(TM.href.search(q), 'results page'), ' (it also searches cross-references when ticked)'));
      drop.hidden = false;
    }
    inp.addEventListener('input', TM.debounce(function () {
      if (TM.data.L && !TM._lines) TM.loadLineNames().then(render, function () {});
      render();
    }, 120));
    inp.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        drop.hidden = true;
        var ms = find(inp.value.trim());
        if (ms.length === 1 || (ms.length && ms[0].tier === 0 && (ms.length < 2 || ms[1].tier > 0))) {
          location.hash = href(ms[0]);
        } else {
          location.hash = TM.href.search(inp.value.trim());
        }
      } else if (e.key === 'Escape') {
        drop.hidden = true;
      }
    });
    document.addEventListener('click', function (e) { if (!wrap.contains(e.target)) drop.hidden = true; });
    return wrap;
  }
  // the results page: every match, grouped by kind; the cross-reference terms when ticked
  function page(ctx) {
    var q = ctx.segs.slice(1).join('/'), main = ctx.main, xr = ctx.params.get('xref') === '1';
    main.appendChild(TM.h('h1', null, 'Search: ' + q));
    main.appendChild(TM.search.box({big: true}));
    var tick = TM.h('input', {type: 'checkbox', checked: xr, dataset: {act: 'xref-search'}, onchange: function () {
      TM.route.setParams({xref: tick.checked ? '1' : null});
      TM.route.render();
    }});
    main.appendChild(TM.h('label', {class: 'ctl'}, tick, ' search cross-references (annotations, genotype records; ' +
      'reads xr/search.js)'));
    var res = TM.h('div', {class: 'results'});
    main.appendChild(res);
    return TM.loadLineNames().catch(function () { return null; }).then(function () {
      var ms = find(q), by = {};
      ms.forEach(function (m) { (by[m.kind] = by[m.kind] || []).push(m); });
      res.appendChild(TM.p({dataset: {total: ms.length}}, TM.fmt.int(ms.length) + ' matches of labels and keys.'));
      KINDS.forEach(function (k) {
        var list = by[k[0]];
        if (!list) return;
        var sec = TM.section(k[1] + ' (' + TM.fmt.int(list.length) + ')');
        sec.dataset.kind = k[0];
        sec.appendChild(TM.h('ul', {class: 'hits'}, list.map(function (m) {
          return TM.h('li', null, TM.a(href(m), label(m)), ' ', TM.h('span', {class: 'muted'}, keyText(m),
            m.field !== 'key' ? [' (' + m.field + ': ', TM.h('span', {class: m.field === 'token_id' ? 'tm-token' :
            'tm-label'}, m.text), ')'] : ''));
        })));
        res.appendChild(sec);
      });
      if (!ms.length) {
        var sg = suggest(q);
        if (sg.length) {
          res.appendChild(TM.p('Labels within two edits: ', sg.map(function (m, j) {
            return [j ? ', ' : '', TM.a(href(m), label(m))];
          })));
        }
      }
      if (!xr) { TM.ready('search'); return null; }
      return xrefResults(q, res).then(function () { TM.ready('search'); });
    });
  }
  function xrefResults(q, res) {
    var sec = TM.section('Cross-reference: terms matching "' + q + '"', null, 'tm-xref');
    res.appendChild(sec);
    return TM.load.fileAt('data', 'xr/search.js').then(function (sh) {
      var t = sh.t.terms, c = {};
      t.cols.forEach(function (x) { c[x.name] = x; });
      var qq = norm(q), hits = [];
      for (var i = 0; i < t.n; i++) {
        if (norm(c.term.get(i)).indexOf(qq) >= 0) hits.push(i);
      }
      sec.appendChild(TM.p(TM.fmt.int(hits.length) + ' of ' + TM.fmt.int(t.n) + ' cross-reference terms contain "' +
        q + '" (all: xr/search.js).'));
      var tab = TM.table({key: 'xs', n: hits.length, csv: 'xref_search', cols: [
        {key: 'entity', label: 'entity', type: 'str', get: function (i) { return c.entity.get(hits[i]); }},
        {key: 'key', label: 'key', type: 'int', get: function (i) { return c.key.get(hits[i]); },
          show: function (i) {
            var e = c.entity.get(hits[i]), k = c.key.get(hits[i]);
            var f = {gene: TM.geneLink, drug: TM.drugLink, line: TM.lineLink}[e];
            return f ? f(k) : String(k);
          }},
        {key: 'field', label: 'field', type: 'str', get: function (i) { return c.field.get(hits[i]); }},
        {key: 'term', label: 'term', type: 'str', get: function (i) { return c.term.get(hits[i]); }}]});
      sec.appendChild(tab.el);
    }, function (e) { sec.appendChild(TM.dataError(e, 'The cross-reference search terms (xr/search.js)')); });
  }
  return {box: box, page: page, find: find, href: href, label: label};
})();
TM.pages.search = function (ctx) { return TM.search.page(ctx); };
