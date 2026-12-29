// The drug page: #/drug/<drug:R | label>[/<tab>]. Tabs: overview (the drug's rows: tables/drugs, embed/drugs, the
// key row; its doses), genes (every token at every dose: z and lfc per dose from the drug-dose files; the Simple
// preset shows the highest dose and counts the hidden columns), similar (cosine of the drug vectors of every drug,
// computed in the page from the dr files), xref (xr/dr: Tahoe and ChEMBL annotations side by side, as stored),
// downloads. The header prints the drug label and drug_rank (LOOKUPS-EXPLORER-184).
TM.drug = (function () {
  var TABS = [['overview', 'Overview'], ['genes', 'Tokens by dose'], ['similar', 'Drug cosines'],
    ['xref', 'Cross-reference'], ['downloads', 'Downloads']];
  function D() { return TM.data; }
  function resolve(seg) {
    var k = TM.keyOf(seg, 'drug');
    if (k !== null) return k >= 0 && k < D().DR ? [k] : [];
    var lo = String(seg).toLowerCase(), out = [];
    D().drug.label.forEach(function (lab, r) { if (String(lab).toLowerCase() === lo) out.push(r); });
    return out;
  }
  function tabBar(r, cur) {
    return TM.h('nav', {class: 'tabs', 'aria-label': 'drug tabs'}, TABS.map(function (t) {
      return TM.a(TM.href.drug(r, t[0]), t[1], {class: t[0] === cur ? 'on' : null, dataset: {tab: t[0]}});
    }));
  }
  function doses(r) {
    return D().drug.dds[r].slice().sort(function (a, b) { return D().dd.conc[a] - D().dd.conc[b] || a - b; });
  }
  function tOverview(r, sh, pane) {
    var ds = doses(r);
    pane.appendChild(TM.h('h2', null, 'Doses (' + ds.length + ', by conc, then dd)'));
    pane.appendChild(TM.h('ul', {class: 'doses'}, ds.map(function (d) {
      return TM.h('li', null, TM.ddLink(d), ' dd:' + d + ', conc ' + TM.csv.num(D().dd.conc[d], 'f64') + ' ' +
        D().dd.unit[d] + (D().dd.vehicle[d] ? ' (vehicle)' : ''));
    })));
    pane.appendChild(TM.vehicleLine());
    pane.appendChild(TM.parts.fileView(sh, {open: function (p) { return !TM.parts.isFlag(TM.parts.src(sh, p)); },
      prefix: 'dr_', keyText: 'drug' + r}));
  }
  // every token x every dose: z and lfc per dose (columns z@<dd>, lfc@<dd>); Simple shows the highest dose only
  function tGenes(r, sh, pane) {
    var ds = doses(r), G = D().G;
    pane.appendChild(TM.p('Every token (' + TM.fmt.int(G) + ') at every dose of the drug: the pooled z and lfc of ' +
      'atlas/effects (the drug-dose files p/), each beside its twin. Simple columns show the highest dose; the other ' +
      'doses\u2019 columns are counted as hidden.'));
    return Promise.all(ds.map(function (d) { return TM.load.file('p', d); })).then(function (ps) {
      var cols = [{key: 'col', label: 'col', type: 'int', simple: true, get: function (i) { return i; },
        show: function (i) { return TM.parts.link('gene', i); }}];
      ps.forEach(function (p, j) {
        var d = ds[j], top = j === ds.length - 1;
        ['z', 'z_unscaled', 'lfc', 'lfc_W0'].forEach(function (n) {
          var a = p.a[n];
          if (!a) return;
          cols.push({key: n + '@' + d, label: n + ' ' + D().dd.dose[d] + ' (dd:' + d + ')', type: 'f32', cls: 'num',
            simple: top && ['z', 'z_unscaled', 'lfc', 'lfc_W0'].indexOf(n) >= 0,
            doc: TM.colDoc(TM.parts.src(p, n), 'value'),
            get: function (i) { return a.v[i]; }});
        });
      });
      var last = ds[ds.length - 1];
      pane.appendChild(TM.table({key: 'dg', n: G, cols: cols, sort: [['z@' + last, 'desc']],
        csv: 'drug' + r + '_tokens'}).el);
    }, function (e) { pane.appendChild(TM.dataError(e, 'A drug-dose file of this drug')); });
  }
  // cosine of this drug's vector (embed/drug_vectors) with that of every drug (computed in the page)
  function tSimilar(r, sh, pane) {
    var DR = D().DR, me = sh.a['embed.drug_vectors'], meU = sh.a['embed.drug_vectors_unscaled'];
    if (!me) { pane.appendChild(TM.p('0 of 0 rows: embed/drug_vectors is not in this run')); return null; }
    pane.appendChild(TM.p('Cosine of the drug vectors (embed/drug_vectors, and the _unscaled twin) of this drug and ' +
      'every drug, computed in this page: cos = dot(a, b) / (|a| |b|), from -1 to 1. It reads every drug file (' +
      TM.fmt.int(DR) + ' files).'));
    var ps = [];
    for (var k = 0; k < DR; k++) ps.push(TM.load.file('dr', k));
    function cos(a, b) {
      var s = 0, na = 0, nb = 0;
      for (var i = 0; i < a.length; i++) { s += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i]; }
      return na > 0 && nb > 0 ? s / Math.sqrt(na * nb) : NaN;
    }
    return Promise.all(ps).then(function (all) {
      var c = new Float64Array(DR), cu = new Float64Array(DR);
      all.forEach(function (o, k2) {
        var v = o.a['embed.drug_vectors'], vu = o.a['embed.drug_vectors_unscaled'];
        c[k2] = v ? cos(me.v, v.v) : NaN;
        cu[k2] = vu && meU ? cos(meU.v, vu.v) : NaN;
      });
      pane.appendChild(TM.table({key: 'dsim', n: DR, csv: 'drug' + r + '_cosines', sort: [['cos', 'desc']], cols: [
        {key: 'drug_rank', label: 'drug', type: 'int', get: function (i) { return i; },
          show: function (i) { return TM.parts.link('drug', i); }},
        {key: 'cos', label: 'cos', type: 'f64', cls: 'num', computed: true, get: function (i) { return c[i]; },
          doc: 'cosine of the two drug vectors (embed/drug_vectors), computed in this page'},
        {key: 'cos_unscaled', label: 'cos_unscaled', type: 'f64', cls: 'num', computed: true,
          get: function (i) { return cu[i]; }, doc: 'the same with embed/drug_vectors_unscaled'}]}).el);
    }, function (e) { pane.appendChild(TM.dataError(e, 'A drug file')); });
  }
  function tXref(r, sh, pane) {
    pane.appendChild(TM.h('h2', {class: 'tm-xref'}, 'Cross-reference: xr/dr (annotations of this drug and its ' +
      'drug-doses, as stored)'));
    return TM.load.file('xd', r).then(function (x) {
      pane.appendChild(TM.parts.fileView(x, {xref: true, prefix: 'xd_', keyText: 'drug' + r,
        open: function (p) { return /^(reference\.drugs|xref\.crossref\.drugs|xref\.crossref\.dds)$/.test(p); }}));
    }, function (e) { pane.appendChild(TM.dataError(e, 'The cross-reference file of this drug')); });
  }
  function tDownloads(r, sh, pane) {
    var ul = TM.h('ul', {class: 'files'});
    [['dr', r], ['xd', r]].concat(doses(r).map(function (d) { return ['p', d]; })).forEach(function (k) {
      var rel = TM.load.path(k[0], k[1]), v = TM.load.volumeOf(rel, 'data');
      ul.appendChild(TM.h('li', null, TM.h('code', null, rel), ' (volume ' + v + '): ',
        TM.load.sources(v).map(function (s, j) { return [j ? ' | ' : '', TM.a(s.base + rel, s.label)]; })));
    });
    pane.appendChild(ul);
  }
  function page(ctx) {
    var main = ctx.main, seg = ctx.segs[1] || '', rs = resolve(seg);
    if (rs.length !== 1) {
      main.appendChild(TM.h('h1', null, 'Drug "' + seg + '"'));
      main.appendChild(rs.length ? TM.h('ul', null, rs.map(function (r) {
        return TM.h('li', null, TM.drugLink(r, TM.drugLabel(r) + ' (drug:' + r + ')')); })) :
        TM.p('No drug has this label. ', TM.a(TM.href.search(seg), 'Search for it'), '.'));
      TM.ready('drug:candidates');
      return null;
    }
    var r = rs[0], tab = ctx.segs[2] || 'overview';
    if (!TABS.some(function (t) { return t[0] === tab; })) tab = 'overview';
    return TM.load.file('dr', r).then(function (sh) {
      if (!ctx.live()) return null;
      main.appendChild(TM.h('h1', null, TM.drugLabel(r), TM.h('span', {class: 'sym-sub'}, ' drug_rank ' + r)));
      var vl = TM.vaultLink('drug', r);
      if (vl) main.appendChild(TM.p({class: 'small'}, vl));
      main.appendChild(tabBar(r, tab));
      var pane = TM.h('div', {class: 'tabpane', dataset: {tab: tab}});
      main.appendChild(pane);
      var fn = {overview: tOverview, genes: tGenes, similar: tSimilar, xref: tXref, downloads: tDownloads}[tab];
      return Promise.resolve(fn(r, sh, pane)).then(function () { if (ctx.live()) TM.ready('drug/' + tab); });
    }, function (e) {
      main.appendChild(TM.dataError(e, 'The file of this drug'));
      TM.ready('drug:error');
    });
  }
  return {page: page, TABS: TABS};
})();
TM.pages.drug = function (ctx) { return TM.drug.page(ctx); };
