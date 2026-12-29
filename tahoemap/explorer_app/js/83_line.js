// The cell line page: #/line/<line:L | label>[/<tab>]. A label is resolved over the cell line id (d/keys.js), the
// cell name and the DepMap id (tables/lines of the line files); a label shared by several lines lists every match
// (LOOKUPS-EXPLORER-148). Data: the line file l (tables/lines and the line rows of atlas/effects, embed and
// comparisons, tables/drug_line_response of every drug-dose, the line vectors) and the cross-reference file xr/l.
// Tabs: overview, drugs (every drug-dose: abundance and selectivity as stored), baseline (baseline specificity of every
// token, computed in the page from tables/line_effects), xref (genotype records, definitions and units as stored),
// downloads. The lists hold every row.
TM.line = (function () {
  var TABS = [['overview', 'Overview'], ['drugs', 'Drug-doses'], ['baseline', 'Baseline'], ['similar', 'Line cosines'],
    ['comparisons', 'Comparisons'], ['xref', 'Cross-reference'], ['downloads', 'Downloads']];
  function D() { return TM.data; }
  function resolve(seg) {
    var k = TM.keyOf(seg, 'line');
    if (k !== null) return Promise.resolve(k >= 0 && k < D().L ? [k] : []);
    return TM.loadLineNames().catch(function () { return null; }).then(function () {
      var lo = String(seg).toLowerCase(), out = [], L = D().line;
      for (var l = 0; l < D().L; l++) {
        if ([L.id[l], L.name[l], L.depmap[l]].some(function (v) { return v && String(v).toLowerCase() === lo; })) {
          out.push(l);
        }
      }
      return out;
    });
  }
  function tabBar(l, cur) {
    return TM.h('nav', {class: 'tabs', 'aria-label': 'line tabs'}, TABS.map(function (t) {
      return TM.a(TM.href.line(l, t[0]), t[1], {class: t[0] === cur ? 'on' : null, dataset: {tab: t[0]}});
    }));
  }
  function tOverview(l, sh, pane) {
    var recs = TM.h('div', {class: 'cards'});
    ['line', 'atlas.effects.lines', 'embed.lines', 'comparisons.lines'].forEach(function (p) {
      if (!sh.t[p] || !sh.t[p].n) return;
      recs.appendChild(TM.h('div', {class: 'card', dataset: {part: p}}, TM.h('h3', null, p, ' ', TM.h('span',
        {class: 'muted small'}, TM.parts.src(sh, p))), TM.parts.record(sh, p, 0)));
    });
    pane.appendChild(recs);
    var t = sh.t.line;
    if (t && t.n && t.c.cellosaurus_id && t.c.cellosaurus_id.get(0)) {
      pane.appendChild(TM.p({class: 'small'}, 'Cellosaurus record: ', TM.ext('https://www.cellosaurus.org/' +
        t.c.cellosaurus_id.get(0), t.c.cellosaurus_id.get(0))));
    }
    pane.appendChild(TM.h('h2', null, 'Every part of this line file'));
    pane.appendChild(TM.parts.fileView(sh, {prefix: 'l_', keyText: 'line' + l, open: function () { return false; }}));
  }
  function tDrugs(l, sh, pane) {
    var t = sh.t.dlr;
    if (!t) { pane.appendChild(TM.p('0 of 0 rows: tables/drug_line_response is not in this file')); return; }
    pane.appendChild(TM.p('Every drug-dose (' + TM.fmt.int(t.n) + ' of ' + TM.fmt.int(D().D) + ') in this line ' +
      '(tables/drug_line_response), as stored. Default order: abundance_z ascending, then dd; sort by any column ' +
      '(sel_z descending gives the selectivity order).'));
    pane.appendChild(TM.parts.tableView(sh, 'dlr', null, {key: 'ldlr', sort: [['abundance_z', 'asc']],
      keyText: 'line' + l}).el);
  }
  // baseline specificity of every token in this line (computed in the page): spec = log2(baseline_cpm[g, l] + 1)
  // minus the median over the other lines of log2(baseline_cpm + 1), from tables/line_effects of every gene bucket
  function tBaseline(l, sh, pane) {
    var G = D().G, L = D().L, keys = TM.load.firstKeys('g', G);
    pane.appendChild(TM.p('Baseline specificity of every token in this line, computed in this page: spec = ' +
      'log2(baseline_cpm + 1) in this line minus the median over the other lines of log2(baseline_cpm + 1) ' +
      '(baseline_cpm of tables/line_effects). It reads every gene bucket (' + TM.fmt.int(keys.length) + ' files).'));
    var out = TM.h('div');
    var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'baseline'}, onclick: function () {
      btn.disabled = true;
      run();
    }}, 'compute the baseline specificity of every token');
    pane.appendChild(btn);
    pane.appendChild(out);
    function run() {
      var own = new Float64Array(G).fill(NaN), med = new Float64Array(G).fill(NaN), expd = new Int8Array(G).fill(-1);
      var prog = TM.p({class: 'small'}, '');
      out.appendChild(prog);
      return TM.load.batch('g', keys, function (g) {
        var t = g.t.le, per = {};
        for (var i = 0; i < t.n; i++) {
          var c = t.c.col.get(i), ln = t.c.line.get(i), v = Math.log2(t.c.baseline_cpm.get(i) + 1);
          if (ln === l) { own[c] = v; expd[c] = t.c.expressed && t.c.expressed.get(i) ? 1 : 0; }
          else if (!isNaN(v)) (per[c] = per[c] || []).push(v);
        }
        Object.keys(per).forEach(function (c) {
          var a = per[c].sort(function (x, y) { return x - y; }), m = a.length;
          med[c] = m ? (m % 2 ? a[(m - 1) / 2] : (a[m / 2 - 1] + a[m / 2]) / 2) : NaN;
        });
      }, function (d, k, f) { prog.textContent = d + ' of ' + k + ' gene buckets read (' + f + ' failed)'; })
        .then(function (res) {
          TM.append(out, TM.batchFailures(res, 'gene buckets'));
          out.appendChild(TM.table({key: 'spec', n: G, csv: 'line' + l + '_baseline_spec', sort: [['spec', 'desc']],
            cols: [{key: 'col', label: 'col', type: 'int', get: function (i) { return i; },
              show: function (i) { return TM.parts.link('gene', i); }},
            {key: 'log2_cpm', label: 'log2(baseline_cpm + 1)', type: 'f64', cls: 'num', computed: true,
              get: function (i) { return own[i]; }},
            {key: 'median_other', label: 'median other lines', type: 'f64', cls: 'num', computed: true,
              get: function (i) { return med[i]; }},
            {key: 'spec', label: 'spec', type: 'f64', cls: 'num', computed: true,
              get: function (i) { return own[i] - med[i]; }, doc: 'log2(baseline_cpm + 1) minus the median over the ' +
                'other ' + (L - 1) + ' lines (computed in this page)'},
            {key: 'expressed', label: 'expressed', type: 'int', cls: TM.roleCls('tables/line_effects.parquet',
              'expressed'),
              get: function (i) { return expd[i] < 0 ? null : expd[i]; },
              doc: TM.colDoc('tables/line_effects.parquet', 'expressed')}]}).el);
          TM.ready('line/baseline:done');
        });
    }
  }
  // the comparisons rows of the line: comparisons/lines and every line set with the line on a side (lines_low,
  // lines_other of comparisons/line_sets), as stored, in cset order
  function tComparisons(l, sh, pane) {
    if (sh.t['comparisons.lines'] && sh.t['comparisons.lines'].n) {
      pane.appendChild(TM.parts.record(sh, 'comparisons.lines', 0));
    }
    var box = TM.h('div');
    pane.appendChild(box);
    return TM.blockRows({el: box, kind: 'cs', part: 'comparisons.line_sets', src: 'comparisons/line_sets.parquet',
      count: TM.sets.count(), what: 'the line sets with this line on a side', ready: 'line/comparisons',
      pick: function (t, i) {
        var lo = t.c.lines_low ? t.c.lines_low.get(i) || [] : [], ot = t.c.lines_other ? t.c.lines_other.get(i) ||
          [] : [];
        return lo.indexOf(l) >= 0 ? 'low' : ot.indexOf(l) >= 0 ? 'other' : null;
      }, done: function (tab, tags) {
        box.appendChild(TM.p({class: 'kofn'}, TM.fmt.int(tab.n) + ' line sets of the comparisons have this line on ' +
          'a side (comparisons/line_sets), in cset order; each set page holds its tests.'));
        if (tab.n) {
          box.appendChild(TM.copiedTable(tab, tags, 'comparisons/line_sets.parquet', 'lsets', 'line' + l + '_sets',
            'side of this line'));
        }
      }}).catch(function (e) { pane.appendChild(TM.dataError(e, 'A set file')); });
  }
  // cosine of this line's response vector (embed/line_response_vectors) and baseline vector with every line's,
  // computed in the page from the line files (LOOKUPS-EXPLORER-191)
  function tSimilar(l, sh, pane) {
    var L = D().L, me = sh.a['embed.line_response_vectors'], mb = sh.a['embed.line_baseline_vectors'];
    if (!me) { pane.appendChild(TM.p('0 of 0 rows: embed/line_response_vectors is not in this run')); return null; }
    pane.appendChild(TM.p('Cosine of the line vectors (embed/line_response_vectors and embed/line_baseline_vectors) ' +
      'of this line and every line, computed in this page: cos = dot(a, b) / (|a| |b|), from -1 to 1; it reads ' +
      'every line file (' + L + ').'));
    function cos(a, b) {
      var s = 0, na = 0, nb = 0;
      for (var i = 0; i < a.length; i++) { s += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i]; }
      return na > 0 && nb > 0 ? s / Math.sqrt(na * nb) : NaN;
    }
    var cr = new Float64Array(L).fill(NaN), cb = new Float64Array(L).fill(NaN), keys = [];
    for (var k = 0; k < L; k++) keys.push(k);
    return TM.load.batch('l', keys, function (o, k2) {
      var v = o.a['embed.line_response_vectors'], vb = o.a['embed.line_baseline_vectors'];
      if (v) cr[k2] = cos(me.v, v.v);
      if (vb && mb) cb[k2] = cos(mb.v, vb.v);
    }).then(function (res) {
      TM.append(pane, TM.batchFailures(res, 'line files'));
      pane.appendChild(TM.table({key: 'lsim', n: L, csv: 'line' + l + '_cosines', sort: [['cos_response', 'desc']],
        cols: [{key: 'line', label: 'line', type: 'int', get: function (i) { return i; },
          show: function (i) { return TM.parts.link('line', i); }},
        {key: 'cos_response', label: 'cos (response vectors)', type: 'f64', cls: 'num', computed: true,
          get: function (i) { return cr[i]; }},
        {key: 'cos_baseline', label: 'cos (baseline vectors)', type: 'f64', cls: 'num', computed: true,
          get: function (i) { return cb[i]; }}]}).el);
    });
  }
  // the genotype definitions with the line in alt_lines or cmp_lines (xref/genotype/definitions, xr/v), as stored
  function definitions(l, pane) {
    var sec = TM.section('Cross-reference: genotype definitions with this line on a side', 'ldefs', 'tm-xref');
    pane.appendChild(sec);
    return TM.load.file('xv', 'xref.genotype.definitions').then(function (sh) {
      var t = sh.t['xref.genotype.definitions'], rows = [];
      if (!t) { sec.appendChild(TM.p('0 of 0 rows: xref/genotype/definitions is not in this run')); return; }
      for (var i = 0; i < t.n; i++) {
        var a = t.c.alt_lines ? t.c.alt_lines.get(i) || [] : [], c = t.c.cmp_lines ? t.c.cmp_lines.get(i) || [] : [];
        if (a.indexOf(l) >= 0 || c.indexOf(l) >= 0) rows.push(i);
      }
      sec.appendChild(TM.p({class: 'small'}, TM.fmt.int(rows.length) + ' of ' + TM.fmt.int(t.n) + ' definitions.'));
      if (rows.length) sec.appendChild(TM.parts.tableView(sh, 'xref.genotype.definitions', rows, {key: 'ldef',
        keyText: 'line' + l}).el);
    }, function (e) { sec.appendChild(TM.dataError(e, TM.load.path('xv', 'xref.genotype.definitions'))); });
  }
  // genotype records, definitions and units of the line, from xr/l and the unit files, as stored (no group mean)
  function tXref(l, sh, pane) {
    pane.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: xr/l (genotype records of this line as ' +
      'recorded; a gene without a record has none)'));
    return TM.load.fileAt('data', TM.load.path('xl', 0)).then(function (x) {
      var rt = x.t['xref.genotype.records'], nrec = rt ? (TM.parts.keyRows(rt, 'line', l) || []).length : 0;
      pane.appendChild(TM.p({dataset: {records: nrec}}, nrec ? TM.fmt.int(nrec) + ' genotype records of this line ' +
        '(xref/genotype/records), as recorded, in the parts below.' : 'no record (xref/genotype/records has no row ' +
        'of this line)'));
      pane.appendChild(TM.parts.fileView(x, {xref: true, key: l, keyCols: ['line'], prefix: 'xl_', keyText: 'line' + l,
        open: function (p) { return /genotype\.(lines|records)$/.test(p); }}));
      return definitions(l, pane).then(function () {
        var sec = TM.section('Cross-reference: genotype units with this line on a side', 'lunits', 'tm-xref');
        pane.appendChild(sec);
        return TM.blockRows({el: sec, kind: 'xu', part: 'xref.genotype.units', src: 'xref/genotype/units.parquet',
          count: TM.units.count(), what: 'the genotype units with this line on a side', ready: 'line/xref',
          pick: function (t, i) {
            var alt = t.c.alt_lines.get(i) || [], cmp = t.c.cmp_lines.get(i) || [];
            return alt.indexOf(l) >= 0 ? 'alt' : cmp.indexOf(l) >= 0 ? 'cmp' : null;
          }, done: function (tab, tags) {
            sec.appendChild(TM.p({class: 'small'}, TM.fmt.int(tab.n) + ' units name this line in alt_lines or ' +
              'cmp_lines (xref/genotype/units), in geno_unit order.'));
            if (tab.n) {
              sec.appendChild(TM.copiedTable(tab, tags, 'xref/genotype/units.parquet', 'lu', 'line' + l + '_units',
                'side of this line'));
            }
          }});
      });
    }, function (e) { pane.appendChild(TM.dataError(e, 'The cross-reference file of the lines (xr/l.js)')); });
  }
  function tDownloads(l, sh, pane) {
    var ul = TM.h('ul', {class: 'files'});
    [TM.load.path('l', l), TM.load.path('xl', 0)].forEach(function (rel) {
      var v = TM.load.volumeOf(rel, 'data');
      ul.appendChild(TM.h('li', null, TM.h('code', null, rel), ' (volume ' + v + '): ',
        TM.load.sources(v).map(function (s, j) { return [j ? ' | ' : '', TM.a(s.base + rel, s.label)]; })));
    });
    pane.appendChild(ul);
  }
  function page(ctx) {
    var main = ctx.main, seg = ctx.segs[1] || '';
    return resolve(seg).then(function (ls) {
      if (!ctx.live()) return null;
      if (ls.length !== 1) {
        main.appendChild(TM.h('h1', null, 'Cell line "' + seg + '"'));
        main.appendChild(ls.length ? TM.h('div', null, TM.p(ls.length + ' lines match; give the key (line:<line>):'),
          TM.h('ul', {class: 'cands'}, ls.map(function (l) { return TM.h('li', null, TM.parts.link('line', l)); }))) :
          TM.p('No line has this cell line id, cell name or DepMap id. ', TM.a(TM.href.search(seg), 'Search'), '.'));
        TM.ready('line:candidates');
        return null;
      }
      var l = ls[0], tab = ctx.segs[2] || 'overview';
      if (!TABS.some(function (t) { return t[0] === tab; })) tab = 'overview';
      return TM.load.file('l', l).then(function (sh) {
        if (!ctx.live()) return null;
        main.appendChild(TM.h('h1', null, TM.lineLabel(l), TM.h('span', {class: 'sym-sub'}, ' line ' + l)));
        main.appendChild(TM.p({class: 'small'}, 'cell_line_id ' + D().line.id[l] + (D().line.noLineId[l] ?
          ' (the group of cells without a line id)' : '')));
        var vl = TM.vaultLink('line', l);
        if (vl) main.appendChild(TM.p({class: 'small'}, vl));
        main.appendChild(tabBar(l, tab));
        var pane = TM.h('div', {class: 'tabpane', dataset: {tab: tab}});
        main.appendChild(pane);
        var fn = {overview: tOverview, drugs: tDrugs, baseline: tBaseline, similar: tSimilar,
          comparisons: tComparisons, xref: tXref, downloads: tDownloads}[tab];
        return Promise.resolve(fn(l, sh, pane)).then(function () { if (ctx.live()) TM.ready('line/' + tab); });
      }, function (e) {
        main.appendChild(TM.dataError(e, 'The file of this line'));
        TM.ready('line:error');
      });
    });
  }
  return {page: page, TABS: TABS};
})();
TM.pages.line = function (ctx) { return TM.line.page(ctx); };
