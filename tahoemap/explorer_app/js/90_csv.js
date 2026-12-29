// Exact text of stored numbers, and CSV downloads.
// float32: the shortest toPrecision(p), p = 1..9, that reads back (as a 64-bit float rounded to float32) to the same
// value. float16: the shortest p = 1..5 that rounds (64-bit float -> float16, nearest even) to the same 16 bits.
// float64: JavaScript's own shortest round-trip text. NaN: an empty field.
// File names: the parts joined by '_', characters outside [A-Za-z0-9._-] replaced; a name longer than 72 characters
// is cut to 72 and gets '-' and the first 8 hex digits of the sha256 of the whole name, so two long names never give
// the same file name (LOOKUPS-EXPLORER-216).
TM.csv = (function () {
  function f16FromDouble(x) {               // correctly rounded float64 -> float16 bits (as numpy does)
    if (isNaN(x)) return 0x7e00;
    var sign = (x < 0 || (x === 0 && 1 / x < 0)) ? 0x8000 : 0, a = Math.abs(x);
    if (a === 0) return sign;
    if (a >= 65520) return sign | 0x7c00;
    var e = Math.floor(Math.log2(a));
    if (Math.pow(2, e) > a) e--;
    if (Math.pow(2, e + 1) <= a) e++;
    if (e < -14) {                           // subnormal: units of 2^-24
      return sign | rhe(a * 16777216);
    }
    var m = rhe((a / Math.pow(2, e) - 1) * 1024);
    if (m === 1024) { m = 0; e++; }
    if (e > 15) return sign | 0x7c00;
    return sign | ((e + 15) << 10) | m;
  }
  function rhe(v) {                          // round half to even
    var f = Math.floor(v), d = v - f;
    if (d > 0.5) return f + 1;
    if (d < 0.5) return f;
    return f % 2 === 0 ? f : f + 1;
  }
  function f32(x) {
    if (isNaN(x)) return '';
    if (!isFinite(x)) return x > 0 ? 'inf' : '-inf';
    if (x === 0) return 1 / x < 0 ? '-0' : '0';
    for (var p = 1; p <= 9; p++) {
      var s = x.toPrecision(p);
      if (Math.fround(+s) === x) return String(+s);
    }
    return String(x);
  }
  function f16(x, bits) {
    if (isNaN(x)) return '';
    if (!isFinite(x)) return x > 0 ? 'inf' : '-inf';
    if (x === 0) return 1 / x < 0 ? '-0' : '0';
    var want = bits === undefined ? f16FromDouble(x) : bits;
    for (var p = 1; p <= 5; p++) {
      var s = x.toPrecision(p);
      if (f16FromDouble(+s) === want) return String(+s);
    }
    return String(x);
  }
  function num(x, kind) {
    if (x === null || x === undefined) return '';
    if (typeof x === 'boolean') return x ? 'True' : 'False';
    if (typeof x !== 'number') return String(x);
    if (isNaN(x)) return '';
    if (kind === 'f32') return f32(x);
    if (kind === 'f16') return f16(x);
    if (kind === 'int') return String(Math.round(x));
    if (!isFinite(x)) return x > 0 ? 'inf' : '-inf';
    return String(x);
  }
  function field(s) {
    s = s === null || s === undefined ? '' : String(s);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  // header: [names]; n rows; row(i) -> [texts]. Built in blocks of 5,000 rows into a Blob (works from file:// too).
  function blob(header, n, row) {
    var parts = ['\ufeff' + header.map(field).join(',') + '\n'], buf = [];
    for (var i = 0; i < n; i++) {
      buf.push(row(i).map(field).join(','));
      if (buf.length === 5000) { parts.push(buf.join('\n') + '\n'); buf = []; }
    }
    if (buf.length) parts.push(buf.join('\n') + '\n');
    return new Blob(parts, {type: 'text/csv;charset=utf-8'});
  }
  function save(name, b) {
    var url = URL.createObjectURL(b), a = TM.h('a', {href: url, download: name, hidden: true});
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 60000);
    TM.log('download ' + name + ' (' + b.size + ' bytes)');
    TM.lastDownload = {name: name, bytes: b.size};
  }
  function download(name, header, n, row) { save(name, blob(header, n, row)); }
  // sha256 of a string (UTF-8), hex; synchronous (crypto.subtle is asynchronous and absent on some file:// pages)
  var K = [0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1,
    0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d,
    0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
    0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3,
    0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb,
    0xbef9a3f7, 0xc67178f2];
  function sha256(str) {
    var bytes = new TextEncoder().encode(str), l = bytes.length, nb = ((l + 9 + 63) >> 6) << 6;
    var m = new Uint8Array(nb);
    m.set(bytes);
    m[l] = 0x80;
    var bits = l * 8, dv = new DataView(m.buffer);
    dv.setUint32(nb - 4, bits >>> 0);
    dv.setUint32(nb - 8, Math.floor(bits / 4294967296));
    var H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var w = new Uint32Array(64);
    function rotr(x, n) { return (x >>> n) | (x << (32 - n)); }
    for (var off = 0; off < nb; off += 64) {
      for (var t = 0; t < 16; t++) w[t] = dv.getUint32(off + 4 * t);
      for (t = 16; t < 64; t++) {
        var s0 = rotr(w[t - 15], 7) ^ rotr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
        var s1 = rotr(w[t - 2], 17) ^ rotr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
        w[t] = (w[t - 16] + s0 + w[t - 7] + s1) >>> 0;
      }
      var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
      for (t = 0; t < 64; t++) {
        var S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25), ch = (e & f) ^ (~e & g);
        var t1 = (h + S1 + ch + K[t] + w[t]) >>> 0;
        var S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22), mj = (a & b) ^ (a & c) ^ (b & c);
        var t2 = (S0 + mj) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      H[0] = (H[0] + a) >>> 0; H[1] = (H[1] + b) >>> 0; H[2] = (H[2] + c) >>> 0; H[3] = (H[3] + d) >>> 0;
      H[4] = (H[4] + e) >>> 0; H[5] = (H[5] + f) >>> 0; H[6] = (H[6] + g) >>> 0; H[7] = (H[7] + h) >>> 0;
    }
    return H.map(function (x) { return ('00000000' + x.toString(16)).slice(-8); }).join('');
  }
  var NAME_MAX = 72;
  function safe(s) {
    return String(s).replace(/[^A-Za-z0-9._-]+/g, '_').replace(/_+/g, '_').replace(/^_+|_+$/g, '');
  }
  // the CSV file name of a list: <parts>_<run>.csv; cut to 72 characters with -<8 hex of sha256(name)>
  function fname(parts) {
    var name = parts.filter(function (x) { return x !== null && x !== undefined && x !== ''; }).map(safe).join('_') +
      '_' + (TM.data && TM.data.run ? TM.data.run : 'run');
    if (name.length > NAME_MAX) name = name.slice(0, NAME_MAX) + '-' + sha256(name).slice(0, 8);
    return name + '.csv';
  }
  return {f32: f32, f16: f16, num: num, field: field, blob: blob, save: save, download: download, safe: safe,
    fname: fname, f16FromDouble: f16FromDouble, sha256: sha256, NAME_MAX: NAME_MAX};
})();
