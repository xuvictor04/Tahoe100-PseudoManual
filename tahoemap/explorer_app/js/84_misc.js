// Pages of the other entities (module, plate, line set, genotype unit, token pair), the complete browse tables, the
// file inventory (What is where), About (stages, parameters, row counts, flag registry entries, validation tables),
// the documents and the downloads. Shared loaders of the files several pages read whole (every plate, every set
// file, every unit file, d/files.js).
TM.plates = {
  _p: null,
  load: function () {
    if (TM.plates._p) return TM.plates._p;
    var ps = [];
    for (var p = 0; p < TM.data.P; p++) ps.push(TM.load.file('pl', p));
    TM.plates._p = Promise.all(ps);
    TM.plates._p.catch(function () { TM.plates._p = null; });
    return TM.plates._p;
  },
  // per well: true when tables/wells (pl part 'wells') records is_vehicle
  vehicleWells: function (pls) {
    var v = new Uint8Array(TM.data.N);
    pls.forEach(function (pl) {
      var t = pl.t.wells;
      if (!t || !t.c.is_vehicle) return;
      for (var i = 0; i < t.n; i++) if (t.c.is_vehicle.get(i)) v[t.c.w.get(i)] = 1;
    });
    return v;
  }
};
TM.heatColor = function (v, clip) {
  var lo = [28, 92, 171], mid = [232, 231, 227], hi = [179, 38, 30], t = Math.max(-1, Math.min(1, v / clip));
  var a = t < 0 ? lo : hi, f = Math.abs(t);
  return [0, 1, 2].map(function (j) { return Math.round(mid[j] + (a[j] - mid[j]) * f); });
};
TM.filesMeta = function () {
  if (!TM._files) TM._files = TM.load.meta('files');
  return TM._files;
};
// the row count of a source file from d/files.js (rows, or xref_rows for a cross-reference file); null when absent
TM.sourceRows = function (path) {
  return TM.filesMeta().then(function (f) {
    var t = f.t.files;
    for (var i = 0; i < t.n; i++) {
      if (t.c.path.get(i) === path) {
        var r = t.c.rows.get(i), x = t.c.xref_rows.get(i);
        return r >= 0 ? r : x >= 0 ? x : null;
      }
    }
    return null;
  });
};
TM.sets = {
  count: function () {
    var r = (TM.data.meta.rows || {})['comparisons/line_sets.parquet'];
    return r !== undefined ? Promise.resolve(r) : TM.sourceRows('comparisons/line_sets.parquet');
  }
};
TM.units = {
  count: function () { return TM.sourceRows('xref/genotype/units.parquet'); }
};
// The rows of one source table spread over the files of a block kind (cs: comparisons/line_sets, xu:
// xref/genotype/units), copied (TM.rowCopy) as each file is read, so the page keeps no decoded file (the page cache
// alone holds them; LOOKUPS-EXPLORER-133). When d/files.js routes the source to a whole file too (kind t or xv), that
// one file is read instead. Otherwise the files are read after the reader asks: the button prints their count and the
// bytes of the sources they hold first; TM.ready(o.ready + ':done') when drawn. o: {el, kind, part, src, count:
// Promise(n), pick(tab, i) -> tag or null, done(tab, tags, res), what, ready}.
TM.blockRows = function (o) {
  return TM.filesMeta().then(function (f) {
    var t = f.t.files, whole = null, srcBytes = 0, nSrc = 0;
    for (var i = 0; i < t.n; i++) {
      var k = t.c.kind.get(i);
      if (t.c.path.get(i) === o.src && (k === 't' || k === 'xv')) whole = [k, t.c.part.get(i)];
      if (k === o.kind) { srcBytes += Math.max(0, t.c.bytes.get(i)); nSrc++; }
    }
    var acc = TM.rowCopy(), tags = [];
    function take(tab) {
      if (!tab) return;
      var rows = [];
      for (var r = 0; r < tab.n; r++) {
        var tag = o.pick ? o.pick(tab, r) : true;
        if (tag !== null && tag !== undefined) { rows.push(r); tags.push(tag); }
      }
      acc.add(tab, rows);
    }
    function finish(res) {
      o.done(acc.table(o.part), tags, res);
      TM.ready(o.ready + ':done');
    }
    if (whole) {
      return TM.load.file(whole[0], whole[1]).then(function (sh) {
        take(sh.t[whole[1]] || sh.t[o.part]);
        o.el.appendChild(TM.p({class: 'small'}, 'Read from the whole file ' + TM.load.path(whole[0], whole[1]) + '.'));
        o.done(acc.table(o.part), tags, {n: 1, failed: []});
      });
    }
    return o.count.then(function (n) {
      var keys = TM.load.firstKeys(o.kind, n || 0), first = keys.length ? TM.load.path(o.kind, keys[0]) : '',
        last = keys.length ? TM.load.path(o.kind, keys[keys.length - 1]) : '';
      var prog = TM.p({class: 'small'}, '');
      var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'read-' + o.kind}, onclick: function () {
        btn.disabled = true;
        o.el.appendChild(prog);
        TM.load.batch(o.kind, keys, function (sh) { take(sh.t[o.part]); }, function (d, m, fl) {
          prog.textContent = d + ' of ' + m + ' files read (' + fl + ' failed)';
        }).then(function (res) {
          TM.append(o.el, TM.batchFailures(res, o.kind + ' files'));
          finish(res);
        });
      }}, 'read ' + o.what + ': ' + TM.fmt.int(keys.length) + ' files (' + first + (keys.length > 1 ? ' to ' +
        last : '') + '), which hold ' + nSrc + ' source parts of ', TM.h('span', {class: 'tm-runfact'},
        TM.fmt.bytes(srcBytes)), ' (d/files.js); the page keeps only the rows it shows');
      o.el.appendChild(btn);
    });
  });
};
// a table of copied rows (TM.blockRows) with its source's column definitions, and a first column of tags
TM.copiedTable = function (tab, tags, src, key, csv, tagCol) {
  var base = TM.parts.cols(tab, src, null);
  return TM.table({key: key, n: tab.n, csv: csv, cols: (tagCol ? [{key: 'tag', label: tagCol, type: 'str',
    get: function (i) { return tags[i]; }}] : []).concat(base)}).el;
};
function tabNav(items, cur, href) {
  return TM.h('nav', {class: 'tabs'}, items.map(function (t) {
    return TM.a(href(t[0]), t[1], {class: t[0] === cur ? 'on' : null, dataset: {tab: t[0]}});
  }));
}

// ----------------------------------------------------------------------------- module
TM.pages.module = function (ctx) {
  var main = ctx.main, seg = ctx.segs[1] || '', m = TM.keyOf(seg, 'module');
  if (m === null && /^M\d+$/i.test(seg)) m = +seg.slice(1);
  if (m === null) {
    main.appendChild(TM.p('A module is named M<id> or module:<id>. ', TM.a(TM.href.browse('modules'), 'Every module'),
      '.'));
    TM.ready('module:candidates');
    return null;
  }
  return TM.load.file('m', m).then(function (sh) {
    if (!ctx.live()) return null;
    var D = TM.data;
    main.appendChild(TM.h('h1', null, 'Module M' + m));
    if (sh.t.module && sh.t.module.n) main.appendChild(TM.parts.record(sh, 'module', 0));
    var z = sh.a['graph.module_pooled_z'], zu = sh.a['graph.module_pooled_z_unscaled'];
    if (z) {
      main.appendChild(TM.h('h2', null, 'Module pooled z over every drug-dose (' + TM.fmt.int(D.D) + '), by value ' +
        'descending, then dd'));
      main.appendChild(TM.table({key: 'mz', n: D.D, csv: 'M' + m + '_pooled_z', sort: [['z', 'desc']], cols: [
        {key: 'dd', label: 'dd', type: 'int', get: function (i) { return i; },
          show: function (i) { return TM.parts.link('dd', i); }},
        {key: 'z', label: 'module_pooled_z', type: 'f32', cls: 'num', get: function (i) { return z.v[i]; },
          doc: TM.colDoc(TM.parts.src(sh, 'graph.module_pooled_z'), 'value')},
        {key: 'zu', label: 'module_pooled_z_unscaled', type: 'f32', cls: 'num',
          get: function (i) { return zu ? zu.v[i] : null; },
          doc: TM.colDoc(TM.parts.src(sh, 'graph.module_pooled_z_unscaled'), 'value')}]}).el);
    }
    var lz = sh.a['graph.module_line_z'];
    if (lz) {
      main.appendChild(TM.h('h2', null, 'Module line z (' + TM.fmt.int(D.D) + ' drug-doses x ' + D.L + ' lines)'));
      main.appendChild(TM.heat({name: 'module_line_z', rows: D.L, cols: D.D, unit: 'z',
        value: function (r, c) { return lz.v[c * D.L + r]; }, text: function (r, c) {
          return TM.csv.f32(lz.v[c * D.L + r]); }, rowLabel: TM.lineLabel, colLabel: TM.ddLabel}).el);
    }
    // members: the m part of graph/nodes rows of the module (spec 6.3 'members') when the run's m files hold it;
    // else the graph/nodes rows of every gene bucket, read after the reader asks, the module's rows copied as each
    // bucket is read (TM.rowCopy: no bucket kept beyond the page cache)
    var mem = TM.h('div', {dataset: {members: 1}});
    main.appendChild(TM.h('h2', null, 'Members'));
    main.appendChild(mem);
    var own = Object.keys(sh.t).filter(function (p) { return TM.parts.src(sh, p) === 'graph/nodes.parquet'; });
    function membersTable(tab) {
      mem.appendChild(TM.p({class: 'small'}, TM.fmt.int(tab.n) + ' members (graph/nodes rows of the module), by ' +
        'member_order.'));
      mem.appendChild(TM.table({key: 'mm', n: tab.n, csv: 'M' + m + '_members', sort: [['member_order', 'asc']],
        cols: TM.parts.cols(tab, 'graph/nodes.parquet', null)}).el);
    }
    if (own.length) {
      mem.appendChild(TM.p({class: 'small'}, 'From the part ' + own[0] + ' of this module file.'));
      membersTable(sh.t[own[0]]);
    } else {
      var keys = TM.load.firstKeys('g', D.G);
      var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'members'}, onclick: function () {
        btn.disabled = true;
        var acc = TM.rowCopy(), prog = TM.p({class: 'small'}, '');
        mem.appendChild(prog);
        TM.load.batch('g', keys, function (g) {
          var t = g.t.node, rows = [];
          if (!t) return;
          for (var i = 0; i < t.n; i++) if (t.c.module.get(i) === m) rows.push(i);
          acc.add(t, rows);
        }, function (d, k, f) { prog.textContent = d + ' of ' + k + ' gene buckets read (' + f + ' failed)'; })
          .then(function (res) {
            TM.append(mem, TM.batchFailures(res, 'gene buckets'));
            var tab = acc.table('node');
            if (!tab.n) mem.appendChild(TM.p('0 members found in graph/nodes'));
            else membersTable(tab);
            TM.ready('module:members');
          });
      }}, 'list every member (graph/nodes rows of the module; this run\u2019s module files hold no members part, ' +
        'so it reads ' + TM.fmt.int(keys.length) + ' gene buckets and keeps the module\u2019s rows only)');
      mem.appendChild(btn);
    }
    main.appendChild(TM.h('h2', null, 'Every part of this module file'));
    main.appendChild(TM.parts.fileView(sh, {prefix: 'm_', keyText: 'M' + m, open: function () { return false; }}));
    main.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: rows of M' + m + ' in xr/m.js'));
    return TM.load.fileAt('data', TM.load.path('xm', 0)).then(function (x) {
      var pos = (x.meta.keys || []).indexOf(m);
      main.appendChild(TM.parts.fileView(x, {xref: true, key: m, keyCols: ['module'], pos: pos >= 0 ? pos : null,
        prefix: 'xm_', keyText: 'M' + m, open: function (p) { return p === 'validation.modules'; }}));
    }, function (e) { main.appendChild(TM.dataError(e, TM.load.path('xm', 0))); }).then(function () {
      TM.ready('module');
    });
  }, function (e) { main.appendChild(TM.dataError(e, 'The file of module M' + m)); TM.ready('module:error'); });
};

// ----------------------------------------------------------------------------- plate
TM.pages.plate = function (ctx) {
  var main = ctx.main, seg = ctx.segs[1] || '', p = TM.keyOf(seg, 'plate');
  if (p === null) {
    TM.data.plate.label.forEach(function (lab, k) { if (lab === seg) p = k; });
  }
  if (p === null || p < 0 || p >= TM.data.P) {
    main.appendChild(TM.p('No plate "' + seg + '". ', TM.a(TM.href.browse('plates'), 'Every plate'), '.'));
    TM.ready('plate:candidates');
    return null;
  }
  return TM.load.file('pl', p).then(function (sh) {
    if (!ctx.live()) return null;
    main.appendChild(TM.h('h1', null, 'Plate ' + TM.plateLabel(p), TM.h('span', {class: 'sym-sub'}, ' plate ' + p)));
    main.appendChild(TM.vehicleLine());
    if (sh.t.plate && sh.t.plate.n) main.appendChild(TM.parts.record(sh, 'plate', 0));
    var t = sh.t.wells;
    if (t) {
      var grid = TM.h('table', {class: 'grid96 big'}), cells = {}, noslot = [];
      for (var i = 0; i < t.n; i++) {
        var s = t.c.slot.get(i);
        if (s >= 0 && s < 96) cells[s] = i; else noslot.push(i);
      }
      for (var r = 0; r < 8; r++) {
        var tr = TM.h('tr');
        for (var c = 0; c < 12; c++) {
          var k = cells[r * 12 + c];
          if (k === undefined) { tr.appendChild(TM.h('td', {class: 'empty'})); continue; }
          var veh = t.c.is_vehicle && t.c.is_vehicle.get(k), dd = t.c.dd ? t.c.dd.get(k) : null;
          tr.appendChild(TM.h('td', {class: (veh ? 'tm-vehicle' : '') + (t.c.flag_ids &&
            TM.split(t.c.flag_ids.get(k)).length ? ' tm-flagged' : ''), dataset: {w: t.c.w.get(k)}},
          TM.h('div', {class: 'small'}, t.c.sample.get(k)), dd !== null && dd >= 0 ? TM.parts.link('dd', dd) : ''));
        }
        grid.appendChild(tr);
      }
      main.appendChild(TM.h('h2', null, 'Wells by slot (8 x 12); a vehicle well has the grey outline tm-vehicle'));
      main.appendChild(grid);
      if (noslot.length) main.appendChild(TM.p('Wells without a slot (' + noslot.length + ')'));
      main.appendChild(TM.parts.tableView(sh, 'wells', null, {key: 'plw', keyText: 'plate' + p}).el);
    }
    main.appendChild(TM.h('h2', null, 'Every part of this plate file'));
    main.appendChild(TM.parts.fileView(sh, {prefix: 'pl_', keyText: 'plate' + p, open: function () { return false; }}));
    TM.ready('plate');
  }, function (e) { main.appendChild(TM.dataError(e, 'The file of this plate')); TM.ready('plate:error'); });
};

// ----------------------------------------------------------------------------- line set (comparisons) and unit
function blockPage(ctx, kind, label, keyCol, ready, xref) {
  var main = ctx.main, k = TM.keyOf(ctx.segs[1], '');
  if (k === null) k = TM.keyOf(ctx.segs[1], kind === 'cs' ? 'set' : 'unit');
  if (k === null || k < 0) {
    main.appendChild(TM.p('No ' + label + ' "' + ctx.segs[1] + '".'));
    TM.ready(ready + ':candidates');
    return null;
  }
  return TM.load.file(kind, k).then(function (sh) {
    if (!ctx.live()) return null;
    var pos = (sh.meta.keys || []).indexOf(k);
    main.appendChild(TM.h('h1', {class: xref ? 'tm-xref' : null}, (xref ? 'Cross-reference: ' : '') + label + ' ' + k));
    if (pos < 0) {
      main.appendChild(TM.p('The file ' + TM.load.path(kind, k) + ' does not list ' + label + ' ' + k + '.'));
    }
    main.appendChild(TM.p({class: 'small'}, 'Its rows and slices in ' + TM.load.path(kind, k) + ' (' +
      (sh.meta.keys || []).length + ' ' + label + 's per file).'));
    main.appendChild(TM.parts.fileView(sh, {key: k, keyCols: [keyCol], pos: pos >= 0 ? pos : null, xref: xref,
      prefix: kind + '_', keyText: kind + k, open: function (p) {
        return /line_sets$|xref\.genotype\.units$/.test(p); }}));
    TM.ready(ready);
  }, function (e) { main.appendChild(TM.dataError(e, 'The file of ' + label + ' ' + k)); TM.ready(ready + ':error'); });
}
TM.pages.set = function (ctx) { return blockPage(ctx, 'cs', 'line set', 'cset', 'set', false); };
TM.pages.unit = function (ctx) { return blockPage(ctx, 'xu', 'genotype unit', 'geno_unit', 'unit', true); };

// ----------------------------------------------------------------------------- pair of tokens
TM.pages.pair = function (ctx) {
  var main = ctx.main, a = TM.keyOf(ctx.segs[1], 'col'), b = TM.keyOf(ctx.segs[2], 'col'), D = TM.data;
  if (a === null || b === null || a < 0 || b < 0 || a >= D.G || b >= D.G) {
    main.appendChild(TM.p('A pair is named #/pair/col:<a>/col:<b>.'));
    TM.ready('pair:candidates');
    return null;
  }
  main.appendChild(TM.h('h1', null, 'Tokens ', TM.geneLink(a), ' and ', TM.geneLink(b)));
  return Promise.all([TM.load.file('g', a), TM.load.file('g', b), TM.load.file('x', a), TM.load.file('x', b),
    TM.load.meta('embed')]).then(function (r) {
    if (!ctx.live()) return null;
    var ga = r[0], gb = r[1], xa = r[2], xb = r[3], em = r[4];
    var rel = ga.t.rel, rr = rel ? TM.parts.keyRows(rel, 'col_a', a).filter(function (i) {
      return rel.c.col_b.get(i) === b; }) : [];
    var relb = gb.t.rel, rb = relb ? TM.parts.keyRows(relb, 'col_a', b).filter(function (i) {
      return relb.c.col_b.get(i) === a; }) : [];
    main.appendChild(TM.h('h2', null, 'Stored relations rows (relations/gene_relations)'));
    main.appendChild(TM.p({class: 'small'}, 'col_a = ' + a + ', col_b = ' + b + ': ' + rr.length + ' row; col_a = ' +
      b + ', col_b = ' + a + ': ' + rb.length + ' row (a pair is stored when it is within the stored partners of ' +
      'col_a).'));
    if (rr.length) main.appendChild(TM.parts.tableView(ga, 'rel', rr, {key: 'pra'}).el);
    if (rb.length) main.appendChild(TM.parts.tableView(gb, 'rel', rb, {key: 'prb'}).el);
    // fit set of the vector space: embed/drugdoses in_fit (d/embed.js)
    var fit = new Uint8Array(D.D), et = em.t['embed.drugdoses'];
    if (et) for (var i = 0; i < et.n; i++) if (et.c.in_fit.get(i)) fit[et.c.dd.get(i)] = 1;
    var pearson = TM.pearson;
    // pooled lfc of each token over the drug-doses (tables/gene_dd rows)
    function pooled(g, c) {
      var out = new Float64Array(D.D).fill(NaN), t = g.t.gdd, rows = TM.parts.keyRows(t, 'col', c) || [];
      rows.forEach(function (j) { out[t.c.dd.get(j)] = t.c.lfc.get(j); });
      return out;
    }
    var pa = pooled(ga, a), pb = pooled(gb, b), all = pearson(pa, pb), inf = pearson(pa, pb, function (k) {
      return fit[k]; });
    main.appendChild(TM.h('h2', null, 'Pooled r (computed in this page)'));
    main.appendChild(TM.p('Pearson r of the pooled lfc of the two tokens (tables/gene_dd) over every drug-dose with ' +
      'both values: r = ' + TM.fmt.num(all[1], 'f64') + ' (n = ' + all[0] + '); over the drug-doses of the vector ' +
      'space\u2019s fit set (embed/drugdoses in_fit): r = ' + TM.fmt.num(inf[1], 'f64') + ' (n = ' + inf[0] + '). ' +
      'An r needs n >= ' + TM.R_MIN_N + '.'));
    var L = D.L, la = xa.a.lfc, lb = xb.a.lfc, leA = TM.parts.keyRows(ga.t.le, 'col', a) || [],
      leB = TM.parts.keyRows(gb.t.le, 'col', b) || [];
    var exA = {}, exB = {};
    leA.forEach(function (j) { exA[ga.t.le.c.line.get(j)] = ga.t.le.c.expressed ? ga.t.le.c.expressed.get(j) : null; });
    leB.forEach(function (j) { exB[gb.t.le.c.line.get(j)] = gb.t.le.c.expressed ? gb.t.le.c.expressed.get(j) : null; });
    var res = [];
    for (var l = 0; l < L; l++) {
      var xa2 = new Float64Array(D.D), xb2 = new Float64Array(D.D);
      for (var d = 0; d < D.D; d++) { xa2[d] = la.v[d * L + l]; xb2[d] = lb.v[d * L + l]; }
      res.push([pearson(xa2, xb2), pearson(xa2, xb2, function (k) { return fit[k]; })]);
    }
    main.appendChild(TM.h('h2', null, 'Per-line agreement (computed in this page)'));
    main.appendChild(TM.p('Per line: Pearson r of the per-line lfc of the two tokens (tensor DDL_lfc, float16) over ' +
      'every drug-dose with both values, and over the fit set, side by side; n >= ' + TM.R_MIN_N + '; the expressed ' +
      'value of each ' +
      'token in the line (tables/line_effects).'));
    main.appendChild(TM.table({key: 'pl', n: L, csv: 'pair_' + a + '_' + b, sort: [['r_all', 'desc']], cols: [
      {key: 'line', label: 'line', type: 'int', get: function (k) { return k; },
        show: function (k) { return TM.parts.link('line', k); }},
      {key: 'r_all', label: 'r (every drug-dose)', type: 'f64', cls: 'num', computed: true,
        get: function (k) { return res[k][0][1]; }},
      {key: 'n_all', label: 'n', type: 'int', cls: 'num', computed: true, get: function (k) { return res[k][0][0]; }},
      {key: 'r_fit', label: 'r (fit set)', type: 'f64', cls: 'num', computed: true,
        get: function (k) { return res[k][1][1]; }},
      {key: 'n_fit', label: 'n (fit set)', type: 'int', cls: 'num', computed: true,
        get: function (k) { return res[k][1][0]; }},
      {key: 'exp_a', label: 'expressed ' + TM.geneLabel(a), type: 'bool', cls: TM.roleCls(
        'tables/line_effects.parquet', 'expressed'), get: function (k) {
        return exA[k] === undefined ? null : exA[k]; }},
      {key: 'exp_b', label: 'expressed ' + TM.geneLabel(b), type: 'bool', cls: TM.roleCls(
        'tables/line_effects.parquet', 'expressed'), get: function (k) {
        return exB[k] === undefined ? null : exB[k]; }}]}).el);
    var lo = Math.min(a, b), hi = Math.max(a, b);
    main.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: the pair in xref/crossref/gene_pairs'));
    return TM.load.file('xg', lo).then(function (x) {
      var t = x.t['xref.crossref.gene_pairs'], rows = t ? (TM.parts.keyRows(t, 'col_lo', lo) || []).filter(
        function (j) { return t.c.col_hi.get(j) === hi; }) : [];
      main.appendChild(TM.h('div', {class: 'tm-xref'}, rows.length ? TM.parts.tableView(x, 'xref.crossref.gene_pairs',
        rows, {key: 'pgp'}).el : TM.p('no stored row for this pair (gene_pairs holds the pairs of its pair sources)')));
      TM.ready('pair');
    }, function (e) { main.appendChild(TM.dataError(e, 'The cross-reference bucket')); TM.ready('pair'); });
  }, function (e) { main.appendChild(TM.dataError(e, 'A file of the pair')); TM.ready('pair:error'); });
};

// ----------------------------------------------------------------------------- browse
TM.pages.browse = function (ctx) {
  var main = ctx.main, kind = ctx.segs[1] || 'genes', D = TM.data;
  var KINDS = [['genes', 'Gene tokens'], ['drugs', 'Drugs'], ['drugdoses', 'Drug-doses'], ['lines', 'Cell lines'],
    ['modules', 'Modules'], ['plates', 'Plates'], ['sets', 'Line sets']];
  main.appendChild(TM.h('h1', null, 'Browse'));
  main.appendChild(tabNav(KINDS, kind, TM.href.browse));
  function keysTable(name) {
    var t = D.keys[name], cs = TM.parts.cols(t, 'atlas/effects/keys/' + name + '.parquet', null);
    main.appendChild(TM.p('Every row of atlas/effects/keys/' + name + '.parquet (' + TM.fmt.int(t.n) + ' rows), ' +
      'in key order.'));
    main.appendChild(TM.table({key: 'b' + name, n: t.n, cols: cs, csv: 'browse_' + name}).el);
  }
  if (kind === 'genes') {
    var G = D.gene;
    main.appendChild(TM.p('Every gene token (' + TM.fmt.int(D.G) + '): key, labels and reads_total (d/keys.js); ' +
      'the numbers of each token are on its page.'));
    main.appendChild(TM.table({key: 'bg', n: D.G, csv: 'browse_genes', cols: [
      {key: 'col', label: 'col', type: 'int', get: function (i) { return i; },
        show: function (i) { return TM.parts.link('gene', i); }},
      {key: 'label', label: 'label', type: 'str', get: function (i) { return G.label[i]; }},
      {key: 'symbol', label: 'symbol', type: 'str', get: function (i) { return G.symbol[i]; }},
      {key: 'token_id', label: 'token_id', type: 'int', get: function (i) { return G.token[i]; },
        show: function (i) { return TM.h('span', {class: 'tm-token'}, String(G.token[i])); }},
      {key: 'ensembl_id', label: 'ensembl_id', type: 'str', get: function (i) { return G.ensembl[i]; }},
      {key: 'reads_total', label: 'reads_total', type: 'int', cls: 'num', get: function (i) { return G.reads[i]; },
        doc: TM.colDoc('atlas/effects/keys/genes.parquet', 'reads_total')},
      {key: 'gene_key_tie_group', label: 'gene_key_tie_group', type: 'int', get: function (i) {
        return G.tieGroup[i]; }, doc: TM.colDoc('atlas/effects/keys/genes.parquet', 'gene_key_tie_group')}]}).el);
  } else if (kind === 'drugs') {
    keysTable('drugs');
  } else if (kind === 'drugdoses') {
    keysTable('dds');
    return TM.load.meta('embed').then(function (em) {
      if (em.t['embed.drugdoses']) {
        main.appendChild(TM.h('h2', null, 'embed/drugdoses (every drug-dose, d/embed.js)'));
        main.appendChild(TM.parts.tableView(em, 'embed.drugdoses', null, {key: 'bedd'}).el);
      }
      main.appendChild(TM.h('h2', null, 'The other parts of d/embed.js (components, contexts)'));
      main.appendChild(TM.parts.fileView(em, {prefix: 'bem_', only: function (p) { return p !== 'embed.drugdoses'; },
        open: function () { return false; }}));
      TM.ready('browse/' + kind);
    });
  } else if (kind === 'lines') {
    return TM.loadLineNames().then(function (shs) {
      var rows = [];
      shs.forEach(function (sh) { if (sh.t.line && sh.t.line.n) rows.push(sh); });
      if (!rows.length) { keysTable('lines'); TM.ready('browse/lines'); return; }
      var base = TM.parts.cols(rows[0].t.line, 'tables/lines.parquet', null);
      main.appendChild(TM.p('Every line (' + rows.length + '): tables/lines rows of the line files, in key order.'));
      main.appendChild(TM.table({key: 'bl', n: rows.length, csv: 'browse_lines', cols: base.map(function (c) {
        return Object.assign({}, c, {get: function (i) { return rows[i].t.line.c[c.key].get(0); },
          show: c.show ? function (i) { return TM.parts.cols(rows[i].t.line, 'tables/lines.parquet', [0])
            .filter(function (z) { return z.key === c.key; })[0].show(0); } : undefined});
      })}).el);
      TM.ready('browse/lines');
    }, function (e) {
      keysTable('lines');
      main.appendChild(TM.dataError(e, 'A line file'));
      TM.ready('browse/lines');
    });
  } else if (kind === 'plates') {
    keysTable('plates');
  } else if (kind === 'modules') {
    main.appendChild(TM.p('Every module of the nodal map (' + D.modules.length + ', graph/info.json):'));
    main.appendChild(TM.h('ul', {class: 'browse'}, D.modules.map(function (m) {
      return TM.h('li', null, TM.moduleLink(m)); })));
  } else if (kind === 'sets') {
    var sbox = TM.h('div');
    main.appendChild(sbox);
    return TM.blockRows({el: sbox, kind: 'cs', part: 'comparisons.line_sets', src: 'comparisons/line_sets.parquet',
      count: TM.sets.count(), what: 'every line set', ready: 'browse/sets', done: function (tab, tags) {
        sbox.appendChild(TM.p('Every line set of the comparisons (comparisons/line_sets: ' + TM.fmt.int(tab.n) +
          ' rows), in key order.'));
        if (tab.n) sbox.appendChild(TM.copiedTable(tab, tags, 'comparisons/line_sets.parquet', 'bs', 'browse_sets'));
      }}).then(function () { TM.ready('browse/sets'); }, function (e) {
      main.appendChild(TM.dataError(e, 'A set file'));
      TM.ready('browse/sets');
    });
  } else {
    main.appendChild(TM.p('No browse table "' + kind + '".'));
  }
  TM.ready('browse/' + kind);
  return null;
};

// ----------------------------------------------------------------------------- one data file, every part
// #/file/<kind>/<key or name>[?part=<part>]: the file of a key of a kind of d/paths.js (kinds t, xv, xs and meta: a
// name), every part drawn (TM.parts.fileView) with the file's path, volume and source; a JSON source stored as the
// file's meta is printed as stored. The files page links every d/files.js row with a kind here (R19, brief 1).
TM.fileKey = function (kind) {               // the first key of a keyed kind (a module id starts at 1)
  if (kind === 'm') return TM.data.modules.length ? TM.data.modules[0] : 1;
  return 0;
};
TM.fileHref = function (kind, part) {
  var k = (TM.load.rec.paths || {kinds: {}}).kinds[kind];
  if (kind === 'web') return TM.href.doc(part);
  if (!k) return null;
  var named = /name/.test(String(k[1]));
  return '#/file/' + kind + '/' + (named ? TM.enc(part) : TM.fileKey(kind)) + '?part=' + TM.enc(part);
};
function namedFile(kind, name) {
  if (kind === 'meta') return TM.load.meta(name);
  return TM.load.file(kind, name).catch(function (e) {
    // the build's group arrays: t/<folder>/<file>.js (the last '.' of the name a folder; docs/explorer-data.md)
    var i = String(name).lastIndexOf('.');
    if (kind !== 't' || i < 0 || e.runMismatch) throw e;
    return TM.load.file(kind, name.slice(0, i) + '/' + name.slice(i + 1)).catch(function () { throw e; });
  });
}
TM.pages.file = function (ctx) {
  var main = ctx.main, kind = ctx.segs[1] || '', arg = ctx.segs.slice(2).join('/'), part = ctx.params.get('part');
  var kinds = (TM.load.rec.paths || {kinds: {}}).kinds, k = kinds[kind];
  main.appendChild(TM.h('h1', null, 'Data file'));
  if (!k) {
    main.appendChild(TM.p('A data file is #/file/<kind>/<key or name> with a kind of d/paths.js: ',
      Object.keys(kinds).sort().map(function (x, j) {
        return [j ? ', ' : '', TM.a('#/file/' + x + '/' + (/name/.test(String(kinds[x][1])) ? '' : TM.fileKey(x)),
          x)]; }), '. ', TM.a(TM.href.files(), 'What is where'), ' links every source file to its data file.'));
    TM.ready('file:candidates');
    return null;
  }
  var named = /name/.test(String(k[1])), key = named ? arg : TM.keyOf(arg, '');
  if (key === null || key === '' || (!named && (isNaN(key) || key < 0))) {
    main.appendChild(TM.p('No key "' + arg + '" of kind ' + kind + ' (' + k[0] + ', key ' + k[1] + ').'));
    TM.ready('file:candidates');
    return null;
  }
  var rel = TM.load.path(kind, key);
  main.appendChild(TM.p({class: 'small'}, 'Kind ' + kind + ' (', TM.h('code', null, k[0]), ', key ' + k[1] +
    ', volume family ' + k[2] + '); this file: ', TM.h('code', null, rel), named ? '' : [' (key ' + key + '); ',
    TM.a('#/file/' + kind + '/' + Math.max(0, key - TM.load.per(kind)), 'previous file'), ' | ',
    TM.a('#/file/' + kind + '/' + (key + TM.load.per(kind)), 'next file')]));
  function draw(sh) {
    if (!ctx.live()) return;
    var box = TM.h('div', {class: 'filepage', dataset: {path: sh.path || rel}});
    box.appendChild(TM.p({class: 'small'}, 'File ', TM.h('code', null, sh.path || rel), ' read from ' + sh.source +
      '; decoded ', TM.h('span',
      {class: 'tm-runfact'}, TM.fmt.bytes(sh.bytes)), (sh.meta.keys ? '; keys of this file: ' + sh.meta.keys.length +
      ' (' + sh.meta.keys[0] + ' to ' + sh.meta.keys[sh.meta.keys.length - 1] + ')' : '') + '.'));
    var extra = {};
    Object.keys(sh.meta || {}).forEach(function (m) { if (m !== 'parts' && m !== 'keys') extra[m] = sh.meta[m]; });
    var nParts = Object.keys(sh.t).length + Object.keys(sh.a).length;
    if (Object.keys(extra).length) {      // a JSON source stored whole as the file's meta (tsf_reader prints it)
      var pre = TM.h('pre', {class: 'doctext mono', dataset: {part: named && !nParts ? key : 'meta'}},
        JSON.stringify(extra, null, 1));
      box.appendChild(TM.h('h2', null, named && !nParts ? key + ' (the JSON source as stored)' : 'File meta'));
      box.appendChild(pre);
    }
    box.appendChild(TM.parts.fileView(sh, {prefix: 'f_', keyText: kind + '_' + key, open: function (p) {
      return !part || p === part; }}));
    main.appendChild(box);
    var target = part ? box.querySelector('[data-part="' + part.replace(/"/g, '') + '"]') : null;
    if (part && !target) {
      main.appendChild(TM.p({class: 'absent', dataset: {absent: part}}, '0 of 0 rows: part ' + part + ' is not in ' +
        rel + ' (its stage did not run, or the part is in another key\u2019s file of this kind)'));
    } else if (target && target.scrollIntoView) target.scrollIntoView();
    TM.ready('file');
  }
  function read() {
    return (named ? namedFile(kind, key) : TM.load.file(kind, key)).then(draw, function (e) {
      main.appendChild(TM.dataError(e, rel));
      TM.ready('file:error');
    });
  }
  // a file whose source is above the page cache is read on request (its size printed first)
  if (kind === 't' || kind === 'xv' || kind === 'xs') {
    return TM.filesMeta().then(function (f) {
      var t = f.t.files, src = null;
      for (var i = 0; i < t.n; i++) if (t.c.kind.get(i) === kind && t.c.part.get(i) === key) src = i;
      var b = src === null ? 0 : t.c.bytes.get(src);
      if (b > TM.load.CACHE_MB * 1048576) {
        var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'read-file'}, onclick: function () {
          btn.disabled = true; read(); }}, 'read this file (its source ' + t.c.path.get(src) + ' is ',
          TM.h('span', {class: 'tm-runfact'}, TM.fmt.bytes(b)), ', above the page cache of ' + TM.load.CACHE_MB +
          ' MiB)');
        main.appendChild(btn);
        TM.ready('file:ask');
        return null;
      }
      return read();
    }, read);
  }
  return read();
};

// ----------------------------------------------------------------------------- gene list (validation/sets)
// #/list/<vlist>: one gene list of validation/sets (published lists; with --with-suite-lists also the suite lists,
// headed suite_list:<source>, class tm-suite: R2, LOOKUPS-EXPLORER-210) with its members (xref/effects/list_members
// rows of its list_id) and the member cosines computed in this page; #/list/cols/<a-b,c,...> the same cosines of any
// set of tokens. Member cosines (LOOKUPS-EXPLORER-211): cos = dot(u_a, u_b) / (|u_a| |u_b|) of embed/gene_unit (the
// x file of each member), for every pair of members with a vector, by blocks of members; per member the mean and the
// max over the other members and their n; no n x n matrix is kept.
TM.memberCosines = function (cols, el, ready) {
  var n = cols.length, K = 0, U = null, ok = new Uint8Array(n), keyIx = {};
  cols.forEach(function (c, i) { keyIx[c] = i; });
  var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'member-cos'}, onclick: function () {
    btn.disabled = true;
    var prog = TM.p({class: 'small'}, '');
    el.appendChild(prog);
    TM.load.batch('x', cols, function (x, c) {
      var u = x.a['embed.gene_unit'];
      if (!u) return;
      if (!U) { K = u.v.length; U = new Float64Array(n * K); }
      var i = keyIx[c], bad = false;
      for (var k = 0; k < K; k++) { U[i * K + k] = u.v[k]; if (isNaN(u.v[k])) bad = true; }
      ok[i] = bad ? 0 : 1;
    }, function (d, m, fl) { prog.textContent = d + ' of ' + m + ' token files read (' + fl + ' failed)'; })
      .then(function (res) {
        TM.append(el, TM.batchFailures(res, 'token files'));
        var t0 = TM.now(), mean = new Float64Array(n).fill(NaN), max = new Float64Array(n).fill(NaN),
          cnt = new Int32Array(n), sum = new Float64Array(n), norm = new Float64Array(n), all = [0, 0], B = 64;
        for (var i = 0; i < n; i++) {
          var q = 0;
          for (var k = 0; k < K; k++) q += U[i * K + k] * U[i * K + k];
          norm[i] = Math.sqrt(q);
        }
        for (var a0 = 0; a0 < n; a0 += B) {           // blocks of B members against every later member
          for (var b0 = a0; b0 < n; b0 += B) {
            for (var a = a0; a < Math.min(n, a0 + B); a++) {
              if (!ok[a]) continue;
              for (var b = Math.max(b0, a + 1); b < Math.min(n, b0 + B); b++) {
                if (!ok[b]) continue;
                var dot = 0;
                for (var j = 0; j < K; j++) dot += U[a * K + j] * U[b * K + j];
                var cs = dot / (norm[a] * norm[b]);
                sum[a] += cs; sum[b] += cs; cnt[a]++; cnt[b]++;
                if (!(max[a] >= cs)) max[a] = cs;
                if (!(max[b] >= cs)) max[b] = cs;
                all[0] += cs; all[1]++;
              }
            }
          }
        }
        for (i = 0; i < n; i++) if (cnt[i]) mean[i] = sum[i] / cnt[i];
        TM.time('member_cosines', TM.now() - t0);
        el.appendChild(TM.p({class: 'small', dataset: {pairs: all[1], meanCos: all[1] ? all[0] / all[1] : ''}},
          'Mean cosine over the ' + TM.fmt.int(all[1]) + ' pairs of members with a vector (computed in this page): ' +
          (all[1] ? TM.fmt.num(all[0] / all[1], 'f64') : '(no pair)') + '; members with a vector: ' +
          TM.fmt.int(ok.reduce(function (x, y) { return x + y; }, 0)) + ' of ' + TM.fmt.int(n) + '.'));
        el.appendChild(TM.table({key: 'mcos', n: n, csv: 'member_cosines', sort: [['mean', 'desc']], cols: [
          {key: 'col', label: 'col', type: 'int', get: function (r) { return cols[r]; },
            show: function (r) { return TM.parts.link('gene', cols[r]); }},
          {key: 'mean', label: 'mean cos to the other members', type: 'f64', cls: 'num', computed: true,
            get: function (r) { return mean[r]; }, doc: 'mean of cos(u_member, u_other) over the other members with ' +
            'a vector (embed/gene_unit; computed in this page)'},
          {key: 'max', label: 'max cos to the other members', type: 'f64', cls: 'num', computed: true,
            get: function (r) { return max[r]; }},
          {key: 'n', label: 'n', type: 'int', cls: 'num', computed: true, get: function (r) { return cnt[r]; },
            doc: 'other members with a vector'}]}).el);
        U = null;
        TM.ready(ready + ':done');
      });
  }}, 'compute the member cosines: reads ' + TM.fmt.int(n) + ' token files (x/; embed/gene_unit), keeps ' + n +
    ' vectors and no n x n matrix');
  el.appendChild(btn);
};
function parseCols(spec) {
  var out = [], seen = {};
  String(spec || '').split(',').forEach(function (part) {
    var m = /^(\d+)-(\d+)$/.exec(part.trim()), lo, hi;
    if (m) { lo = +m[1]; hi = +m[2]; } else if (/^\d+$/.test(part.trim())) { lo = hi = +part.trim(); } else return;
    for (var c = lo; c <= hi && c < TM.data.G; c++) if (!seen[c]) { seen[c] = 1; out.push(c); }
  });
  return out;
}
TM.pages.list = function (ctx) {
  var main = ctx.main, seg = ctx.segs[1] || '';
  if (seg === 'cols') {
    var cs = parseCols(ctx.segs[2]);
    main.appendChild(TM.h('h1', null, 'Tokens ' + (ctx.segs[2] || '')));
    main.appendChild(TM.p(TM.fmt.int(cs.length) + ' tokens (keys given in the address: #/list/cols/<a-b,c,...>).'));
    if (cs.length) TM.memberCosines(cs, main, 'list');
    TM.ready('list');
    return null;
  }
  var v = TM.keyOf(seg, '');
  if (v === null) v = TM.keyOf(seg, 'vlist');
  return Promise.all([TM.load.file('xv', 'validation.sets'), TM.load.file('xv', 'xref.effects.list_members')])
    .then(function (r) {
      if (!ctx.live()) return;
      var st = r[0].t['validation.sets'], lm = r[1].t['xref.effects.list_members'], row = null;
      for (var i = 0; st && i < st.n; i++) if (st.c.vlist.get(i) === v) row = i;
      if (row === null) {
        main.appendChild(TM.h('h1', null, 'Gene lists'));
        main.appendChild(TM.p('No list ' + seg + ' in validation/sets. The lists of this run:'));
        main.appendChild(TM.h('ul', null, st ? Array.from({length: st.n}, function (x, j) {
          return TM.h('li', null, TM.a(TM.href.list(st.c.vlist.get(j)), st.c.list_name.get(j)), ' (' +
            st.c.source.get(j) + ')'); }) : []));
        TM.ready('list:candidates');
        return;
      }
      var src = st.c.source.get(row), suite = /^suite_list:/.test(src), id = +st.c.list_id.get(row);
      var box = TM.h('div', {class: 'tm-xref' + (suite ? ' tm-suite' : '')});
      box.appendChild(TM.h('h1', null, (suite ? src + ' ' : 'Cross-reference: ') + st.c.list_name.get(row) +
        ' (vlist ' + v + ')'));
      box.appendChild(TM.parts.record(r[0], 'validation.sets', row));
      var mrows = lm ? (TM.parts.keyRows(lm, 'list_id', id) || []) : [], cols = [], seen = {};
      mrows.forEach(function (j) {
        (lm.c.cols.get(j) || []).forEach(function (c) { if (!seen[c]) { seen[c] = 1; cols.push(c); } });
      });
      box.appendChild(TM.h('h2', null, 'Members (xref/effects/list_members rows of list_id ' + id + ': ' +
        TM.fmt.int(mrows.length) + ' listed symbols, ' + TM.fmt.int(cols.length) + ' tokens)'));
      if (lm) box.appendChild(TM.parts.tableView(r[1], 'xref.effects.list_members', mrows, {key: 'lmem'}).el);
      box.appendChild(TM.h('h2', null, 'Member cosines (computed in this page)'));
      main.appendChild(box);
      if (cols.length) TM.memberCosines(cols, box, 'list');
      TM.ready('list');
    }, function (e) { main.appendChild(TM.dataError(e, 'validation/sets or xref/effects/list_members')); TM.ready(
      'list:error'); });
};

// ----------------------------------------------------------------------------- What is where
TM.pages.files = function (ctx) {
  var main = ctx.main;
  main.appendChild(TM.h('h1', null, 'What is where'));
  main.appendChild(TM.p('Every file of the run\u2019s source stages (d/files.js): the explorer file kind and part ' +
    'that show it (column "data file": the file with every part), or why it is listed only (the one accepted ' +
    'reason: its size above data_volume_max_mb), with its bytes and row counts. The page files of d/: ',
    ['core', 'flags', 'keys', 'docs', 'embed', 'fdr', 'files'].map(function (n, j) {
      return [j ? ', ' : '', TM.a('#/file/meta/' + n, 'd/' + n + '.js')]; }), '.'));
  return TM.filesMeta().then(function (f) {
    var t = f.t.files, base = TM.parts.cols(t, TM.parts.src(f, 'files'), null, {runFact: ['bytes', 'real_bytes'],
      flagCols: ['flag_rows']});
    var open = {key: 'open', label: 'data file', type: 'str', computed: true, csv: false,
      doc: 'the data file of the explorer that holds the part (the first file of a keyed kind; #/file)',
      get: function (i) { return TM.fileHref(t.c.kind.get(i), t.c.part.get(i)) || ''; },
      show: function (i) {
        var h = TM.fileHref(t.c.kind.get(i), t.c.part.get(i));
        return h ? TM.a(h, 'open', {dataset: {open: t.c.part.get(i)}}) : '';
      }};
    main.appendChild(TM.table({key: 'files', n: t.n, cols: base.concat([open]), csv: 'files'}).el);
    main.appendChild(TM.h('h2', null, 'Volumes (d/volumes.js)'));
    var vols = TM.load.rec.volumes || [];
    main.appendChild(TM.h('ul', null, vols.map(function (v) {
      return TM.h('li', null, v.name + ': ' + TM.fmt.int(v.files) + ' files, ', TM.h('span', {class: 'tm-runfact'},
        TM.fmt.bytes(v.bytes)), ', paths ' + v.first + ' to ' + v.last + '; sources: ',
      TM.load.sources(v.name).map(function (s, j) {
        return [j ? ' | ' : '', TM.a(s.base + 'MANIFEST.tsv', s.label)]; }));
    })));
    TM.ready('files');
  }, function (e) { main.appendChild(TM.dataError(e, 'd/files.js')); TM.ready('files:error'); });
};

// ----------------------------------------------------------------------------- About
TM.pages.about = function (ctx) {
  var main = ctx.main, D = TM.data, m = D.meta, tab = ctx.segs[1] || 'run';
  var TABS = [['run', 'Run'], ['counts', 'Rows and caps'], ['flags', 'Flags'], ['validation', 'Validation']];
  main.appendChild(TM.h('h1', null, 'About this run'));
  main.appendChild(tabNav(TABS, tab, TM.href.about));
  if (tab === 'run') {
    main.appendChild(TM.vehicleLine());
    var st = m.stages || {}, names = Object.keys(st).sort();
    main.appendChild(TM.h('h2', null, 'Stages (' + names.length + ')'));
    main.appendChild(TM.table({key: 'st', n: names.length, rank: false, cols: [
      {key: 'stage', label: 'stage', type: 'str', get: function (i) { return names[i]; }},
      {key: 'version', label: 'version', type: 'int', get: function (i) { return st[names[i]].version; }},
      {key: 'contract', label: 'contract', type: 'str', get: function (i) { return st[names[i]].contract; }},
      {key: 'options', label: 'options in force', type: 'str', cls: 'tm-option', get: function (i) {
        return JSON.stringify(st[names[i]].options || {}); },
        doc: 'the options of the stage stamp (option records: they follow the options given by design)'}]}).el);
    var prs = [];
    Object.keys(m.parameters || {}).sort().forEach(function (s) {
      var p = m.parameters[s];
      Object.keys(p).sort().forEach(function (k) {
        if (p[k] && typeof p[k] === 'object' && !Array.isArray(p[k])) {
          Object.keys(p[k]).sort().forEach(function (k2) { prs.push([s + ' (' + k + ')', k2, p[k][k2]]); });
        } else prs.push([s, k, p[k]]);
      });
    });
    main.appendChild(TM.h('h2', null, 'Parameters of every stage (' + prs.length + ', info.json "parameters")'));
    main.appendChild(TM.table({key: 'pa', n: prs.length, csv: 'parameters', cols: [
      {key: 'stage', label: 'stage', type: 'str', get: function (i) { return prs[i][0]; }},
      {key: 'name', label: 'parameter', type: 'str', get: function (i) { return prs[i][1]; }},
      {key: 'value', label: 'value', type: 'str', get: function (i) { return JSON.stringify(prs[i][2]); }}]}).el);
    var lz = m.line_z_threshold;
    main.appendChild(TM.p('Per-line z cut of tables: ', lz && typeof lz === 'object' ?
      TM.csv.num(TM.num(lz.value), 'f64') +
      ' (' + lz.source + ')' : String(lz)));
    main.appendChild(TM.p('Inputs absent: ' + ((m.inputs_absent || []).length ? m.inputs_absent.join(', ') :
      'none')));
    TM.ready('about/run');
    return null;
  }
  if (tab === 'counts') {
    return TM.filesMeta().then(function (f) {
      var t = f.t.files, rows = [];
      for (var i = 0; i < t.n; i++) if (t.c.rows.get(i) >= 0 || t.c.xref_rows.get(i) >= 0) rows.push(i);
      main.appendChild(TM.p('Every source table with its rows (d/files.js) and the rows the explorer files hold of ' +
        'it: every stored row is in a part (rows shown of rows in source: all N), except the files listed by size. ' +
        'The caps the stages applied are below.'));
      main.appendChild(TM.table({key: 'rc', n: rows.length, csv: 'rows_by_source', cols: [
        {key: 'path', label: 'source', type: 'str', get: function (k) { return t.c.path.get(rows[k]); }},
        {key: 'form', label: 'form', type: 'str', get: function (k) { return t.c.form.get(rows[k]); }},
        {key: 'rows', label: 'rows in source', type: 'int', cls: 'num', get: function (k) {
          var r = t.c.rows.get(rows[k]); return r >= 0 ? r : t.c.xref_rows.get(rows[k]); }},
        {key: 'shown', label: 'rows shown', type: 'str', computed: true, get: function (k) {
          var r = t.c.rows.get(rows[k]), n = r >= 0 ? r : t.c.xref_rows.get(rows[k]);
          return t.c.form.get(rows[k]) === 'listed' ? '0 of ' + TM.fmt.int(n) + ' (listed: ' +
            t.c.reason.get(rows[k]) + ')' : TM.kofn(n, n); }}]}).el);
      main.appendChild(TM.h('h2', null, 'Caps applied by the stages (k of N)'));
      main.appendChild(TM.p({class: 'small'}, 'Every stored list a stage cuts at a parameter (TM.CAPS: the ' +
        'parameter, the rows stored of the rows possible and where all of them are); no stage declares its caps ' +
        'in its records yet (request explorer-app--6), so the list is the one of docs/explorer.md section 5.'));
      main.appendChild(capsTable(t, D, m));
      TM.ready('about/counts');
    }, function (e) { main.appendChild(TM.dataError(e, 'd/files.js')); TM.ready('about/counts'); });
  }
  if (tab === 'flags') {
    var ids = Object.keys(D.flags).sort();
    main.appendChild(TM.p('The flag registry entries of every id that occurs in this run (d/flags.js), with the ' +
      'thresholds in effect. A flag marks a value; it never removes, moves or selects a row.'));
    main.appendChild(TM.h('div', {class: 'tm-flag'}, TM.table({key: 'fl', n: ids.length, csv: 'flags', cols: [
      {key: 'id', label: 'id', type: 'str', get: function (i) { return ids[i]; }},
      {key: 'stage', label: 'stage', type: 'str', get: function (i) { return D.flags[ids[i]].stage; }},
      {key: 'level', label: 'level', type: 'str',
        get: function (i) { return (D.flags[ids[i]].level || []).join(' x '); }},
      {key: 'source', label: 'source', type: 'str', get: function (i) { return D.flags[ids[i]].source; }},
      {key: 'rule', label: 'rule', type: 'str', get: function (i) { return D.flags[ids[i]].rule; }},
      {key: 'thresholds', label: 'thresholds in effect', type: 'str', get: function (i) {
        return JSON.stringify(D.flags[ids[i]].thresholds || {}); }},
      {key: 'template', label: 'template', type: 'str', get: function (i) { return D.flags[ids[i]].template; }}]}).el));
    TM.ready('about/flags');
    return null;
  }
  // validation tables (xr/v): each with its FileSpec column docs, loaded when opened
  return TM.filesMeta().then(function (f) {
    var t = f.t.files, xv = [];
    for (var i = 0; i < t.n; i++) {
      var k = t.c.kind.get(i);
      if (k === 'xv' || k === 'xs') xv.push([t.c.path.get(i), t.c.part.get(i), k]);
    }
    main.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: validation and reference tables (' + xv.length +
      ' files, xr/v and, with --with-suite-lists, xr/suite)'));
    xv.forEach(function (x) {
      var body = TM.h('div');
      var d = TM.h('details', {class: 'partbox tm-xref' + (x[2] === 'xs' ? ' tm-suite' : ''), dataset: {src: x[0]}},
        TM.h('summary', null, (x[2] === 'xs' ? 'suite_list:' + x[1] + ' ' : '') + x[0]), body);
      d.addEventListener('toggle', function () {
        if (!d.open || body.dataset.loaded) return;
        body.dataset.loaded = 1;
        TM.load.file(x[2], x[1]).then(function (sh) {
          body.appendChild(TM.parts.fileView(sh, {xref: true, prefix: 'v_', open: function () { return true; }}));
        }, function (e) { body.appendChild(TM.dataError(e, x[0])); });
      });
      main.appendChild(d);
    });
    TM.ready('about/validation');
  }, function (e) { main.appendChild(TM.dataError(e, 'd/files.js')); TM.ready('about/validation'); });
};

// The capped lists of the stages: [stage, parameter, source, what is cut, N (from the dims), where all N are]. The
// stored rows k come from d/files.js; N is the number of rows or items possible.
TM.CAPS = [
  ['relations', 'TOP', 'relations/gene_relations.parquet', 'partners per token (col_a), by abs_cos',
    function (d) { return d.G * (d.G - 1); }, 'not stored (each token page lists its stored partners)'],
  ['relations', 'FDR_TOP', 'relations/fdr_curve.csv', 'partners per token in half A used by the FDR curve',
    null, 'not stored'],
  ['graph', 'K_EDGES', 'graph/edges.parquet', 'edges per node (ties at the cut kept; abs_cos >= MIN_EDGE)',
    function (d) { return d.G * (d.G - 1) / 2; }, 'not stored'],
  ['tables', 'TOP_CELLS', 'tables/drug_line_top.parquet', '(drug-dose, line) cells per token and direction',
    function (d) { return d.G * d.D * d.L; }, 'the token files x (gene tab Lines)'],
  ['tables', 'TOP_GENES', 'tables/drugdoses.parquet', 'top_up_cols / top_down_cols tokens per drug-dose (k of N ' +
    'with N = n_genes_up / n_genes_down of the row)', null, 'the drug-dose files p (drug-dose tab Tokens)'],
  ['graph', 'N_MOD_DRUGS', 'graph/modules.parquet', 'top_dd drug-doses per module', function (d) { return d.D; },
    'the module files m (module_pooled_z of every drug-dose)'],
  ['graph', 'N_SPREAD_DD', 'graph/modules.parquet', 'drug-doses by abs module_pooled_z entering module_line_spread',
    function (d) { return d.D; }, 'the module files m (module_line_z of every drug-dose)'],
  ['comparisons', 'REF_MAX', 'comparisons/drugdoses.parquet', 'reference members per drug-dose', null,
    'not stored'],
  ['embed', 'COMPONENT_TOP_GENES', 'embed/components.parquet', 'tokens in the legacy label lists per component',
    function (d) { return d.G; }, 'embed/gene_vectors in the token files x'],
  ['embed', 'COMPONENT_TOP_DD', 'embed/components.parquet', 'drug-doses in the legacy label lists per component',
    function (d) { return d.D; }, 'embed/dd_vectors in the drug-dose files p'],
  ['embed', 'COMPONENT_TOP_LINES', 'embed/components.parquet', 'lines in the legacy label list per component',
    function (d) { return d.L; }, 'embed/line_vectors in the line files l']];
function capsTable(t, D, m) {
  var stored = {};
  for (var j = 0; j < t.n; j++) stored[t.c.path.get(j)] = t.c.rows.get(j);
  var caps = TM.CAPS;
  return TM.table({key: 'caps', n: caps.length, csv: 'caps', rank: false, cols: [
    {key: 'stage', label: 'stage', type: 'str', get: function (i) { return caps[i][0]; }},
    {key: 'parameter', label: 'parameter', type: 'str', get: function (i) { return caps[i][1]; }},
    {key: 'value', label: 'value in this run', type: 'str', get: function (i) {
      var p = (m.parameters || {})[caps[i][0]] || {};
      return p[caps[i][1]] === undefined ? '(not in d/core.js)' : JSON.stringify(p[caps[i][1]]); }},
    {key: 'what', label: 'what it cuts', type: 'str', get: function (i) { return caps[i][3]; }},
    {key: 'source', label: 'source', type: 'str', get: function (i) { return caps[i][2]; }},
    {key: 'kofn', label: 'rows stored of rows possible', type: 'str', computed: true, get: function (i) {
      var k = stored[caps[i][2]], N = caps[i][4] ? caps[i][4](D) : null;
      if (k === undefined || k === null || k < 0) return '0 of 0 rows: not in this run';
      return N === null ? TM.fmt.int(k) + ' rows (k of N per row: see the source)' : TM.kofn(k, N); }},
    {key: 'all', label: 'where all N are', type: 'str', get: function (i) { return caps[i][5]; }}]}).el;
}

// ----------------------------------------------------------------------------- documents and downloads
TM.pages.doc = function (ctx) {
  var main = ctx.main, name = ctx.segs.slice(1).join('/'), texts = TM.data.texts;
  if (name === 'validation/report.md') {
    main.appendChild(TM.h('h1', null, name));
    main.appendChild(TM.p('The validate stage\u2019s report as written (a copy in the web volume): ',
      TM.a('validation/report.md', 'validation/report.md')));
    main.appendChild(TM.h('iframe', {class: 'doc', src: 'validation/report.md', title: name}));
    TM.ready('doc');
    return null;
  }
  if (!texts[name]) {
    main.appendChild(TM.h('h1', null, 'Documents'));
    main.appendChild(TM.h('ul', null, Object.keys(texts).sort().concat(['validation/report.md']).map(function (n) {
      return TM.h('li', null, TM.a(TM.href.doc(n), n)); })));
    TM.ready('doc:list');
    return null;
  }
  main.appendChild(TM.h('h1', null, 'docs/' + name));
  main.appendChild(TM.h('pre', {class: 'doctext'}, texts[name]));
  TM.ready('doc');
  return null;
};
TM.pages.downloads = function (ctx) {
  var main = ctx.main;
  main.appendChild(TM.h('h1', null, 'Downloads'));
  main.appendChild(TM.p('Every data file is one line TAHOE_SHARD("<id>","<base64 of zlib-compressed TSF1>"); the ' +
    'format is in docs/explorer-data.md. In Python: python tahoemap/tsf_reader.py --root OUT/explorer KIND KEY ' +
    '[PART] prints a file or one part; read_path / read_part return numpy arrays and columns with the stored ' +
    'bytes. Every table on these pages has CSV buttons with the exact stored values (float32 and float16 as the ' +
    'shortest text that reads back to the same bits).'));
  main.appendChild(TM.h('h2', null, 'Volumes'));
  main.appendChild(TM.h('ul', null, (TM.load.rec.volumes || []).map(function (v) {
    return TM.h('li', null, v.name + ' (' + TM.fmt.int(v.files) + ' files, ', TM.h('span', {class: 'tm-runfact'},
      TM.fmt.bytes(v.bytes)), '): ',
      TM.load.sources(v.name).map(function (s, j) { return [j ? ' | ' : '', TM.a(s.base + 'MANIFEST.tsv',
        'MANIFEST.tsv at ' + s.label)]; }));
  })));
  main.appendChild(TM.h('h2', null, 'The path scheme (d/paths.js)'));
  var P = TM.load.rec.paths || {kinds: {}};
  main.appendChild(TM.h('table', {class: 'grid small'}, TM.h('tr', null, ['kind', 'pattern', 'key', 'volume']
    .map(function (h) { return TM.h('th', null, h); })), Object.keys(P.kinds).sort().map(function (k) {
    return TM.h('tr', null, [k].concat(P.kinds[k]).map(function (x) { return TM.h('td', {class: 'mono'}, x); }));
  })));
  TM.ready('downloads');
  return null;
};
