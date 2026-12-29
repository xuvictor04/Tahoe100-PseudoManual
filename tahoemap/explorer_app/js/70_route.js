// Boot, the shared data model (TM.data), hash routes, the home page and the footer.
// Routes: #/<kind>/<arg>/...?<table state>. Segments are encodeURIComponent-coded; every entity link is a real
// <a href>. Pages register in TM.pages[kind] = function (ctx) {...}; ctx = {segs, params, main, seq, live()}. A page
// calls TM.ready('<kind>[/<tab>]') when it has drawn what it draws without user action.

// ----------------------------------------------------------------------------- data model
// d/core.js (dims, run id, stages, parameters, modules, row counts), d/flags.js (registry entries of the ids that
// occur, with the thresholds in effect), d/keys.js (the key tables: labels by key), d/docs.js (column definitions of
// every source file and the docs texts), d/search/<k>.js (token labels).
TM.data = {};
function tabCols(tab) {
  var o = {};
  if (tab) tab.cols.forEach(function (c) { o[c.name] = c; });
  return o;
}
TM.setupData = function (core, flags, keys, docs) {
  var D = TM.data, m = core.meta;
  D.meta = m;
  D.dims = m.dims || {};
  D.run = m.run;
  D.flags = (flags.meta && flags.meta.ids) || {};
  D.keys = keys.t;
  D.G = D.dims.G; D.N = D.dims.N; D.L = D.dims.L; D.D = D.dims.D; D.DR = D.dims.DR; D.P = D.dims.P;
  D.modules = m.modules || [];
  // drug-doses: key -> drug_rank, labels, conc, vehicle
  var dd = tabCols(keys.t.dds), n = keys.t.dds ? keys.t.dds.n : 0;
  D.dd = {drug: [], dose: [], unit: [], conc: new Float64Array(D.D), drugRank: new Int32Array(D.D), vehicle: [],
    label: []};
  for (var i = 0; i < n; i++) {
    var k = dd.dd.get(i);
    D.dd.drug[k] = dd.drug.get(i);
    D.dd.dose[k] = dd.dose.get(i);
    D.dd.unit[k] = dd.unit ? dd.unit.get(i) : '';
    D.dd.conc[k] = dd.conc.get(i);
    D.dd.drugRank[k] = dd.drug_rank.get(i);
    D.dd.vehicle[k] = !!dd.is_vehicle.get(i);
    D.dd.label[k] = D.dd.drug[k] + ' ' + D.dd.dose[k] + (D.dd.unit[k] ? ' ' + D.dd.unit[k] : '');
  }
  var dr = tabCols(keys.t.drugs);
  D.drug = {label: [], vehicle: [], dds: []};
  for (i = 0; i < (keys.t.drugs ? keys.t.drugs.n : 0); i++) {
    var r = dr.drug_rank.get(i);
    D.drug.label[r] = dr.drug.get(i);
    D.drug.vehicle[r] = !!dr.is_vehicle.get(i);
    D.drug.dds[r] = [];
  }
  for (k = 0; k < D.D; k++) if (D.drug.dds[D.dd.drugRank[k]]) D.drug.dds[D.dd.drugRank[k]].push(k);
  var ln = tabCols(keys.t.lines);
  D.line = {id: [], name: [], depmap: [], noLineId: []};
  for (i = 0; i < (keys.t.lines ? keys.t.lines.n : 0); i++) {
    var l = ln.line.get(i);
    D.line.id[l] = ln.cell_line_id.get(i);
    D.line.noLineId[l] = !!ln.no_line_id.get(i);
  }
  // the line labels of tables/lines when d/keys.js carries them (request explorer-app--2 (b)); else read from the
  // line files when a search or a line page needs them (TM.loadLineNames)
  var lab = tabCols(keys.t.lines_labels);
  for (i = 0; i < (keys.t.lines_labels ? keys.t.lines_labels.n : 0); i++) {
    var ll = lab.line.get(i);
    D.line.name[ll] = lab.cell_name ? lab.cell_name.get(i) : null;
    D.line.depmap[ll] = lab.depmap_id ? lab.depmap_id.get(i) : null;
  }
  if (keys.t.lines_labels) TM._lines = Promise.resolve([]);
  var pl = tabCols(keys.t.plates);
  D.plate = {label: []};
  for (i = 0; i < (keys.t.plates ? keys.t.plates.n : 0); i++) D.plate.label[pl.plate.get(i)] = pl.plate_label.get(i);
  var we = tabCols(keys.t.wells);
  D.well = {sample: [], plate: new Int32Array(D.N), slot: new Int32Array(D.N)};
  for (i = 0; i < (keys.t.wells ? keys.t.wells.n : 0); i++) {
    var w = we.w.get(i);
    D.well.sample[w] = we.sample.get(i);
    D.well.plate[w] = we.plate.get(i);
    D.well.slot[w] = we.slot.get(i);
  }
  var gk = tabCols(keys.t.genes);
  D.gene = {symbol: new Array(D.G), label: new Array(D.G), token: new Float64Array(D.G), ensembl: new Array(D.G),
    reads: new Float64Array(D.G), tieGroup: new Int32Array(D.G), tieSize: new Int32Array(D.G)};
  for (i = 0; i < (keys.t.genes ? keys.t.genes.n : 0); i++) {
    var c = gk.col.get(i);
    D.gene.symbol[c] = gk.symbol.get(i);
    D.gene.token[c] = gk.token_id.get(i);
    D.gene.ensembl[c] = gk.ensembl_id.get(i);
    D.gene.reads[c] = gk.reads_total.get(i);
    D.gene.tieGroup[c] = gk.gene_key_tie_group.get(i);
    D.gene.tieSize[c] = gk.gene_key_tie_size.get(i);
  }
  // column definitions: docs[path][column] = {dtype, role, unit, definition}
  D.docs = {};
  D.fileDocs = {};
  D.texts = {};
  var dc = tabCols(docs.t.cols);
  for (i = 0; i < (docs.t.cols ? docs.t.cols.n : 0); i++) {
    var p = dc.path.get(i);
    (D.docs[p] = D.docs[p] || {})[dc.column.get(i)] = {dtype: dc.dtype.get(i), role: dc.role.get(i),
      unit: dc.unit.get(i), definition: dc.definition.get(i)};
  }
  var df = tabCols(docs.t.files);
  for (i = 0; i < (docs.t.files ? docs.t.files.n : 0); i++) {
    D.fileDocs[df.path.get(i)] = {stage: df.stage.get(i), definition: df.definition.get(i)};
  }
  var dt = tabCols(docs.t.texts);
  for (i = 0; i < (docs.t.texts ? docs.t.texts.n : 0); i++) D.texts[dt.name.get(i)] = dt.text.get(i);
};
// a stage parameter from d/core.js (the stage's info.json "parameters"); undefined when absent
TM.param = function (stage, name) {
  var p = TM.data.meta.parameters || {}, s = p[stage];
  if (!s) return undefined;
  if (s[name] !== undefined) return s[name];
  for (var part in s) if (s[part] && typeof s[part] === 'object' && s[part][name] !== undefined) return s[part][name];
  return undefined;
};
// the definition of a column of a source file (d/docs.js); '' when none is recorded
TM.colDoc = function (src, col) {
  var d = TM.data.docs[src];
  var e = d ? d[col] : null;
  if (!e) return '';
  return e.definition + (e.unit ? ' [unit: ' + e.unit + ']' : '') + ' (' + e.dtype + ', role ' + e.role + ')';
};
TM.colRole = function (src, col) {
  var d = TM.data.docs[src];
  return d && d[col] ? d[col].role : '';
};
// the class of a value cell by the role of its source column: flag-derived values sit in tm-flag (R5)
TM.roleCls = function (src, col, base) {
  var r = TM.colRole(src, col), f = ['flag', 'flag_text', 'flag_tally', 'flag_record'].indexOf(r) >= 0;
  return ((base || '') + (f ? ' tm-flag' : '')).trim() || null;
};
// token labels from the search shards (d/search/<k>.js), loaded after boot; symbols from d/keys.js until then
TM.geneLabel = function (col) {
  var G = TM.data.gene;
  if (col === null || col === undefined || col < 0 || col >= TM.data.G) return 'col:' + col;
  return G.label[col] || G.symbol[col] || ('col:' + col);
};
TM.lineLabel = function (l) {
  var L = TM.data.line;
  if (l === null || l === undefined || l < 0 || l >= TM.data.L) return 'line:' + l;
  return L.name[l] || L.id[l] || ('line:' + l);
};
TM.ddLabel = function (dd) {
  return dd >= 0 && dd < TM.data.D ? TM.data.dd.label[dd] : 'dd:' + dd;
};
TM.drugLabel = function (r) { return TM.data.drug.label[r] !== undefined ? TM.data.drug.label[r] : 'drug:' + r; };
TM.plateLabel = function (p) { return TM.data.plate.label[p] !== undefined ? TM.data.plate.label[p] : 'plate:' + p; };
TM.geneLink = function (col, text) { return TM.a(TM.href.gene(+col), text || TM.geneLabel(+col)); };
TM.ddLink = function (dd, text) { return TM.a(TM.href.dd(+dd), text || TM.ddLabel(+dd)); };
TM.lineLink = function (l, text) { return TM.a(TM.href.line(+l), text || TM.lineLabel(+l)); };
TM.drugLink = function (r, text) { return TM.a(TM.href.drug(+r), text || TM.drugLabel(+r)); };
TM.plateLink = function (p, text) { return TM.a(TM.href.plate(+p), text || TM.plateLabel(+p)); };
TM.moduleLink = function (m, text) { return TM.a(TM.href.module(+m), text || 'M' + m); };
// the vault note of an entity by key (d/vault.js: the vault's .tahoemap-paths.json and the results-branch base, when
// the explorer stage wrote it); null without it (LOOKUPS-EXPLORER-152)
TM.vaultLink = function (kind, key) {
  var v = TM.load.rec.vault, paths = v && v.paths && v.paths[kind];
  var p = paths ? paths[String(key)] : null;
  if (!p) return null;
  var parts = String(p).split('#'), url = (v.base || '') + parts[0].split('/').map(encodeURIComponent).join('/') +
    (parts[1] ? '#' + encodeURIComponent(parts[1]) : '');
  return v.base ? TM.ext(url, 'vault note') : TM.h('span', {class: 'small'}, 'vault note ' + p);
};
// the label search shards: every token's label, symbol, token id and Ensembl id (numeric entities only)
TM.loadSearch = function () {
  if (TM._search) return TM._search;
  var ps = TM.load.firstKeys('search', TM.data.G).map(function (k) { return TM.load.file('search', k, {pin: 1}); });
  TM._search = Promise.all(ps).then(function (shs) {
    var G = TM.data.gene;
    shs.forEach(function (sh) {
      var t = sh.t.tokens, c = tabCols(t);
      for (var i = 0; i < t.n; i++) G.label[c.col.get(i)] = c.label.get(i);
    });
    return shs;
  });
  return TM._search;
};
// the line names (tables/lines rows of the l files: cell_name, depmap_id, cellosaurus_id), loaded on demand
TM.loadLineNames = function () {
  if (TM._lines) return TM._lines;
  var ps = [];
  for (var l = 0; l < TM.data.L; l++) ps.push(TM.load.file('l', l));
  TM._lines = Promise.all(ps).then(function (shs) {
    var L = TM.data.line;
    shs.forEach(function (sh, l) {
      var t = sh.t.line;
      if (!t || !t.n) return;
      var c = tabCols(t);
      L.name[l] = c.cell_name ? c.cell_name.get(0) : null;
      L.depmap[l] = c.depmap_id ? c.depmap_id.get(0) : null;
    });
    return shs;
  });
  return TM._lines;
};

// ----------------------------------------------------------------------------- router
TM.route = {seq: 0, cur: null, params: new URLSearchParams()};
TM.route.parse = function (hash) {
  var h = (hash || '').replace(/^#/, '');
  var qi = h.indexOf('?'), path = qi >= 0 ? h.slice(0, qi) : h, qs = qi >= 0 ? h.slice(qi + 1) : '';
  var segs = path.split('/').filter(function (x) { return x !== ''; }).map(function (s) {
    try { return decodeURIComponent(s); } catch (e) { return s; }
  });
  return {path: path || '/', segs: segs, params: new URLSearchParams(qs)};
};
TM.route.setParams = function (o) {
  var P = TM.route.params;
  Object.keys(o).forEach(function (k) {
    if (o[k] === null || o[k] === undefined || o[k] === '') P.delete(k); else P.set(k, o[k]);
  });
  var cur = TM.route.cur, qs = P.toString();
  var h = '#' + (cur ? cur.path : '/') + (qs ? '?' + qs : '');
  history.replaceState(history.state, '', h);
  if (cur) cur.hash = h;
};
TM.route.go = function (hash, replace) {
  if (replace) { history.replaceState(null, '', hash); TM.route.render(); } else location.hash = hash;
};
TM.route.render = function () {
  var r = TM.route.parse(location.hash);
  var seq = ++TM.route.seq;
  TM.route.params = r.params;
  TM.route.cur = {path: r.path || '/', segs: r.segs, seq: seq, hash: location.hash};
  var main = document.getElementById('main');
  var prevPath = TM.route.lastPath, prevHash = TM.route.lastHash;
  TM.route.lastPath = r.path;
  TM.route.lastHash = location.hash;
  if (prevHash !== undefined && prevHash !== location.hash) TM.bannerReset();
  TM.clear(main);
  document.documentElement.removeAttribute('data-ready');
  var kind = r.segs[0] || 'home';
  var fn = TM.pages[kind];
  var ctx = {segs: r.segs, params: r.params, main: main, seq: seq, kind: kind,
    live: function () { return seq === TM.route.seq; }};
  if (prevPath !== r.path) window.scrollTo(0, 0);
  if (!fn) {
    main.appendChild(TM.h('h1', null, 'No page called "' + kind + '"'));
    main.appendChild(TM.p('This address does not match a page of the explorer. ', TM.a('#/', 'Home page'),
      '; search for it: ', TM.a(TM.href.search(r.segs.join(' ')), r.segs.join(' '))));
    TM.ready('unknown');
    return;
  }
  var t0 = TM.now();
  function fail(e) {
    if (!ctx.live()) return;
    main.appendChild(TM.errorBox({title: 'This page could not be drawn', message: e && e.message, path: e && e.path,
      volume: e && e.volume, tried: e && e.tried, works: 'the search box, the home page and every other page.',
      get: 'copy the diagnostics (banner at the top) and report them.'}));
    TM.banner('Page ' + kind + ' failed: ' + (e && e.message), e && e.stack);
    TM.ready(kind + ':error');
  }
  try {
    Promise.resolve(fn(ctx)).then(function () { TM.time('page.' + kind, TM.now() - t0); }, fail);
  } catch (e) {
    fail(e);
  }
};
// a key form ('col:12', 'drug:3', 'line:2', 'module:7', 'plate:1', '45' for a drug-dose) -> int, or null
TM.keyOf = function (seg, prefix) {
  if (seg === undefined || seg === null) return null;
  var s = String(seg), m = new RegExp('^' + prefix + ':(-?\\d+)$').exec(s);
  if (m) return +m[1];
  if (!prefix && /^-?\d+$/.test(s)) return +s;
  return null;
};

// ----------------------------------------------------------------------------- footer
TM.footer = function () {
  var f = document.getElementById('tm-foot');
  if (!f || !TM.data.meta) return;
  var m = TM.data.meta;
  TM.clear(f);
  var st = TM.load.status, vols = Object.keys(st).sort();
  f.appendChild(TM.h('div', {class: 'foot-row', dataset: {datasource: vols.map(function (v) {
    return v + ':' + st[v].state; }).join(' ')}}, TM.h('strong', null, 'Data volumes: '), vols.length ?
    vols.map(function (v) { return v + ' ' + (st[v].source ? st[v].source.label : st[v].state); }).join('; ') :
    'not read yet (read when a page needs them)'));
  f.appendChild(TM.h('div', {class: 'foot-row'}, 'Run ', TM.h('span', {class: 'mono', id: 'tm-run'}, m.run),
    '; explorer version ' + m.explorer_version + '; stage versions: ' +
    Object.keys(m.stages || {}).sort().map(function (k) { return k + ' ' + m.stages[k].version; }).join(', ')));
  f.appendChild(TM.vehicleLine());
};

// ----------------------------------------------------------------------------- home
TM.pages.home = function (ctx) {
  var main = ctx.main, D = TM.data;
  main.appendChild(TM.h('h1', {class: 'home-title'}, 'Tahoe-100M explorer'));
  main.appendChild(TM.p('The numbers this pipeline computed from the Tahoe-100M counts, for every gene token, drug, ' +
    'drug-dose, cell line, plate and well, with the definition of each column. Search a label or a key, then follow ' +
    'the links. Every list holds every row or states "k of N" and where all N rows are; flags are shown as ids next ' +
    'to the values and never remove, move or select a row.'));
  main.appendChild(TM.search.box({big: true}));
  var what = TM.section('What the run holds');
  what.appendChild(TM.p(TM.fmt.int(D.G) + ' gene tokens, ' + TM.fmt.int(D.DR) + ' drugs at ' + TM.fmt.int(D.D) +
    ' drug-doses (the vehicle included), ' + TM.fmt.int(D.L) + ' cell lines, ' + TM.fmt.int(D.N) + ' wells on ' +
    TM.fmt.int(D.P) + ' plates, ' + TM.fmt.int(D.modules.length) + ' modules of the nodal map.'));
  what.appendChild(TM.vehicleLine());
  what.appendChild(TM.h('ul', {class: 'method'},
    TM.h('li', null, 'Pooled values: per drug-dose and token, lfc is the log2 fold change against the plate\u2019s ' +
      'drug-well median of the line, z the pooled z after the plate factor, q the one-sided Benjamini-Hochberg ' +
      'q of z > 0 or z < 0 over the drug-doses of the token, call the stored rule; each with its uncorrected twin ' +
      '(lfc_W0, z_unscaled, ..._unscaled) beside it.'),
    TM.h('li', null, 'Per-line values come from the per-line tensor (float16 in these files); per-well values from ' +
      'the effects arrays (float32). Downloads hold the stored values.'),
    TM.h('li', null, 'Cross-references (gene and drug annotations, genotype records, published lists) are shown ' +
      'after the numbers, in sections marked Cross-reference. Lists compiled for this suite appear only when the run ' +
      'used --with-suite-lists.'),
    TM.h('li', null, 'Every number is the stored value; values computed in the page are marked "computed in this ' +
      'page" with their formula.')));
  main.appendChild(what);
  var br = TM.section('Browse (complete, sortable tables)');
  br.dataset.browse = 1;
  br.appendChild(TM.h('ul', {class: 'browse'},
    [['genes', 'Gene tokens', D.G], ['drugs', 'Drugs', D.DR], ['drugdoses', 'Drug-doses', D.D],
      ['lines', 'Cell lines', D.L], ['modules', 'Modules', D.modules.length], ['plates', 'Plates', D.P],
      ['sets', 'Line sets of the comparisons', null]].map(function (x) {
      return TM.h('li', null, TM.a(TM.href.browse(x[0]), x[1]), x[2] !== null ? ' (' + TM.fmt.int(x[2]) + ')' : '');
    })));
  main.appendChild(br);
  var more = TM.section('More');
  more.appendChild(TM.h('ul', {class: 'links'},
    TM.h('li', null, TM.a('map/gene_map.html', 'Gene map'), ': the vector space drawn as a map (the map page of ' +
      'this site).'),
    TM.h('li', null, TM.a(TM.href.files(), 'What is where'), ': every file of the run, the explorer file that ' +
      'shows it, or why it is listed only.'),
    TM.h('li', null, TM.a(TM.href.about(), 'About'), ': stage versions, options, parameters, rows shown of rows in ' +
      'each source table, the flag registry entries of this run, validation tables.'),
    TM.h('li', null, TM.a(TM.href.downloads(), 'Downloads'), ': the data file format and the Python reader.'),
    TM.h('li', null, 'Documents: ', Object.keys(D.texts).sort().map(function (n, j) {
      return [j ? ', ' : '', TM.a(TM.href.doc(n), n)];
    }))));
  main.appendChild(more);
  var ci = D.meta.citation;
  if (ci && ci.dataset) {           // common.CITATION in d/core.js (request explorer-app--2 (c))
    var cite = TM.section('How to cite');
    cite.dataset.cite = 1;
    cite.appendChild(TM.p('The data: ', ci.url ? TM.ext(ci.url, ci.dataset) : ci.dataset, ', licence ' +
      ci.licence + '.'));
    cite.appendChild(TM.p('The paper: ' + ci.paper + (ci.doi ? ' ' : ''), ci.doi ? TM.ext('https://doi.org/' +
      ci.doi, 'doi.org/' + ci.doi) : ''));
    main.appendChild(cite);
  }
  TM.ready('home');
};

// ----------------------------------------------------------------------------- boot
TM.boot = function () {
  var t0 = TM.now();
  var top = document.getElementById('tm-top');
  var main = document.getElementById('main');
  var eb = document.getElementById('tm-errbanner');
  if (eb) {
    eb.querySelector('[data-act="copy"]').addEventListener('click',
      function (e) { TM.copyText(TM.diagnostics(), e.target); });
    eb.querySelector('[data-act="close"]').addEventListener('click', function () { eb.hidden = true; });
  }
  if (typeof DecompressionStream === 'undefined') {
    TM.clear(main).appendChild(TM.errorBox({title: 'This browser cannot open the explorer', message: 'The data files ' +
      'are compressed, and this browser has no DecompressionStream. Use Chrome or Edge 80 or later, Firefox 113 or ' +
      'later, or Safari 16.4 or later.'}));
    TM.ready('boot:error');
    return;
  }
  TM.clear(main).appendChild(TM.p('Loading the explorer...'));
  return TM.load.start().then(function () {
    return Promise.all([TM.load.meta('core'), TM.load.meta('flags'), TM.load.meta('keys'), TM.load.meta('docs')]);
  }).then(function (r) {
    TM.setupData(r[0], r[1], r[2], r[3]);
    var missing = ['dims', 'run', 'stages', 'parameters', 'modules', 'vehicle_rule'].filter(function (k) {
      return r[0].meta[k] === undefined;
    });
    var slot = top.querySelector('.top-search');
    if (slot) slot.appendChild(TM.search.box({}));
    var short = top.querySelector('[data-act="short"]');
    if (short) short.addEventListener('change', function () { TM.state.short = short.checked; TM.route.render(); });
    window.addEventListener('hashchange', TM.route.render);
    TM.footer();
    TM.time('boot', TM.now() - t0);
    if (missing.length) missing.forEach(function (k) { main.appendChild(TM.missingConstant(k)); });
    return TM.loadSearch().catch(function (e) {
      TM.banner('The label search files could not be loaded: ' + e.message);
    }).then(function () { TM.route.render(); });
  }, function (e) {
    TM.clear(main).appendChild(TM.errorBox({title: 'The explorer could not start', message: e.message, volume: 'web',
      path: e.path, tried: e.tried, works: 'nothing on this page: the d/ files are needed by every page.',
      get: e.runMismatch ? 'reload the page; the site was being published again.' : 'open index.html from the ' +
        'folder the pipeline wrote (OUT/explorer/web), next to its d/ folder, or open the published site.'}));
    TM.banner('Start-up failed: ' + e.message, JSON.stringify(e.tried || []));
    TM.ready('boot:error');
  });
};
