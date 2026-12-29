// The gene token page: #/gene/<col:N | label>[/<tab>] and the sub-pages #/gene/<...>/line/<line:L>, /drug/<drug:R>,
// /dd/<dd>. Tabs: links.GENE_TABS (overview, drugs, lines, corr, partners, comparisons, baseline, xref, downloads)
// and wells (70-surfaces 6.4). Data: the gene bucket g (16 tokens: tables, relations, graph, comparisons rows), the
// token file x (per-line tensor slices, per-well arrays, plate and line arrays) and the cross-reference bucket xr/g.
// Every list is the token's stored rows in a stated order with "k of N"; nothing is recomputed from q, lfc or z.
TM.gene = (function () {
  var TABS = [['overview', 'Overview'], ['drugs', 'Drug-doses'], ['lines', 'Lines'], ['corr', 'Pooled r'],
    ['partners', 'Partners'], ['comparisons', 'Comparisons'], ['baseline', 'Baseline'], ['wells', 'Wells'],
    ['xref', 'Cross-reference'], ['downloads', 'Downloads']];
  var SHOWN = 10;
  function D() { return TM.data; }
  // a parameter of a stage as recorded in d/core.js ('K_EDGES = 15'); the name alone when the run has no record
  function capParam(stage, name) {
    var p = (D().meta.parameters || {})[stage] || {};
    return name + (p[name] !== undefined ? ' = ' + JSON.stringify(p[name]) : ' (not in d/core.js)');
  }
  function resolve(seg) {
    var k = TM.keyOf(seg, 'col');
    if (k !== null) return {cols: k >= 0 && k < D().G ? [k] : [], key: true};
    var ms = TM.search.find(seg).filter(function (m) { return m.kind === 'gene' && m.tier === 0; });
    return {cols: ms.map(function (m) { return m.key; }), key: false};
  }
  function candidates(main, seg, cols) {
    main.appendChild(TM.h('h1', null, 'Gene token "' + seg + '"'));
    if (!cols.length) {
      main.appendChild(TM.p('No token has this label, symbol, token id or Ensembl id. ',
        TM.a(TM.href.search(seg), 'Search for it'), '.'));
      return;
    }
    main.appendChild(TM.p(cols.length + ' tokens match; give the key (col:<col>): '));
    main.appendChild(TM.h('ul', {class: 'cands', dataset: {n: cols.length}}, cols.map(function (c) {
      return TM.h('li', null, TM.geneLink(c, TM.geneLabel(c) + ' (col:' + c + ')'), ' symbol ', TM.h('span',
        {class: 'tm-label'}, D().gene.symbol[c]), ', token_id ', TM.h('span', {class: 'tm-token'},
        String(D().gene.token[c])), ', reads_total ' + TM.fmt.int(D().gene.reads[c]));
    })));
  }
  function bucket(col) { return TM.load.file('g', col); }
  function xfile(col) { return TM.load.file('x', col); }
  function rowsOf(sh, part, col, keyCol) {
    var t = sh.t[part];
    return t ? TM.parts.keyRows(t, keyCol || 'col', col) || [] : [];
  }
  function header(col, g, x) {
    var G = D().gene, box = TM.h('div', {class: 'ghead', dataset: {col: col}});
    box.appendChild(TM.h('h1', null, TM.geneLabel(col), TM.h('span', {class: 'sym-sub'}, ' col:' + col)));
    box.appendChild(TM.p({class: 'small'}, 'symbol ', TM.h('span', {class: 'tm-label'}, G.symbol[col]), '; token_id ',
      TM.h('span', {class: 'tm-token'}, String(G.token[col])), '; ensembl_id ', TM.h('span', {class: 'tm-label'},
        G.ensembl[col]), '; reads_total ' + TM.fmt.int(G.reads[col]) + (G.tieSize[col] > 1 ? '; gene_key_tie_group ' +
      G.tieGroup[col] + ' (' + G.tieSize[col] + ' tokens with identical data)' : '')));
    if (x) box.appendChild(tokenFlags(col, g, x));
    var vl = TM.vaultLink('gene', col);
    box.appendChild(TM.p({class: 'small'}, TM.a('map/gene_map.html#col=' + col, 'on the map'), ' | ',
      TM.a(TM.href.search(G.symbol[col]), 'every token with this symbol'), vl ? [' | ', vl] : ''));
    return box;
  }
  // the flags set at the token's own level: the token-level masks of the x file and the flag_ids of the token rows
  function tokenFlags(col, g, x) {
    var ids = {};
    Object.keys(x.a).forEach(function (p) {
      var path = TM.parts.src(x, p), a = x.a[p];
      if (!TM.parts.isFlag(path) || a.v.length !== 1 || !a.v[0]) return;
      ids[p.replace(/^.*flags\./, '')] = 1;
    });
    ['gene', 'egene', 'node'].forEach(function (p) {
      var t = g && g.t[p], r = t ? rowsOf(g, p, col) : [];
      if (t && t.c.flag_ids && r.length) TM.split(t.c.flag_ids.get(r[0])).forEach(function (id) { ids[id] = 1; });
    });
    var list = Object.keys(ids).sort();
    return TM.h('div', {class: 'tm-flag small', dataset: {flags: list.join(';')}}, 'Flags: ',
      list.length ? TM.flagCell(list.join(';')) : 'none set at the token level', list.length ?
        TM.flagLegend(list) : null);
  }
  function tabBar(col, cur) {
    var nav = TM.h('nav', {class: 'tabs', 'aria-label': 'token tabs'});
    TABS.forEach(function (t) {
      nav.appendChild(TM.a(TM.href.gene(col, t[0]), t[1], {class: t[0] === cur ? 'on' : null,
        'aria-current': t[0] === cur ? 'page' : null, dataset: {tab: t[0]}}));
    });
    return nav;
  }
  function rec(sh, part, col, title) {
    var r = rowsOf(sh, part, col);
    var sec = TM.h('div', {class: 'card', dataset: {part: part}});
    sec.appendChild(TM.h('h3', null, title || part, ' ', TM.h('span', {class: 'muted small'},
      TM.parts.src(sh, part))));
    if (!sh.t[part]) sec.appendChild(TM.p('0 of 0 rows: ' + part + ' is not in the gene bucket of this run'));
    else if (!r.length) sec.appendChild(TM.p('0 rows of this token'));
    else sec.appendChild(TM.parts.record(sh, part, r[0]));
    return sec;
  }
  // a list of the token's gene_dd rows in a stated order: the first SHOWN rows with their competition rank, k of N
  // with the rows tied with row k (R4), a link to all of them; every corrected value beside its twin (R9)
  function gddList(sh, col, title, test, sortCol, desc) {
    var t = sh.t.gdd, rows = rowsOf(sh, 'gdd', col).filter(function (i) { return test(t.c, i); });
    rows.sort(function (a, b) {
      var va = t.c[sortCol].get(a), vb = t.c[sortCol].get(b);
      return (desc ? vb - va : va - vb) || (t.c.dd.get(a) - t.c.dd.get(b));
    });
    var top = TM.topK(rows, SHOWN, function (i) { return t.c[sortCol].get(i); });
    var box = TM.h('div', {class: 'card', dataset: {list: title}});
    box.appendChild(TM.h('h3', null, title));
    box.appendChild(TM.p({class: 'kofn', dataset: {tied: top.tied}}, TM.topKText(top, 'tab Drug-doses') + ' ',
      TM.a(TM.href.gene(col, 'drugs') + '?gdd.sort=' + sortCol + ':' + (desc ? 'desc' : 'asc'), 'all rows')));
    var side = desc ? 'up' : 'down', q = 'log10_q_' + side, qu = q + '_unscaled';
    var names = ['lfc', 'lfc_W0', 'z', 'z_unscaled', q, qu, 'call', 'call_unscaled', 'flag_ids'].filter(function (n) {
      return t.c[n]; });
    var tb = TM.markCols(TM.h('table', {class: 'grid small'}), ['dd'].concat(names), t.cols.map(function (c) {
      return c.name; }));
    tb.appendChild(TM.h('tr', null, ['rank (' + sortCol + ')', 'dd'].concat(names.map(function (n) {
      return n === q ? 'q ' + side + ' (from ' + q + ')' : n === qu ? 'q ' + side + ' unscaled (from ' + qu + ')' : n;
    })).map(function (h) { return TM.h('th', null, h); })));
    top.rows.forEach(function (i, r) {
      var c = t.c;
      tb.appendChild(TM.h('tr', {class: TM.split(c.flag_ids.get(i)).length ? 'tm-flagged' : null},
        TM.h('td', {class: 'num rankcol'}, top.rank[r]), TM.h('td', null, TM.parts.link('dd', c.dd.get(i))),
        names.map(function (n) {
          if (n === 'flag_ids') return TM.h('td', {class: 'tm-flag'}, TM.flagCell(c.flag_ids.get(i)));
          if (n === q || n === qu) return TM.h('td', {class: 'num'}, TM.fmt.qlog(c[n].get(i)));
          if (/^call/.test(n)) return TM.h('td', {class: 'num'}, String(c[n].get(i)));
          return TM.h('td', {class: 'num'}, TM.fmt.num(c[n].get(i), 'f32'));
        })));
    });
    box.appendChild(tb);
    return box;
  }
  function counts(sh, col) {
    var t = sh.t.gdd, r = rowsOf(sh, 'gdd', col), n = {up: 0, down: 0, zero: 0, upU: 0, downU: 0, zp: 0, zn: 0,
      z0: 0, znan: 0};
    r.forEach(function (i) {
      var c = t.c.call.get(i), cu = t.c.call_unscaled.get(i), z = t.c.z.get(i);
      if (c === 1) n.up++; else if (c === -1) n.down++; else n.zero++;
      if (cu === 1) n.upU++; else if (cu === -1) n.downU++;
      if (isNaN(z)) n.znan++; else if (z > 0) n.zp++; else if (z < 0) n.zn++; else n.z0++;
    });
    return TM.p({class: 'small', dataset: {counts: 1}}, 'Pooled response counts over the ' + TM.fmt.int(r.length) +
      ' drug-doses (tables/gene_dd): call = +1 at ' + n.up + ', call = -1 at ' + n.down + ', call = 0 at ' + n.zero +
      '; call_unscaled = +1 at ' + n.upU + ', -1 at ' + n.downU + '; z > 0 at ' + n.zp + ', z < 0 at ' + n.zn +
      ', z = 0 at ' + n.z0 + ', z without a value at ' + n.znan + '.');
  }
  function tOverview(col, g, x, pane) {
    var ab = TM.parts.absent(g, 'gdd', 'tables/gene_dd');
    if (ab) { pane.appendChild(ab); return; }
    pane.appendChild(counts(g, col));
    var t = g.t.gdd;
    var cards = TM.h('div', {class: 'cards'});
    cards.appendChild(gddList(g, col, 'Drug-doses with z > 0, by z descending, then dd', function (c, i) {
      return c.z.get(i) > 0; }, 'z', true));
    cards.appendChild(gddList(g, col, 'Drug-doses with z < 0, by z ascending, then dd', function (c, i) {
      return c.z.get(i) < 0; }, 'z', false));
    pane.appendChild(cards);
    var dl = rowsOf(g, 'dlt', col);
    if (g.t.dlt) {
      var sec = TM.section('Single (drug-dose, line) cells stored by tables (direction, then stored rank)');
      sec.appendChild(TM.p({class: 'small kofn', dataset: {cap: 'tables/drug_line_top'}}, TM.kofn(dl.length,
        D().D * D().L, 'tab Lines') + ' (drug-dose, line) cells of this token (D x L = ' + TM.fmt.int(D().D) + ' x ' +
        D().L + '): the rows tables/drug_line_top stores for it, at most ' + capParam('tables', 'TOP_CELLS') +
        ' per direction; every cell is in the tab Lines.'));
      sec.appendChild(TM.parts.tableView(g, 'dlt', dl, {key: 'dlt', sort: [['direction', 'asc'], ['rank', 'asc']],
        keyText: 'col' + col}).el);
      pane.appendChild(sec);
    }
    var recs = TM.h('div', {class: 'cards'});
    [['gene', 'Token (tables/genes)'], ['atlas.effects.genes', 'Token (atlas/effects/genes)'],
      ['egene', 'Vector space (embed/genes)'], ['node', 'Nodal map (graph/nodes)'],
      ['relations.genes', 'Partners summary (relations/genes)'], ['comparisons.genes', 'Comparisons summary']]
      .forEach(function (x2) { recs.appendChild(rec(g, x2[0], col, x2[1])); });
    pane.appendChild(recs);
    var nr = rowsOf(g, 'node', col);
    if (nr.length) {
      var m = g.t.node.c.module.get(nr[0]);
      if (m !== null && m >= 0) pane.appendChild(TM.p('Module: ', TM.moduleLink(m)));
    }
  }
  function tDrugs(col, g, x, pane) {
    var ab = TM.parts.absent(g, 'gdd', 'tables/gene_dd');
    if (ab) { pane.appendChild(ab); return; }
    var rows = rowsOf(g, 'gdd', col);
    pane.appendChild(TM.p('Every drug-dose of this token (tables/gene_dd: ' + TM.fmt.int(rows.length) + ' rows of ' +
      TM.fmt.int(D().D) + ' drug-doses). Default order: z descending, then dd. q is printed from the stored ' +
      'log10_q; fold changes are against the plate\u2019s drug-well median of the line, not the vehicle; lfc_vs_dmso ' +
      'is the stored column with its definition.'));
    pane.appendChild(TM.vehicleLine());
    pane.appendChild(TM.parts.tableView(g, 'gdd', rows, {key: 'gdd', sort: [['z', 'desc']], keyText: 'col' + col}).el);
  }
  function ddlCell(arr, dd, l) { return arr.v[dd * D().L + l]; }
  function tLines(col, g, x, pane) {
    var ab = TM.parts.absent(g, 'le', 'tables/line_effects');
    if (ab) { pane.appendChild(ab); return; }
    var rows = rowsOf(g, 'le', col);
    pane.appendChild(TM.p('Lines of this token (tables/line_effects: ' + TM.fmt.int(rows.length) + ' rows), by ' +
      'n_dd_up + n_dd_down descending, then line, and the per-line values of every (drug-dose, line) cell (tensor, ' +
      'float16).'));
    var le = g.t.le, sum = {key: 'n_dd_up_down', label: 'n_dd_up + n_dd_down', type: 'int', cls: 'num',
      computed: true, doc: 'n_dd_up + n_dd_down of the row (computed in this page; the default order)',
      get: function (i) { return le.c.n_dd_up.get(rows[i]) + le.c.n_dd_down.get(rows[i]); }};
    var t = TM.table({key: 'le', n: rows.length, cols: [sum].concat(TM.parts.cols(le, TM.parts.src(g, 'le'), rows)),
      sort: [['n_dd_up_down', 'desc']], csv: 'le_col' + col});
    pane.appendChild(t.el);
    ['z', 'lfc'].forEach(function (name) {
      var a = x.a[name];
      if (!a) { pane.appendChild(TM.p('0 of 0 values: part ' + name + ' is not in this token file')); return; }
      var sec = TM.section('Per-line ' + name + ' (tensor/DDL_' + name + ', float16): ' + TM.fmt.int(D().D) +
        ' drug-doses x ' + TM.fmt.int(D().L) + ' lines');
      sec.appendChild(TM.heat({name: 'ddl_' + name, rows: D().L, cols: D().D, unit: name,
        value: function (r, c) { return ddlCell(a, c, r); },
        text: function (r, c) { return TM.csv.f16(ddlCell(a, c, r), a.raw[c * D().L + r]); },
        rowLabel: function (r) { return TM.lineLabel(r); }, colLabel: function (c) { return TM.ddLabel(c); }}).el);
      pane.appendChild(sec);
    });
    pane.appendChild(longTable(col, x));
  }
  // the long table of the per-line cells (drug-dose x line), every cell, read per page of the table
  function longTable(col, x) {
    var L = D().L, n = D().D * L, names = ['lfc', 'lfc_W0', 'lfc_raw', 'z', 'z_unscaled'].filter(function (k) {
      return x.a[k]; });
    var cols = [{key: 'dd', label: 'dd', type: 'int', get: function (i) { return Math.floor(i / L); },
      show: function (i) { return TM.parts.link('dd', Math.floor(i / L)); }},
    {key: 'line', label: 'line', type: 'int', get: function (i) { return i % L; },
      show: function (i) { return TM.parts.link('line', i % L); }}];
    names.forEach(function (k) {
      var a = x.a[k];
      cols.push({key: k, label: k, type: 'f16', cls: 'num', doc: TM.colDoc(TM.parts.src(x, k), 'value'),
        get: function (i) { return a.v[i]; }, text: function (i) { return isNaN(a.v[i]) ? '' : TM.csv.f16(a.v[i],
          a.raw[i]); }});
    });
    var sec = TM.section('Every (drug-dose, line) cell of this token (' + TM.fmt.int(n) + ' rows)');
    sec.appendChild(TM.table({key: 'cells', n: n, cols: cols, csv: 'cells_col' + col}).el);
    return sec;
  }
  function tPartners(col, g, x, pane) {
    var ab = TM.parts.absent(g, 'rel', 'relations/gene_relations');
    if (ab) { pane.appendChild(ab); return; }
    var rs = rowsOf(g, 'relations.genes', col), ofn = rs.length ? g.t['relations.genes'].c.of_n.get(rs[0]) : null;
    var a = rowsOf(g, 'rel', col, 'col_a'), b = rowsOf(g, 'relb', col, 'col_b');
    pane.appendChild(TM.p({class: 'kofn'}, 'Stored partners (relations/gene_relations, col_a = this token): ' +
      (ofn !== null ? TM.kofn(a.length, ofn) + ' (of_n of relations/genes; the relations stage stores the first ' +
        'rows by abs_cos, its parameter relations_top)' : TM.fmt.int(a.length) + ' rows')));
    pane.appendChild(TM.parts.tableView(g, 'rel', a, {key: 'rel', sort: [['rank', 'asc']], keyText: 'col' + col}).el);
    pane.appendChild(TM.h('h3', null, 'Rows with this token as col_b (' + TM.fmt.int(b.length) + ')'));
    pane.appendChild(TM.parts.tableView(g, 'relb', b, {key: 'relb', sort: [['abs_cos', 'desc']],
      keyText: 'col' + col}).el);
    ['gedge', 'gedgeb'].forEach(function (p) {
      if (!g.t[p]) return;
      var r = rowsOf(g, p, col, p === 'gedge' ? 'col_a' : 'col_b');
      pane.appendChild(TM.h('h3', null, 'Graph edges with this token as ' + (p === 'gedge' ? 'col_a' : 'col_b') +
        ' (graph/edges)'));
      pane.appendChild(TM.p({class: 'small kofn', dataset: {cap: 'graph/edges'}}, TM.kofn(r.length, D().G - 1) +
        ' token pairs of this token (graph/edges keeps ' + capParam('graph', 'K_EDGES') + ' edges per node, ties ' +
        'at the cut included, each with abs_cos >= ' + capParam('graph', 'MIN_EDGE') + '; the cosines of the ' +
        'stored partners are in the relations rows above).'));
      pane.appendChild(TM.parts.tableView(g, p, r, {key: p, keyText: 'col' + col}).el);
    });
    pane.appendChild(TM.p({class: 'small'}, 'The false discovery rate curve of the relations stage (the ' +
      'partners of every token): ', TM.a('#/file/meta/fdr?part=relations.fdr_curve',
        'relations/fdr_curve (d/fdr.js)'), '.'));
    pane.appendChild(TM.p({class: 'small'}, 'Two tokens side by side: ', TM.a(TM.href.pair(col, a.length ?
      g.t.rel.c.col_b.get(a[0]) : col), 'pair page'), ' (per-line agreement over every drug-dose and over the fit ' +
      'set of the vector space).'));
  }
  function tComparisons(col, g, x, pane) {
    pane.appendChild(TM.p('The comparisons rows of this token as stored (numbers only): the summary row ' +
      '(comparisons/genes), the level pairs with this token as col_x, and the per-drug-dose, per-line and per-slot ' +
      'arrays of the token. The tests of line sets are on the set pages (cset links).'));
    pane.appendChild(rec(g, 'comparisons.genes', col, 'comparisons/genes'));
    var lp = rowsOf(g, 'comparisons.level_pairs', col, 'col_x');
    if (g.t['comparisons.level_pairs']) {
      pane.appendChild(TM.h('h3', null, 'Level pairs with col_x = this token (' + TM.fmt.int(lp.length) + ' rows; ' +
        'by log10_q ascending, then col_y)'));
      pane.appendChild(TM.parts.tableView(g, 'comparisons.level_pairs', lp, {key: 'cmp', sort: [['log10_q', 'asc']],
        keyText: 'col' + col}).el);
    }
    pane.appendChild(TM.parts.fileView(x, {only: function (p) { return /^comparisons\./.test(p); },
      open: function () { return false; }, prefix: 'xc_'}));
  }
  // the per-line baseline: tables/line_effects baseline_cpm and expressed beside the token's line arrays of x
  function tBaseline(col, g, x, pane) {
    var rows = rowsOf(g, 'le', col), le = g.t.le, L = D().L, byLine = {};
    rows.forEach(function (i) { byLine[le.c.line.get(i)] = i; });
    pane.appendChild(TM.p('Per line: baseline_cpm and expressed (tables/line_effects; expressed: ' +
      TM.colDoc('tables/line_effects.parquet', 'expressed') + '), the token\u2019s line arrays (atlas/effects ' +
      'line_cpm, tensor line_center, line_scale, line_scale_source; definitions in the column notes) and the ids of ' +
      'the line-level flags set at the line.'));
    var lineFlags = Object.keys(x.a).filter(function (p) {
      return TM.parts.isFlag(TM.parts.src(x, p)) && x.a[p].v.length === L && x.a[p].shape.length === 1;
    });
    var cols = [{key: 'line', label: 'line', type: 'int', get: function (l) { return l; },
      show: function (l) { return TM.parts.link('line', l); }}];
    ['baseline_cpm', 'expressed'].forEach(function (n) {
      if (!le || !le.c[n]) return;
      cols.push({key: n, label: n, type: n === 'expressed' ? 'bool' : 'f32',
        cls: TM.roleCls('tables/line_effects.parquet', n, 'num'),
        doc: TM.colDoc('tables/line_effects.parquet', n), get: function (l) {
          return byLine[l] === undefined ? null : le.c[n].get(byLine[l]); }});
    });
    ['atlas.effects.line_cpm', 'line_center', 'line_scale', 'line_scale_source'].forEach(function (n) {
      var a = x.a[n];
      if (!a) return;
      cols.push({key: n, label: n, type: a.t === 'f32' ? 'f32' : 'int', cls: 'num',
        doc: TM.colDoc(TM.parts.src(x, n), 'value'), get: function (l) { return a.v[l]; }});
    });
    cols.push({key: 'flag_ids', label: 'flag_ids', type: 'str', flag: true, cls: 'tm-flag', computed: true,
      doc: 'ids of the line-level flags of this token set at the line (from the flag masks of the token file)',
      get: function (l) {
        return lineFlags.filter(function (p) { return x.a[p].v[l]; }).map(function (p) {
          return p.replace(/^.*flags\./, ''); }).join(';');
      }, show: function (l) {
        return TM.flagCell(lineFlags.filter(function (p) { return x.a[p].v[l]; }).map(function (p) {
          return p.replace(/^.*flags\./, ''); }).join(';'));
      }});
    pane.appendChild(TM.table({key: 'base', n: L, cols: cols, sort: [['baseline_cpm', 'desc']],
      csv: 'baseline_col' + col}).el);
  }
  // pooled r of this token with every other token: Pearson r of the stored pooled lfc (tables/gene_dd) over the
  // drug-doses where both have a value, read from every gene bucket after the reader asks (its size is printed)
  function tCorr(col, g, x, pane) {
    var ab = TM.parts.absent(g, 'gdd', 'tables/gene_dd');
    if (ab) { pane.appendChild(ab); return; }
    var G = D().G, keys = TM.load.firstKeys('g', G), mine = rowsOf(g, 'gdd', col), t = g.t.gdd;
    var own = new Float64Array(D().D).fill(NaN);
    mine.forEach(function (i) { own[t.c.dd.get(i)] = t.c.lfc.get(i); });
    var est = (g.bytes || 0) * keys.length;
    pane.appendChild(TM.p('Pearson r of this token\u2019s pooled lfc (tables/gene_dd) with that of every other ' +
      'token, over the drug-doses where both have a value (n >= ' + TM.R_MIN_N + '; computed in this page). It ' +
      'reads every gene ' +
      'bucket: ' + TM.fmt.int(keys.length) + ' files, about ' + TM.fmt.bytes(est) + ' decoded (this bucket is ' +
      TM.fmt.bytes(g.bytes) + ').'));
    var out = TM.h('div', {class: 'corrout'});
    var btn = TM.h('button', {type: 'button', class: 'dl', dataset: {act: 'pooled-r'}, onclick: function () {
      btn.disabled = true;
      run();
    }}, 'compute pooled r with every token');
    pane.appendChild(btn);
    pane.appendChild(out);
    function run() {
      var r = new Float64Array(G).fill(NaN), n = new Int32Array(G), prog = TM.p({class: 'small'}, '');
      out.appendChild(prog);
      return TM.load.batch('g', keys, function (sh) {
        var tt = sh.t.gdd, sums = {};
        for (var i = 0; i < tt.n; i++) {
          var c = tt.c.col.get(i), dd = tt.c.dd.get(i), a = own[dd], v = tt.c.lfc.get(i);
          if (isNaN(a) || isNaN(v)) continue;
          TM.sumsAdd(sums[c] || (sums[c] = [0, 0, 0, 0, 0, 0]), a, v);
        }
        Object.keys(sums).forEach(function (c) {
          n[c] = sums[c][0];
          r[c] = TM.rFromSums(sums[c]);
        });
      }, function (d, k, f) { prog.textContent = d + ' of ' + k + ' gene buckets read (' + f + ' failed)'; })
        .then(function (res) {
          TM.append(out, TM.batchFailures(res, 'gene buckets'));
          out.appendChild(TM.table({key: 'pr', n: G, csv: 'pooled_r_col' + col, sort: [['r', 'desc']], cols: [
            {key: 'col', label: 'col', type: 'int', get: function (i) { return i; },
              show: function (i) { return TM.parts.link('gene', i); }},
            {key: 'r', label: 'r', type: 'f64', cls: 'num', computed: true, get: function (i) { return r[i]; },
              doc: 'Pearson r of the pooled lfc of the two tokens over the drug-doses where both have a value ' +
                '(n >= ' + TM.R_MIN_N + '; computed in this page)'},
            {key: 'n', label: 'n', type: 'int', cls: 'num', computed: true, get: function (i) { return n[i]; },
              doc: 'drug-doses with a value for both tokens'}]}).el);
          TM.ready('gene/corr:done');
        });
    }
  }
  // the per-well arrays of the token by plate grid (8 x 12 slots), every well; vehicle wells marked
  function tWells(col, g, x, pane) {
    var N = D().N, P = D().P, names = ['w1', 'w1_raw', 'w2', 'position_effect', 'z_well', 'z_well_unscaled',
      'position_n_donors_used', 'counts', 'atlas.effects.W1_n_lines'].filter(function (k) { return x.a[k]; });
    pane.appendChild(TM.p('Every one of the ' + TM.fmt.int(N) + ' wells with the token\u2019s per-well arrays ' +
      '(' + names.join(', ') + '), by plate and slot (8 rows x 12 columns). A vehicle well carries the marker ' +
      'tm-vehicle (a grey outline).'));
    pane.appendChild(TM.vehicleLine());
    var sel = TM.h('select', {'aria-label': 'array shown in the grid', dataset: {act: 'well-array'}},
      names.map(function (k) { return TM.h('option', {value: k}, k); }));
    pane.appendChild(TM.h('label', {class: 'ctl'}, 'Array in the grid: ', sel));
    var grids = TM.h('div', {class: 'plates'});
    pane.appendChild(grids);
    var wellFlags = Object.keys(x.a).filter(function (p) {
      return TM.parts.isFlag(TM.parts.src(x, p)) && x.a[p].v.length === N && x.a[p].shape.length === 1;
    });
    return TM.plates.load().then(function (pls) {
      var veh = TM.plates.vehicleWells(pls);
      function draw() {
        TM.clear(grids);
        var a = x.a[sel.value], ex = TM.extent(a.v), clip = Math.max(Math.abs(ex[0]), Math.abs(ex[1])) || 1;
        for (var p = 0; p < P; p++) {
          var box = TM.h('div', {class: 'plategrid', dataset: {plate: p}});
          box.appendChild(TM.h('h4', null, TM.plateLink(p)));
          var tb = TM.h('table', {class: 'grid96'}), cells = {}, noslot = [];
          for (var w = 0; w < N; w++) {
            if (D().well.plate[w] !== p) continue;
            var s = D().well.slot[w];
            if (s >= 0 && s < 96) cells[s] = w; else noslot.push(w);
          }
          for (var r = 0; r < 8; r++) {
            var tr = TM.h('tr');
            for (var c = 0; c < 12; c++) {
              var ww = cells[r * 12 + c];
              if (ww === undefined) { tr.appendChild(TM.h('td', {class: 'empty'})); continue; }
              var v = a.v[ww], col2 = isNaN(v) ? null : TM.heatColor(v, clip);
              tr.appendChild(TM.h('td', {class: (veh[ww] ? 'tm-vehicle' : '') + (wellFlagged(ww) ? ' tm-flagged' :
                ''), title: (D().well.sample[ww] || '') + ' w:' + ww + ' ' + sel.value + ' = ' +
                TM.csv.num(v, a.t === 'f32' ? 'f32' : 'int'), dataset: {w: ww}, style: col2 ? {background:
                  'rgb(' + col2.join(',') + ')'} : null}, TM.fmt.short(v)));
            }
            tb.appendChild(tr);
          }
          box.appendChild(tb);
          if (noslot.length) box.appendChild(TM.p({class: 'small'}, 'Wells without a slot (' + noslot.length + '): ',
            noslot.map(function (w2, j) { return [j ? ', ' : '', TM.parts.link('well', w2)]; })));
          var pb = x.a.plate_base, po = x.a.plate_offset;
          if (po) box.appendChild(TM.p({class: 'small'}, 'plate_offset ' + TM.fmt.num(po.v[p], 'f32')));
          if (pb) {
            var L = D().L, vals = [];
            for (var l = 0; l < L; l++) vals.push(TM.fmt.short(pb.v[p * L + l]));
            box.appendChild(TM.details('plate_base of the ' + L + ' lines', TM.p({class: 'small mono'},
              vals.join(' '))));
          }
          grids.appendChild(box);
        }
      }
      function wellFlagged(w) { return wellFlags.some(function (f) { return x.a[f].v[w]; }); }
      sel.addEventListener('change', draw);
      draw();
      var cols = [{key: 'w', label: 'w', type: 'int', get: function (w) { return w; },
        show: function (w) { return TM.parts.link('well', w); }},
      {key: 'plate', label: 'plate', type: 'int', get: function (w) { return D().well.plate[w]; },
        show: function (w) { return TM.parts.link('plate', D().well.plate[w]); }},
      {key: 'slot', label: 'slot', type: 'int', get: function (w) { return D().well.slot[w]; }},
      {key: 'vehicle', label: 'vehicle well', type: 'bool', get: function (w) { return !!veh[w]; },
        doc: 'the well holds the vehicle (tables/wells is_vehicle)'}];
      names.forEach(function (k) {
        var a = x.a[k];
        cols.push({key: k, label: k, type: a.t === 'f32' ? 'f32' : 'int', cls: 'num',
          doc: TM.colDoc(TM.parts.src(x, k), 'value'), get: function (w) { return a.v[w]; }});
      });
      cols.push({key: 'flag_ids', label: 'flag_ids', type: 'str', flag: true, cls: 'tm-flag', computed: true,
        doc: 'ids of the (well, token) flags set at the well (flag masks of the token file)',
        get: function (w) { return wellFlags.filter(function (f) { return x.a[f].v[w]; }).map(function (f) {
          return f.replace(/^.*flags\./, ''); }).join(';'); },
        show: function (w) { return TM.flagCell(wellFlags.filter(function (f) { return x.a[f].v[w]; }).map(
          function (f) { return f.replace(/^.*flags\./, ''); }).join(';')); }});
      pane.appendChild(TM.h('h3', null, 'Every well (' + TM.fmt.int(N) + ' rows)'));
      pane.appendChild(TM.table({key: 'wells', n: N, cols: cols, csv: 'wells_col' + col}).el);
    });
  }
  function tXref(col, g, x, pane) {
    pane.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: xr/g (reference, xref and validation rows ' +
      'of this token)'));
    return TM.load.file('xg', col).then(function (xg) {
      var pos = (xg.meta.keys || []).indexOf(col);
      pane.appendChild(TM.parts.fileView(xg, {key: col, pos: pos, xref: true, prefix: 'xg_',
        keyCols: ['col', 'col_lo', 'col_hi', 'col_a', 'col_b'], keyText: 'col' + col,
        open: function (p) { return p === 'reference.genes' || p === 'xref.effects.genes'; }}));
      return records(col, pane).then(function () { return units(col, xg, pos, pane); });
    }, function (e) { pane.appendChild(TM.dataError(e, 'The cross-reference bucket of this token')); });
  }
  // the genotype records that reach this token (xref/genotype/records rows whose cols hold it), as recorded; a token
  // without one says "no record" (LOOKUPS-EXPLORER-129)
  function records(col, pane) {
    var sec = TM.section('Cross-reference: genotype records of this token', 'records', 'tm-xref');
    pane.appendChild(sec);
    return TM.load.fileAt('data', TM.load.path('xl', 0)).then(function (xl) {
      var t = xl.t['xref.genotype.records'];
      if (!t) { sec.appendChild(TM.p('0 of 0 rows: xref/genotype/records is not in this run')); return; }
      var rows = [];
      for (var i = 0; i < t.n; i++) {
        var cs = t.c.cols ? t.c.cols.get(i) : null;
        if (Array.isArray(cs) && cs.indexOf(col) >= 0) rows.push(i);
      }
      sec.appendChild(TM.p({class: 'small', dataset: {records: rows.length}}, rows.length ? TM.fmt.int(rows.length) +
        ' of ' + TM.fmt.int(t.n) + ' genotype records reach this token (their cols), as recorded:' : 'no record'));
      if (rows.length) {
        sec.appendChild(TM.parts.tableView(xl, 'xref.genotype.records', rows, {key: 'grec', keyText: 'col' + col}).el);
      }
    }, function (e) { sec.appendChild(TM.dataError(e, TM.load.path('xl', 0))); });
  }
  // Genotype units of the token: the response rows of every unit at this token (xr/g xref.genotype.response.*),
  // with the units' definitions (xr/u), by log10_q ascending, then geno_unit; numbers as stored (COMPLETENESS-3)
  function units(col, xg, pos, pane) {
    var sec = TM.section('Cross-reference: genotype units of this token', 'units', 'tm-xref');
    sec.dataset.units = 1;
    pane.appendChild(sec);
    var pre = 'xref.genotype.response.', names = ['D', 'D_uncorrected', 'T', 'T_unscaled', 'log10_p', 'log10_q'];
    if (!xg.a[pre + 'T']) {
      sec.appendChild(TM.p('0 of 0 rows: xref/genotype/response is not in this run'));
      return null;
    }
    var nU = xg.a[pre + 'T'].shape[0], sl = {};
    names.concat(['n_alt_used', 'n_cmp_used']).forEach(function (n) {
      if (xg.a[pre + n]) sl[n] = TM.parts.keySlice(xg.a[pre + n], xg, pos).v;
    });
    var cols = [{key: 'geno_unit', label: 'geno_unit', type: 'int', get: function (u) { return u; },
      show: function (u) { return TM.parts.link('unit', u); }}];
    Object.keys(sl).forEach(function (n) {
      cols.push({key: n, label: n, type: /^n_/.test(n) ? 'int' : 'f32', cls: 'num',
        doc: TM.colDoc('xref/genotype/response/' + n + '.npy', 'value') || ('xref/genotype/response ' + n),
        get: function (u) { return sl[n][u]; }});
    });
    sec.appendChild(TM.p({class: 'small'}, 'Every unit (' + TM.fmt.int(nU) + ') at this token, from ' +
      'xref/genotype/response (the page computes no group mean). Order: log10_q ascending, then geno_unit.'));
    sec.appendChild(TM.table({key: 'units', n: nU, cols: cols, sort: [['log10_q', 'asc']], csv: 'units_col' + col}).el);
    sec.appendChild(TM.p({class: 'small'}, 'Unit definitions: ', TM.a(TM.href.unit(0), 'unit pages'),
      '; docs/validation.md describes the tests.'));
    return null;
  }
  function tDownloads(col, g, x, pane) {
    pane.appendChild(TM.p('The files of this token (TSF1, read by tahoemap/tsf_reader.py; each table above also ' +
      'has CSV buttons with the exact stored values):'));
    var ul = TM.h('ul', {class: 'files'});
    [['g', 'gene bucket (' + TM.load.per('g') + ' tokens)'], ['x', 'token file'], ['xg', 'cross-reference bucket']]
      .forEach(function (k) {
      var rel = TM.load.path(k[0], col), v = TM.load.volumeOf(rel, 'data');
      ul.appendChild(TM.h('li', null, TM.h('code', null, rel), ' (' + k[1] + '; volume ' + v + '): ',
        TM.load.sources(v).map(function (s, j) { return [j ? ' | ' : '', TM.a(s.base + rel, s.label)]; }), ' | ',
        TM.a('#/file/' + k[0] + '/' + col, 'every part of the file')));
    });
    pane.appendChild(ul);
    // every part of the token's files, closed (one click away): the token file x whole, the token's rows of every
    // table of the gene bucket g (key columns col, col_a, col_b, col_x, col_y) and its slice of every array
    pane.appendChild(TM.h('h2', null, 'Every part of this token\u2019s files'));
    pane.appendChild(TM.h('h3', null, 'Token file ' + TM.load.path('x', col)));
    pane.appendChild(TM.parts.fileView(x, {prefix: 'xa_', keyText: 'col' + col, open: function () { return false; }}));
    var pos = (g.meta.keys || []).indexOf(col);
    pane.appendChild(TM.h('h3', null, 'Gene bucket ' + TM.load.path('g', col) + ': the rows of this token'));
    pane.appendChild(TM.parts.fileView(g, {key: col, keyCols: ['col', 'col_a', 'col_b', 'col_x', 'col_y'],
      pos: pos >= 0 ? pos : null, prefix: 'ga_', keyText: 'col' + col, open: function () { return false; }}));
  }
  // sub-pages: the token at one line, one drug-dose or one drug
  function subPage(col, kind, arg, g, x, main) {
    var L = D().L;
    if (kind === 'line') {
      var l = TM.keyOf(arg, 'line');
      if (l === null || l < 0 || l >= L) { main.appendChild(TM.p('No line ' + arg)); return; }
      main.appendChild(TM.h('h2', null, 'In line ', TM.lineLink(l)));
      var names = ['lfc', 'lfc_W0', 'lfc_raw', 'z', 'z_unscaled'].filter(function (k) { return x.a[k]; });
      var cols = [{key: 'dd', label: 'dd', type: 'int', get: function (d) { return d; },
        show: function (d) { return TM.parts.link('dd', d); }}];
      names.forEach(function (k) {
        var a = x.a[k];
        cols.push({key: k, label: k, type: 'f16', cls: 'num', doc: TM.colDoc(TM.parts.src(x, k), 'value'),
          get: function (d) { return a.v[d * L + l]; }, text: function (d) {
            return isNaN(a.v[d * L + l]) ? '' : TM.csv.f16(a.v[d * L + l], a.raw[d * L + l]); }});
      });
      main.appendChild(TM.table({key: 'sub', n: D().D, cols: cols, sort: [['z', 'desc']],
        csv: 'col' + col + '_line' + l}).el);
      return;
    }
    var dds = [];
    if (kind === 'dd') {
      var d0 = TM.keyOf(arg, '') !== null ? TM.keyOf(arg, '') : TM.keyOf(arg, 'dd');
      if (d0 !== null && d0 >= 0 && d0 < D().D) dds = [d0];
    } else if (kind === 'drug') {
      var r = TM.keyOf(arg, 'drug');
      if (r !== null && D().drug.dds[r]) dds = D().drug.dds[r];
    }
    if (!dds.length) { main.appendChild(TM.p('No ' + kind + ' ' + arg)); return; }
    main.appendChild(TM.h('h2', null, kind === 'drug' ? ['Drug ', TM.drugLink(D().dd.drugRank[dds[0]])] :
      ['Drug-dose ', TM.ddLink(dds[0])]));
    var rows = rowsOf(g, 'gdd', col).filter(function (i) { return dds.indexOf(g.t.gdd.c.dd.get(i)) >= 0; });
    main.appendChild(TM.parts.tableView(g, 'gdd', rows, {key: 'subgdd', keyText: 'col' + col}).el);
    var lcols = [{key: 'dd', label: 'dd', type: 'int', get: function (i) { return dds[Math.floor(i / L)]; },
      show: function (i) { return TM.parts.link('dd', dds[Math.floor(i / L)]); }},
    {key: 'line', label: 'line', type: 'int', get: function (i) { return i % L; },
      show: function (i) { return TM.parts.link('line', i % L); }}];
    ['lfc', 'lfc_W0', 'lfc_raw', 'z', 'z_unscaled'].forEach(function (k) {
      var a = x.a[k];
      if (!a) return;
      lcols.push({key: k, label: k, type: 'f16', cls: 'num', get: function (i) {
        return a.v[dds[Math.floor(i / L)] * L + i % L]; }});
    });
    main.appendChild(TM.h('h3', null, 'Per-line values (' + TM.fmt.int(dds.length * L) + ' cells)'));
    main.appendChild(TM.table({key: 'subl', n: dds.length * L, cols: lcols, csv: 'col' + col + '_' + kind}).el);
  }
  function page(ctx) {
    var main = ctx.main, seg = ctx.segs[1] || '', res = resolve(seg);
    if (res.cols.length !== 1) { candidates(main, seg, res.cols); TM.ready('gene:candidates'); return null; }
    var col = res.cols[0], tab = ctx.segs[2] || 'overview';
    var isSub = ['line', 'drug', 'dd'].indexOf(tab) >= 0;
    if (!isSub && !TABS.some(function (t) { return t[0] === tab; })) {
      main.appendChild(TM.errorBox({title: 'No tab called "' + tab + '"', message: 'The tabs are ' +
        TABS.map(function (t) { return t[0]; }).join(', ') + '. Showing the overview.'}));
      tab = 'overview';
    }
    return Promise.all([bucket(col), xfile(col)]).then(function (r) {
      if (!ctx.live()) return null;
      var g = r[0], x = r[1];
      main.appendChild(header(col, g, x));
      main.appendChild(tabBar(col, isSub ? '' : tab));
      var pane = TM.h('div', {class: 'tabpane', dataset: {tab: isSub ? tab : tab}});
      main.appendChild(pane);
      if (isSub) {
        subPage(col, tab, ctx.segs[3], g, x, pane);
        TM.ready('gene/' + tab);
        return null;
      }
      var fn = {overview: tOverview, drugs: tDrugs, lines: tLines, corr: tCorr, partners: tPartners,
        comparisons: tComparisons, baseline: tBaseline, wells: tWells, xref: tXref, downloads: tDownloads}[tab];
      return Promise.resolve(fn(col, g, x, pane)).then(function () { if (ctx.live()) TM.ready('gene/' + tab); });
    }, function (e) {
      main.appendChild(TM.h('h1', null, TM.geneLabel(col)));
      main.appendChild(TM.dataError(e, 'The data of this token'));
      TM.ready('gene:error');
    });
  }
  return {page: page, TABS: TABS};
})();
TM.pages.gene = function (ctx) { return TM.gene.page(ctx); };
