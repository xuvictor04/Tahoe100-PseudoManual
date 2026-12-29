// Loader of the explorer files (docs/explorer-data.md): the path scheme of d/paths.js (EXPLORER_PATHS, read here,
// never copied), the volumes of d/volumes.js and their base addresses in d/hosts.js.
// - web volume (index.html, d/*.js): a <script src> next to this page;
// - data volumes data_<k> / data_dd_<k>: the volume of a path is found by binary search on the volumes' first paths;
//   it is read (1) from the local folder ../<volume>/ next to web/ with a <script src>, then (2) from the address of
//   d/hosts.js with fetch() of the text (raw.githubusercontent.com answers text/plain with nosniff, so a script tag
//   cannot be used there); the payload is taken out with a regular expression and decoded;
// - a file split by rows above file_max_mb is read as <path>.part<k>.js (k = 1 .. of, each in its own volume) and
//   joined (tables by rows, arrays along their first axis);
// - a web file the size guard moved (search shards beyond the first, d/files.js) is read from the data volumes;
// - every file is checked against the run id of d/core.js; decoded files stay in a cache of CACHE_MB MiB (least
//   recently used first out; the d/ meta files are pinned).
TM.load = (function () {
  var TRY_MS = 30000, RETRIES = 2, CACHE_MB = 300, CACHE_MAX = CACHE_MB * 1048576;
  var SHARD_RE = /^TAHOE_SHARD\("([^"]+)","([A-Za-z0-9+/=]*)"\);\s*$/;
  var CALL_RE = /^\s*([A-Z_]+)\(([\s\S]*)\);\s*$/;
  var pending = {};          // shard id -> {got} while its script runs
  var inflight = {};         // path -> promise
  var cache = new Map();     // path -> {sh, bytes}; Map keeps insertion order = LRU order
  var cacheBytes = 0, peakBytes = 0, pinned = {};
  var tracked = null;        // test hook (track): cache key -> WeakRef of every file decoded since
  var status = {};           // volume -> {state, source, tried}
  var rec = {paths: null, volumes: null, hosts: null, hostsError: null};

  window.TAHOE_SHARD = function (id, b64) { var p = pending[id]; if (p) p.got = b64; };

  function script(url, timeoutMs) {        // -> Promise(void); rejects on error or time-out
    return new Promise(function (res, rej) {
      var s = document.createElement('script'), done = false;
      var timer = setTimeout(function () { finish(new Error('no answer within ' + (timeoutMs / 1000) + ' s')); },
        timeoutMs);
      function finish(err) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (s.parentNode) s.parentNode.removeChild(s);
        if (err) rej(err); else res();
      }
      s.onload = function () { finish(null); };
      s.onerror = function () { finish(new Error('not found or not readable')); };
      s.src = url;
      document.head.appendChild(s);
    });
  }
  // a JavaScript call file (d/paths.js, d/volumes.js, d/hosts.js): its JSON argument through the named callback
  function callFile(url, name) {
    return new Promise(function (res, rej) {
      var got;
      window[name] = function (o) { got = o; };
      script(url, TRY_MS).then(function () {
        if (got === undefined) rej(new Error(url + ' ran but did not call ' + name)); else res(got);
      }, rej);
    });
  }
  function shardViaScript(url, id) {
    var p = pending[id] = {got: null};
    return script(url, TRY_MS).then(function () {
      delete pending[id];
      if (p.got === null) throw new Error('the file ran but did not hold data file ' + id);
      return p.got;
    }, function (e) { delete pending[id]; throw e; });
  }
  function fetchText(url) {                // fetch with time-out and retries on 429 / 5xx
    var attempt = 0;
    function one() {
      var ctl = typeof AbortController !== 'undefined' ? new AbortController() : null;
      var timer = setTimeout(function () { if (ctl) ctl.abort(); }, TRY_MS);
      return fetch(url, ctl ? {signal: ctl.signal, cache: 'default'} : {}).then(function (r) {
        clearTimeout(timer);
        if ((r.status === 429 || r.status >= 500) && attempt < RETRIES) {
          attempt++;
          return new Promise(function (res) { setTimeout(res, 1000 * Math.pow(3, attempt - 1)); }).then(one);
        }
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      }, function (e) {
        clearTimeout(timer);
        throw new Error(e && e.name === 'AbortError' ? 'no answer within 30 s' : 'network error (' +
          (e && e.message ? e.message : e) + ')');
      });
    }
    return one();
  }
  function shardViaFetch(url, id) {
    return fetchText(url).then(function (t) {
      var m = SHARD_RE.exec(t);
      if (!m) throw new Error('the text is not a data file');
      if (m[1] !== id) throw new Error('the file holds ' + m[1] + ', not ' + id);
      return m[2];
    });
  }
  function checkRun(sh, where) {
    var run = TM.data && TM.data.meta ? TM.data.meta.run : null;
    if (run && sh.run !== run) {
      var e = new Error('this file is from run ' + sh.run + ', the page from run ' + run +
        ': the data were published again; reload the page (' + where + ')');
      e.runMismatch = true;
      throw e;
    }
    return sh;
  }
  function remember(key, sh) {
    var b = sh.bytes || 0;
    cache.set(key, {sh: sh, bytes: b});
    cacheBytes += b;
    for (var it = cache.keys(), k = it.next(); cacheBytes > CACHE_MAX && !k.done; k = it.next()) {
      if (pinned[k.value] || k.value === key) continue;
      cacheBytes -= cache.get(k.value).bytes;
      cache.delete(k.value);
    }
    if (cacheBytes > peakBytes) peakBytes = cacheBytes;
    if (tracked && typeof WeakRef !== 'undefined') tracked.set(key, new WeakRef(sh));
  }
  // Test hooks (tests/test_explorer_app.py browser_retained): budget(mb) sets the cache size; track() starts
  // recording every decoded file; retained() lists the recorded files still alive (after a garbage collection) that
  // are neither in the cache nor pinned: decoded files a page keeps beyond the cache budget.
  function budget(mb) {
    CACHE_MAX = mb * 1048576;
    for (var it = cache.keys(), k = it.next(); cacheBytes > CACHE_MAX && !k.done; k = it.next()) {
      if (pinned[k.value]) continue;
      cacheBytes -= cache.get(k.value).bytes;
      cache.delete(k.value);
    }
  }
  function track() { tracked = new Map(); }
  function retained() {
    var out = [];
    if (!tracked) return out;
    tracked.forEach(function (ref, key) {
      if (!cache.has(key) && !pinned[key] && ref.deref()) out.push(key);
    });
    return out;
  }
  function fromCache(key) {
    var e = cache.get(key);
    if (!e) return null;
    cache.delete(key);
    cache.set(key, e);
    return e.sh;
  }

  // ------------------------------------------------------------------- the path scheme (d/paths.js)
  function pad(v, w) {                     // Python format(v, '0<w>d'): the sign counts in the width
    var s = String(Math.abs(v)), n = w - (v < 0 ? 1 : 0);
    while (s.length < n) s = '0' + s;
    return (v < 0 ? '-' : '') + s;
  }
  function evalExpr(expr, values) {        // 'name // 100 // 2' with Python floor division
    var parts = expr.split('//').map(function (x) { return x.trim(); });
    var v = values[parts[0]];
    if (v === undefined) throw new Error('d/paths.js: no value for ' + parts[0]);
    for (var i = 1; i < parts.length; i++) v = Math.floor(v / (+parts[i]));
    return v;
  }
  // The path of a key (or a name for the kinds t, xs, xv, meta): the pattern of d/paths.js formatted with the key
  // and the derived value of the key definition ('b = col // 16').
  function path(kind, key) {
    if (!rec.paths) throw new Error('d/paths.js is not loaded');
    var k = rec.paths.kinds[kind];
    if (!k) throw new Error('d/paths.js has no kind ' + kind);
    var pattern = k[0], keydef = String(k[1]);
    var names = {}, re = /\{([A-Za-z_][A-Za-z0-9_]*)/g, m;
    while ((m = re.exec(pattern))) names[m[1]] = 1;
    var list = Object.keys(names);
    if (!list.length) return pattern;
    if (list.length === 1 && list[0] === 'name') return pattern.replace('{name}', String(key));
    var values = {};
    list.forEach(function (n) { values[n] = +key; });
    var d = /^\s*([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s*\/\/\s*(\d+)\s*$/.exec(keydef);
    if (d) values[d[1]] = Math.floor((+key) / (+d[3]));
    return pattern.replace(/\{([^:}]+)(?::([^}]*))?\}/g, function (all, expr, fmt) {
      var v = evalExpr(expr, values), w = /^0?(\d+)d$/.exec(fmt || '');
      return w ? pad(v, +w[1]) : String(v);
    });
  }
  function family(kind) { return rec.paths.kinds[kind][2]; }
  // keys per file of a kind: the divisor of its key definition ('b = col // 16' -> 16, 'cset // 100' -> 100), 1 for
  // the kinds of one key per file (read from d/paths.js: no literal in the pages; TESTS-159)
  function per(kind) {
    var k = rec.paths.kinds[kind], m = /\/\/\s*(\d+)/.exec(String(k[1]));
    return m ? +m[1] : 1;
  }
  // the first key of every file of a kind for the keys 0 .. n-1
  function firstKeys(kind, n) {
    var p = per(kind), out = [];
    for (var k = 0; k < n; k += p) out.push(k);
    return out;
  }
  // Reads the files of a kind at the given keys, four at a time; onFile(sh, key) for each file read. Every file that
  // fails is kept with its error and the reading goes on. -> Promise({n, failed: [[path, message]]})
  function batch(kind, keys, onFile, onProgress) {
    var queue = keys.slice(), failed = [], done = 0;
    function one(k) {
      return file(kind, k).then(function (sh) { onFile(sh, k); }, function (e) {
        failed.push([e.path || path(kind, k), e.message]);
      }).then(function () { done++; if (onProgress) onProgress(done, keys.length, failed.length); });
    }
    function worker() { return queue.length ? one(queue.shift()).then(worker) : Promise.resolve(); }
    return Promise.all([worker(), worker(), worker(), worker()]).then(function () {
      return {n: keys.length, failed: failed};
    });
  }
  // the volume that holds a path of a family: binary search on the first paths (tsf_reader.volume_of)
  function volumeOf(rel, fam) {
    var vols = (rec.volumes || []).filter(function (v) {
      return v.name.indexOf(fam + '_') === 0 && (fam !== 'data' || v.name.indexOf('data_dd_') !== 0);
    }).sort(function (a, b) { return a.first < b.first ? -1 : a.first > b.first ? 1 : 0; });
    var lo = 0, hi = vols.length - 1, at = -1;
    while (lo <= hi) {
      var mid = (lo + hi) >> 1;
      if (vols[mid].first <= rel) { at = mid; lo = mid + 1; } else hi = mid - 1;
    }
    if (at < 0 || rel > vols[at].last) return null;
    return vols[at].name;
  }
  function sources(volume) {
    var list = [{base: '../' + volume + '/', mode: 'script', label: 'local folder ../' + volume + '/'}];
    var h = rec.hosts && rec.hosts[volume];
    if (h && h.replace(/\/?$/, '/') !== list[0].base) {
      var b = h.replace(/\/?$/, '/');
      list.push({base: b, mode: /^https?:/i.test(b) ? 'fetch' : 'script', label: 'online copy ' + b});
    }
    var st = status[volume];
    if (st && st.source) {                 // the source that worked first for this volume goes first
      list.sort(function (a, b) {
        return (a.base === st.source.base ? -1 : 0) - (b.base === st.source.base ? -1 : 0);
      });
    }
    return list;
  }
  function failure(volume, rel, tried, why) {
    var e = new Error(why || ('could not load ' + rel + ' (volume ' + volume + ')'));
    e.volume = volume;
    e.path = rel;
    e.tried = tried;
    if (tried.some(function (t) { return /from run/.test(t[1]); })) e.runMismatch = true;
    return e;
  }
  // one file of a volume, decoded (no cache)
  function one(volume, rel) {
    var id = rel.replace(/\.js$/, ''), tried = [];
    if (volume === 'web') {
      return shardViaScript(rel, id).then(TM.tsf.decode).then(function (sh) {
        sh.source = 'web';
        return checkRun(sh, rel);
      }, function (e) { tried.push([rel, e.message]); throw failure('web', rel, tried); });
    }
    var list = sources(volume), i = 0;
    status[volume] = status[volume] || {state: 'unknown', source: null, tried: []};
    function next() {
      if (i >= list.length) {
        var st = status[volume];
        if (!st.source) st.state = 'unreachable';
        st.tried = tried.slice();
        if (TM.footer) TM.footer();
        throw failure(volume, rel, tried, (rec.hostsError ? 'd/hosts.js could not be read (' + rec.hostsError +
          '); ' : '') + 'no source of volume ' + volume + ' holds ' + rel);
      }
      var s = list[i++], url = s.base + rel;
      var get = s.mode === 'script' ? shardViaScript(url, id) : shardViaFetch(url, id);
      return get.then(TM.tsf.decode).then(function (sh) {
        checkRun(sh, url);
        sh.source = s.label;
        var st = status[volume];
        if (!st.source) {
          st.source = s;
          st.state = s.mode === 'script' ? 'local' : 'online';
          if (TM.footer) TM.footer();
        }
        return sh;
      }).catch(function (e) { tried.push([url, e.message]); return next(); });
    }
    return next();
  }
  // join the parts of a split file: tables by rows, arrays along their first axis
  function join(parts) {
    var sh = parts[0], out = {id: sh.id.replace(/\.part1$/, ''), run: sh.run, kind: sh.kind, meta: sh.meta,
      head: sh.head, a: {}, t: {}, bytes: 0, part: null, source: sh.source, nParts: parts.length};
    Object.keys(sh.a).forEach(function (name) {
      var a0 = sh.a[name], n = 0;
      parts.forEach(function (p) { n += p.a[name].v.length; });
      var v = new a0.v.constructor(n), raw = a0.raw ? new Uint16Array(n) : null, off = 0, rows = 0;
      parts.forEach(function (p) {
        v.set(p.a[name].v, off);
        if (raw) raw.set(p.a[name].raw, off);
        off += p.a[name].v.length;
        rows += p.a[name].shape[0] || 0;
      });
      out.a[name] = {name: name, t: a0.t, shape: [rows].concat(a0.shape.slice(1)), v: v, raw: raw};
      out.bytes += v.byteLength + (raw ? raw.byteLength : 0);
    });
    Object.keys(sh.t).forEach(function (name) {
      var n = 0;
      parts.forEach(function (p) { n += p.t[name].n; });
      var tab = {name: name, n: n, cols: [], c: {}};
      sh.t[name].cols.forEach(function (c0, j) {
        var pcs = parts.map(function (p) { return p.t[name].cols[j]; }), at = [], acc = 0;
        pcs.forEach(function (c) { at.push(acc); acc += c.n; });
        var col = {name: c0.name, t: c0.t, pd: c0.pd, na: c0.na, kind: c0.kind, n: n, joined: true,
          get: function (i) {
            var k = pcs.length - 1;
            while (k > 0 && at[k] > i) k--;
            return pcs[k].get(i - at[k]);
          }};
        if (c0.rawAt) col.rawAt = function (i) { var k = pcs.length - 1; while (k > 0 && at[k] > i) k--;
          return pcs[k].rawAt(i - at[k]); };
        tab.cols.push(col);
        tab.c[col.name] = col;
      });
      out.t[name] = tab;
    });
    parts.forEach(function (p) { if (!Object.keys(sh.a).length) out.bytes += p.bytes; });
    return out;
  }
  // the file at a volume-relative path, whole: the file itself or its parts
  function fileAt(fam, rel) {
    var key = fam + ':' + rel, c = fromCache(key);
    if (c) return Promise.resolve(c);
    if (inflight[key]) return inflight[key];
    var t0 = TM.now();
    function vol(r) { return fam === 'web' ? 'web' : volumeOf(r, fam); }
    function whole() {
      var v = vol(rel);
      if (!v) return Promise.reject(failure(fam, rel, [], rel + ' is in no ' + fam + ' volume of d/volumes.js'));
      return one(v, rel);
    }
    function split(first) {
      var p1 = rel.replace(/\.js$/, '.part1.js'), v1 = vol(p1);
      if (!v1) return Promise.reject(first);
      return one(v1, p1).then(function (s1) {
        var of = s1.part ? s1.part.of : 1, rest = [];
        for (var k = 2; k <= of; k++) {
          var pk = rel.replace(/\.js$/, '.part' + k + '.js'), vk = vol(pk);
          rest.push(vk ? one(vk, pk) : Promise.reject(failure(fam, pk, [], pk + ' is in no volume')));
        }
        return Promise.all(rest).then(function (r) { return join([s1].concat(r)); });
      }, function (e2) {
        var e = first;
        e.tried = (first.tried || []).concat(e2.tried || []);
        throw e;
      });
    }
    var p = whole().catch(function (e) {
      if (e.runMismatch) throw e;
      return split(e);
    }).catch(function (e) {        // a web file the size guard moved: read from the data volumes
      if (fam !== 'web' || e.runMismatch) throw e;
      var v = volumeOf(rel, 'data');
      if (!v) throw e;
      return one(v, rel).catch(function (e2) { e.tried = (e.tried || []).concat(e2.tried || []); throw e; });
    }).then(function (sh) {
      sh.ms = TM.now() - t0;
      sh.path = rel;
      remember(key, sh);
      delete inflight[key];
      TM.log(fam + ' ' + rel + ' ' + sh.ms.toFixed(0) + ' ms from ' + sh.source);
      return sh;
    }, function (e) { delete inflight[key]; throw e; });
    inflight[key] = p;
    return p;
  }
  // The file of a key of a kind (d/paths.js); opts.pin keeps it in the cache.
  function file(kind, key, opts) {
    var rel = path(kind, key);
    return fileAt(family(kind), rel).then(function (sh) {
      if (opts && opts.pin) pinned[family(kind) + ':' + rel] = 1;
      return sh;
    });
  }
  function meta(name) {
    var rel = path('meta', name);
    return fileAt('web', rel).then(function (sh) { pinned['web:' + rel] = 1; return sh; });
  }
  // d/paths.js, d/volumes.js, d/hosts.js (plain call files); hosts.js may fail: the error is kept and shown
  function start() {
    return Promise.all([callFile('d/paths.js', 'TAHOE_PATHS'), callFile('d/volumes.js', 'TAHOE_VOLUMES'),
      callFile('d/hosts.js', 'TAHOE_HOSTS').catch(function (e) { rec.hostsError = e.message; return {hosts: {}}; }),
      callFile('d/vault.js', 'TAHOE_VAULT').catch(function () { return null; })])
      .then(function (r) {
        rec.paths = r[0].paths || r[0];
        rec.volumes = r[1];
        rec.hosts = (r[2] && r[2].hosts) || {};
        rec.vault = r[3];
        return rec;
      });
  }
  function cached(kind, key) {
    var rel = path(kind, key), e = cache.get(family(kind) + ':' + rel);
    return e ? e.sh : null;
  }
  return {start: start, file: file, fileAt: fileAt, meta: meta, path: path, volumeOf: volumeOf, sources: sources,
    per: per, firstKeys: firstKeys, batch: batch, budget: budget, track: track, retained: retained,
    status: status, cached: cached, rec: rec, CACHE_MB: CACHE_MB, CALL_RE: CALL_RE,
    stats: function () { return {entries: cache.size, bytes: cacheBytes, peak: peakBytes}; },
    getHosts: function () { return {hosts: rec.hosts, error: rec.hostsError}; }};
})();
TM.path = TM.load.path;
// the files of a batch that could not be read: every one with its error, "k of N files" (LOOKUPS-EXPLORER-196)
TM.batchFailures = function (res, what) {
  if (!res.failed.length) return null;
  var ul = TM.h('ul', {class: 'small'}, res.failed.map(function (f) {
    return TM.h('li', null, TM.h('code', null, f[0]), ': ', f[1]); }));
  return TM.h('div', {class: 'errbox', role: 'alert', dataset: {errbox: 'batch'}}, TM.h('strong', null,
    res.failed.length + ' of ' + res.n + ' ' + (what || 'files') + ' could not be read; the list below is computed ' +
    'without them'), ul);
};

// A standard "file could not be loaded" box: which file, which volume, every source tried with its error, the
// d/hosts.js error when that file failed, and what still works.
TM.dataError = function (e, what, works) {
  var hostErr = TM.load.rec.hostsError;
  var get = e && e.runMismatch ? 'reload the page (the data and the page come from different runs); if it stays, ' +
    'open the page and the data of the same publication.' : 'open the explorer from the folder the pipeline wrote ' +
    '(OUT/explorer/web/index.html, with the data_<k> folders next to web/), or the published site when online; ' +
    'tahoemap/tsf_reader.py reads the file in Python.';
  return TM.errorBox({title: (what || 'A data file') + ' could not be loaded', message: (e && e.message) +
    (hostErr ? ' [d/hosts.js: ' + hostErr + ']' : ''), volume: e && e.volume, path: e && e.path, tried: e && e.tried,
    works: works || 'the other sections of this page and every other page.', get: get});
};
