// The drug-dose page: #/dd/<dd>[/<tab>]. Data: the drug-dose file p (pooled arrays over every token, the drug-dose
// rows of atlas/effects, tables and embed, the line rows of tables/drug_line_response, every similarity row, the
// drug-dose pairs) and, for the per-line values, the y file (written with --line-dd).
// Tabs: overview, genes (every token: pooled arrays as stored, with the volcano of z against -log10 q from the stored
// log10_q), lines (every line: tables/drug_line_response with the per-line abundance arrays of atlas/effects),
// similar (every stored row of embed/drug_similarity by rank), pairs, wells, comparisons, perline, xref, downloads.
TM.dd = (function () {
  var TABS = [['overview', 'Overview'], ['genes', 'Tokens'], ['lines', 'Lines'], ['similar', 'Similar'],
    ['pairs', 'Drug-dose pairs'], ['wells', 'Wells'], ['comparisons', 'Comparisons'], ['perline', 'Per-line'],
    ['xref', 'Cross-reference'], ['downloads', 'Downloads']];
  var SHOWN = 10;
  var POOLED = ['lfc', 'lfc_W0', 'atlas.effects.DD_lfc_raw', 'z', 'z_unscaled', 'atlas.effects.DD_log10_pup',
    'atlas.effects.DD_log10_pdn', 'atlas.effects.DD_log10_qup', 'atlas.effects.DD_log10_qdn',
    'atlas.effects.DD_log10_qup_unscaled', 'atlas.effects.DD_log10_qdn_unscaled', 'atlas.effects.DD_qup',
    'atlas.effects.DD_qdn', 'atlas.effects.DD_qup_unscaled', 'atlas.effects.DD_qdn_unscaled', 'call',
    'call_unscaled', 'poseff', 'atlas.effects.DD_log10_pup_unscaled', 'atlas.effects.DD_log10_pdn_unscaled'];
  function D() { return TM.data; }
  function tabBar(dd, cur) {
    return TM.h('nav', {class: 'tabs', 'aria-label': 'drug-dose tabs'}, TABS.map(function (t) {
      return TM.a(TM.href.dd(dd, t[0]), t[1], {class: t[0] === cur ? 'on' : null, dataset: {tab: t[0]}});
    }));
  }
  // the q text of a pooled q array: from its stored log10 twin (DD_qup -> DD_log10_qup; R8)
  function qTwin(sh, name) {
    var m = /^(atlas\.effects\.DD_)q(up|dn)(_unscaled)?$/.exec(name);
    return m ? sh.a[m[1] + 'log10_q' + m[2] + (m[3] || '')] : null;
  }
  function geneCols(sh) {
    var cols = [{key: 'col', label: 'col', type: 'int', simple: true, get: function (i) { return i; },
      show: function (i) { return TM.parts.link('gene', i); }}];
    POOLED.forEach(function (n) {
      var a = sh.a[n];
      if (!a) return;
      var tw = qTwin(sh, n), type = a.t === 'f32' ? 'f32' : 'int';
      var c = {key: n, label: n.replace(/^atlas\.effects\./, ''), type: type, cls: 'num',
        simple: ['lfc', 'lfc_W0', 'z', 'z_unscaled', 'call', 'call_unscaled'].indexOf(n) >= 0,
        doc: TM.colDoc(TM.parts.src(sh, n), 'value'), get: function (i) { return a.v[i]; }};
      if (tw) {
        c.show = function (i) {
          return TM.h('span', {title: 'stored float32 ' + TM.csv.f32(a.v[i]) + '; text from its log10 twin (R8)'},
            TM.fmt.qlog(tw.v[i]));
        };
      }
      cols.push(c);
    });
    return cols;
  }
  // the first SHOWN tokens by z with their competition rank, k of N with the rows tied with row k (R4), every
  // corrected value beside its twin (R9: lfc_W0, z_unscaled, q unscaled, call_unscaled)
  function topList(sh, title, test, desc) {
    var z = sh.a.z, G = D().G, idx = [];
    for (var i = 0; i < G; i++) if (test(z.v[i])) idx.push(i);
    idx.sort(function (a, b) { return (desc ? z.v[b] - z.v[a] : z.v[a] - z.v[b]) || a - b; });
    var top = TM.topK(idx, SHOWN, function (j) { return z.v[j]; });
    var box = TM.h('div', {class: 'card', dataset: {list: title}});
    box.appendChild(TM.h('h3', null, title));
    box.appendChild(TM.p({class: 'kofn', dataset: {tied: top.tied}}, TM.topKText(top, 'tab Tokens')));
    var side = desc ? 'up' : 'dn', q = 'atlas.effects.DD_log10_q' + side, qu = q + '_unscaled';
    var names = ['lfc', 'lfc_W0', 'z', 'z_unscaled', q, qu, 'call', 'call_unscaled'].filter(function (n) {
      return sh.a[n]; });
    var tb = TM.markCols(TM.h('table', {class: 'grid small'}), ['col'].concat(names), POOLED.filter(function (n) {
      return sh.a[n]; }));
    tb.appendChild(TM.h('tr', null, ['rank (z)', 'col'].concat(names.map(function (n) {
      return n === q ? 'q ' + side + ' (from DD_log10_q' + side + ')' : n === qu ? 'q ' + side + ' unscaled (from ' +
        'DD_log10_q' + side + '_unscaled)' : n;
    })).map(function (h) { return TM.h('th', null, h); })));
    top.rows.forEach(function (j, r) {
      tb.appendChild(TM.h('tr', null, TM.h('td', {class: 'num rankcol'}, top.rank[r]),
        TM.h('td', null, TM.parts.link('gene', j)), names.map(function (n) {
          var v = sh.a[n].v[j];
          if (n === q || n === qu) return TM.h('td', {class: 'num'}, TM.fmt.qlog(v));
          if (/^call/.test(n)) return TM.h('td', {class: 'num'}, String(v));
          return TM.h('td', {class: 'num'}, TM.fmt.num(v, 'f32'));
        })));
    });
    box.appendChild(tb);
    return box;
  }
  function tOverview(dd, sh, pane) {
    var ab = TM.parts.absent(sh, 'z', 'atlas/effects/DD_z');
    if (ab) { pane.appendChild(ab); return; }
    var cards = TM.h('div', {class: 'cards'});
    cards.appendChild(topList(sh, 'Tokens with z > 0, by z descending, then col', function (v) { return v > 0; },
      true));
    cards.appendChild(topList(sh, 'Tokens with z < 0, by z ascending, then col', function (v) { return v < 0; },
      false));
    pane.appendChild(cards);
    var recs = TM.h('div', {class: 'cards'});
    ['atlas.effects.keys.dds', 'atlas.effects.drugdoses', 'tables.drugdoses', 'embed.drugdoses',
      'comparisons.drugdoses'].forEach(function (p) {
      if (!sh.t[p] || !sh.t[p].n) return;
      var c = TM.h('div', {class: 'card', dataset: {part: p}}, TM.h('h3', null, p, ' ', TM.h('span',
        {class: 'muted small'}, TM.parts.src(sh, p))));
      c.appendChild(TM.parts.record(sh, p, 0));
      recs.appendChild(c);
    });
    pane.appendChild(recs);
    pane.appendChild(TM.h('h2', null, 'Every part of this drug-dose file'));
    pane.appendChild(TM.parts.fileView(sh, {prefix: 'p_', keyText: 'dd' + dd, open: function () { return false; }}));
  }
  function tGenes(dd, sh, pane) {
    var G = D().G;
    pane.appendChild(TM.p('Every token (' + TM.fmt.int(G) + ') at this drug-dose: the pooled arrays of ' +
      'atlas/effects as stored (twins beside each value). q prints from the stored log10_q.'));
    var side = TM.h('select', {'aria-label': 'volcano side', dataset: {act: 'volcano-side'}},
      TM.h('option', {value: 'up'}, 'q of z > 0 (DD_log10_qup)'), TM.h('option', {value: 'dn'},
        'q of z < 0 (DD_log10_qdn)'));
    var plotBox = TM.h('div');
    function plot() {
      TM.clear(plotBox);
      var z = sh.a.z, lq = sh.a['atlas.effects.DD_log10_q' + side.value];
      if (!z || !lq) { plotBox.appendChild(TM.p('0 of 0 points: z or log10_q is not in this file')); return; }
      plotBox.appendChild(TM.scatter({name: 'volcano', n: G, x: function (i) { return z.v[i]; },
        y: function (i) { return -lq.v[i]; }, xLabel: 'z', yLabel: '-log10 q (stored log10_q)',
        title: 'z against -log10 q of every token', label: function (i) { return TM.geneLabel(i); },
        href: function (i) { return TM.href.gene(i); }}));
    }
    side.addEventListener('change', plot);
    pane.appendChild(TM.h('label', {class: 'ctl'}, 'Volcano: ', side));
    pane.appendChild(plotBox);
    plot();
    pane.appendChild(TM.table({key: 'pg', n: G, cols: geneCols(sh), sort: [['z', 'desc']], csv: 'dd' + dd +
      '_tokens'}).el);
  }
  function tLines(dd, sh, pane) {
    var t = sh.t.dlr, L = D().L;
    if (!t) { pane.appendChild(TM.p('0 of 0 rows: tables/drug_line_response is not in this file')); return; }
    var byLine = {};
    for (var i = 0; i < t.n; i++) byLine[t.c.line.get(i)] = i;
    pane.appendChild(TM.p('Every line (' + L + ') at this drug-dose: tables/drug_line_response with the per-line ' +
      'arrays of atlas/effects (DD_A, DD_Az, DD_beta, DD_rcor and their uncorrected twins) and the ids of the ' +
      'line-level flags of this drug-dose set at the line. Order: sel_z descending, then line.'));
    var base = TM.parts.cols(t, TM.parts.src(sh, 'dlr'), null);
    var rowOf = function (l) { return byLine[l]; };
    var cols = [{key: 'line', label: 'line', type: 'int', get: function (l) { return l; },
      show: function (l) { return TM.parts.link('line', l); }}];
    base.forEach(function (c) {
      if (c.key === 'line' || c.key === 'dd') return;
      cols.push(Object.assign({}, c, {get: function (l) { return rowOf(l) === undefined ? null : c.get(rowOf(l)); },
        show: c.show ? function (l) { return rowOf(l) === undefined ? '' : c.show(rowOf(l)); } : undefined}));
    });
    Object.keys(sh.a).forEach(function (n) {
      var a = sh.a[n], path = TM.parts.src(sh, n);
      if (a.shape.length !== 1 || a.shape[0] !== L || TM.parts.isFlag(path)) return;
      cols.push({key: n, label: n.replace(/^atlas\.effects\./, ''), type: a.t === 'f32' ? 'f32' : 'int', cls: 'num',
        doc: TM.colDoc(path, 'value'), get: function (l) { return a.v[l]; }});
    });
    var fl = Object.keys(sh.a).filter(function (n) {
      var a = sh.a[n];
      return TM.parts.isFlag(TM.parts.src(sh, n)) && a.shape.length === 1 && a.shape[0] === L;
    });
    if (fl.length) {
      cols.push({key: 'flag_ids', label: 'flag_ids', type: 'str', flag: true, cls: 'tm-flag', computed: true,
        doc: 'ids of the (drug-dose, line) flags set at the line (flag masks of this file)',
        get: function (l) { return fl.filter(function (n) { return sh.a[n].v[l]; }).map(function (n) {
          return n.replace(/^.*flags\./, ''); }).join(';'); },
        show: function (l) { return TM.flagCell(fl.filter(function (n) { return sh.a[n].v[l]; }).map(function (n) {
          return n.replace(/^.*flags\./, ''); }).join(';')); }});
    }
    pane.appendChild(TM.table({key: 'dlr', n: L, cols: cols, sort: [['sel_z', 'desc']], csv: 'dd' + dd + '_lines'}).el);
  }
  function tSimilar(dd, sh, pane) {
    var t = sh.t.sim;
    if (!t) { pane.appendChild(TM.p('0 of 0 rows: embed/drug_similarity is not in this file')); return; }
    var ofn = t.n ? t.c.of_n.get(0) : 0;
    pane.appendChild(TM.p({class: 'kofn'}, 'Every stored row of embed/drug_similarity for this drug-dose: ' +
      TM.kofn(t.n, ofn) + '; cos_pooled is the cosine of the pooled drug-dose vectors, from -1 to 1. Order: the ' +
      'stored rank (abs value of cos_pooled descending, ties in a rank_tie_group).'));
    var finite = 0;
    for (var i = 0; i < t.n; i++) if (!isNaN(t.c.cos_pooled.get(i))) finite++;
    if (!finite) {
      pane.appendChild(TM.p({dataset: {nosignature: 1}}, 'This drug-dose has no pooled signature (every cos_pooled ' +
        'is empty): the stored rows are listed first ' + TM.fmt.int(t.n) + ' in row order (the stored rank).'));
    }
    pane.appendChild(TM.parts.tableView(sh, 'sim', null, {key: 'sim', sort: [['rank', 'asc']], keyText: 'dd' + dd}).el);
  }
  function tPairs(dd, sh, pane) {
    ['ddpairs', 'ddpairsb', 'tables.drug_dose_pairs'].forEach(function (p) {
      if (!sh.t[p]) return;
      pane.appendChild(TM.h('h3', null, p + ' (' + TM.fmt.int(sh.t[p].n) + ' rows; ', TM.h('span', {class: 'muted'},
        TM.parts.src(sh, p)), ')'));
      pane.appendChild(TM.parts.tableView(sh, p, null, {key: p.replace(/\./g, '_'), keyText: 'dd' + dd}).el);
    });
  }
  function tWells(dd, sh, pane) {
    pane.appendChild(TM.vehicleLine());
    return TM.plates.load().then(function (pls) {
      var rows = [];
      pls.forEach(function (pl) {
        var t = pl.t.wells;
        if (!t || !t.c.dd) return;
        for (var i = 0; i < t.n; i++) if (t.c.dd.get(i) === dd) rows.push([pl, i]);
      });
      pane.appendChild(TM.p('The wells of this drug-dose (tables/wells rows with dd = ' + dd + '): ' +
        TM.fmt.int(rows.length) + ' wells.'));
      var pls2 = {};
      rows.forEach(function (x) { (pls2[x[0].path] = pls2[x[0].path] || [x[0], []])[1].push(x[1]); });
      Object.keys(pls2).sort().forEach(function (k) {
        var pl = pls2[k][0];
        pane.appendChild(TM.h('h3', null, 'Plate ', TM.parts.link('plate', pl.meta.keys ? pl.meta.keys[0] :
          pl.t.plate.c.plate.get(0))));
        pane.appendChild(TM.parts.tableView(pl, 'wells', pls2[k][1], {key: 'w' + k.replace(/\W/g, ''),
          keyText: 'dd' + dd}).el);
      });
    });
  }
  // the comparisons rows of this drug-dose: the set tests at this dd. The p part 'cmp' (spec 6.3: cells, selectivity
  // and level_dd rows of the dd) when the run's p files hold it; else the arrays (sets x dd) of every cs file read
  // after the reader asks, the values at this dd copied as each file is read (no file kept)
  function tComparisons(dd, sh, pane) {
    if (sh.t['comparisons.drugdoses'] && sh.t['comparisons.drugdoses'].n) {
      pane.appendChild(TM.parts.record(sh, 'comparisons.drugdoses', 0));
    }
    pane.appendChild(TM.p('The tests of the line sets at this drug-dose (comparisons set_tests_cells and ' +
      'set_tests_selectivity at column dd of every set file cs/).'));
    var own = Object.keys(sh.t).concat(Object.keys(sh.a)).filter(function (p) {
      return /^comparisons\/(set_tests_(cells|selectivity)|level_dd)/.test(TM.parts.src(sh, p));
    });
    if (own.length) {
      pane.appendChild(TM.parts.fileView(sh, {prefix: 'pc_', keyText: 'dd' + dd, only: function (p) {
        return own.indexOf(p) >= 0; }, open: function () { return true; }}));
      return null;
    }
    var box = TM.h('div');
    pane.appendChild(box);
    return TM.sets.count().then(function (n) {
      var keys = TM.load.firstKeys('cs', n || 0), cset = [], vals = {}, src = {};
      var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'read-cs'}, onclick: function () {
        btn.disabled = true;
        var prog = TM.p({class: 'small'}, '');
        box.appendChild(prog);
        TM.load.batch('cs', keys, function (cs) {
          var names = Object.keys(cs.a).filter(function (nm) {
            var a = cs.a[nm];
            return a.shape.length === 2 && a.shape[1] === D().D && /set_tests_(cells|selectivity)\./.test(nm);
          });
          (cs.meta.keys || []).forEach(function (k, j) {
            cset.push(k);
            names.forEach(function (nm) {
              if (!vals[nm]) { vals[nm] = []; src[nm] = TM.parts.src(cs, nm); }
              vals[nm][cset.length - 1] = cs.a[nm].v[j * D().D + dd];
            });
          });
        }, function (d, m, fl) { prog.textContent = d + ' of ' + m + ' set files read (' + fl + ' failed)'; })
          .then(function (res) {
            TM.append(box, TM.batchFailures(res, 'set files'));
            var cols = [{key: 'cset', label: 'cset', type: 'int', get: function (i) { return cset[i]; },
              show: function (i) { return TM.parts.link('set', cset[i]); }}];
            Object.keys(vals).sort().forEach(function (nm) {
              cols.push({key: nm, label: nm.replace(/^comparisons\./, ''), type: 'f32', cls: 'num',
                doc: TM.colDoc(src[nm], 'value'), get: function (i) {
                  var v = vals[nm][i]; return v === undefined ? null : v; }});
            });
            box.appendChild(TM.table({key: 'cmpdd', n: cset.length, cols: cols, sort: [['comparisons.' +
              'set_tests_cells.log10_q', 'asc']], csv: 'dd' + dd + '_set_tests'}).el);
            TM.ready('dd/comparisons:done');
          });
      }}, 'read the set tests at this drug-dose: ' + TM.fmt.int(keys.length) + ' set files (' +
        (keys.length ? TM.load.path('cs', keys[0]) + ' to ' + TM.load.path('cs', keys[keys.length - 1]) : '') +
        ', ' + TM.fmt.int(n || 0) + ' line sets); the page keeps the values at this drug-dose only');
      box.appendChild(btn);
    }, function (e) { pane.appendChild(TM.dataError(e, 'd/files.js')); });
  }
  // per-line values of every token at this drug-dose: the y file (--line-dd); the long table is read per page
  function tPerline(dd, sh, pane) {
    var L = D().L, G = D().G, rel = TM.load.path('y', dd);
    if (!TM.load.volumeOf(rel, 'data_dd')) {
      pane.appendChild(TM.p('The per-line values of every token at one drug-dose are written as y files with ' +
        '--line-dd, and this run has no data_dd volume. The same values are in the token files: the tab Lines of ' +
        'each token page (', TM.a(TM.href.gene(0, 'lines'), 'first token'), ') holds every (drug-dose, line) cell ' +
        'of the token.'));
      return null;
    }
    return TM.load.file('y', dd).then(function (y) {
      var names = Object.keys(y.a).sort(), n = G * L;
      pane.appendChild(TM.p('Every (token, line) cell at this drug-dose (' + TM.fmt.int(n) + ' rows), from ' + rel +
        ' (float16); the table builds the rows of the page shown only.'));
      var cols = [{key: 'col', label: 'col', type: 'int', get: function (i) { return Math.floor(i / L); },
        show: function (i) { return TM.parts.link('gene', Math.floor(i / L)); }},
      {key: 'line', label: 'line', type: 'int', get: function (i) { return i % L; },
        show: function (i) { return TM.parts.link('line', i % L); }}];
      names.forEach(function (k) {
        var a = y.a[k];
        cols.push({key: k, label: k, type: 'f16', cls: 'num', get: function (i) { return a.v[i]; },
          text: function (i) { return isNaN(a.v[i]) ? '' : TM.csv.f16(a.v[i], a.raw[i]); }});
      });
      pane.appendChild(TM.table({key: 'yl', n: n, cols: cols, sizes: [100, 1000, 16384], csv: 'dd' + dd +
        '_per_line'}).el);
    }, function (e) { pane.appendChild(TM.dataError(e, 'The per-line file of this drug-dose (' + rel + ')')); });
  }
  function tXref(dd, sh, pane) {
    var r = D().dd.drugRank[dd];
    pane.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: rows of this drug-dose in xr/dr (drug ',
      TM.drugLink(r), ')'));
    return TM.load.file('xd', r).then(function (x) {
      pane.appendChild(TM.parts.fileView(x, {xref: true, key: dd, keyCols: ['dd', 'dd_b'], pos: null, prefix: 'xd_',
        keyText: 'dd' + dd, open: function (p) { return p === 'xref.crossref.dds'; }}));
    }, function (e) { pane.appendChild(TM.dataError(e, 'The cross-reference file of this drug')); });
  }
  function tDownloads(dd, sh, pane) {
    var ul = TM.h('ul', {class: 'files'});
    [['p', dd], ['xd', D().dd.drugRank[dd]]].forEach(function (k) {
      var rel = TM.load.path(k[0], k[1]), v = TM.load.volumeOf(rel, 'data');
      ul.appendChild(TM.h('li', null, TM.h('code', null, rel), ' (volume ' + v + '): ',
        TM.load.sources(v).map(function (s, j) { return [j ? ' | ' : '', TM.a(s.base + rel, s.label)]; })));
    });
    pane.appendChild(ul);
  }
  function page(ctx) {
    var main = ctx.main, seg = ctx.segs[1] || '', dd = TM.keyOf(seg, '');
    if (dd === null) dd = TM.keyOf(seg, 'dd');
    if (dd === null || dd < 0 || dd >= D().D) {
      main.appendChild(TM.h('h1', null, 'Drug-dose "' + seg + '"'));
      main.appendChild(TM.p('A drug-dose is named by its key dd (0 to ' + (D().D - 1) + '). ',
        TM.a(TM.href.search(seg), 'Search for "' + seg + '"'), '.'));
      TM.ready('dd:candidates');
      return null;
    }
    var tab = ctx.segs[2] || 'overview';
    if (!TABS.some(function (t) { return t[0] === tab; })) tab = 'overview';
    return TM.load.file('p', dd).then(function (sh) {
      if (!ctx.live()) return null;
      var r = D().dd.drugRank[dd];
      main.appendChild(TM.h('h1', null, TM.ddLabel(dd), TM.h('span', {class: 'sym-sub'}, ' dd ' + dd)));
      main.appendChild(TM.p('Drug ', TM.drugLink(r), ' (drug_rank ' + r + '); conc ' +
        TM.csv.num(D().dd.conc[dd], 'f64') + ' ' + D().dd.unit[dd] + (D().dd.vehicle[dd] ? '; a vehicle ' +
        'drug-dose' : '') + '; other doses: ', D().drug.dds[r].filter(function (x) { return x !== dd; })
        .map(function (x, j) { return [j ? ', ' : '', TM.ddLink(x)]; })));
      var vl = TM.vaultLink('dd', dd);
      if (vl) main.appendChild(TM.p({class: 'small'}, vl));
      main.appendChild(tabBar(dd, tab));
      var pane = TM.h('div', {class: 'tabpane', dataset: {tab: tab}});
      main.appendChild(pane);
      var fn = {overview: tOverview, genes: tGenes, lines: tLines, similar: tSimilar, pairs: tPairs, wells: tWells,
        comparisons: tComparisons, perline: tPerline, xref: tXref, downloads: tDownloads}[tab];
      return Promise.resolve(fn(dd, sh, pane)).then(function () { if (ctx.live()) TM.ready('dd/' + tab); });
    }, function (e) {
      main.appendChild(TM.dataError(e, 'The file of this drug-dose'));
      TM.ready('dd:error');
    });
  }
  return {page: page, TABS: TABS};
})();
TM.pages.dd = function (ctx) { return TM.dd.page(ctx); };
