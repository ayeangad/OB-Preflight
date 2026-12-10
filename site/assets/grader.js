/* A line-by-line port of the route part of OB-Code-WebSearch judge/checks.py at c44ebea
   (_answer_keys, _key_value, _segments, _same, _part, _expands, _rest_route, _rest_matches),
   in two versions: "original" (as upstream) and "patched" (with OB-Preflight versionfix/fix.patch).
   Field checks (_gives_all) are not ported: the two demo tickets list no fields.
   Checked against the Python code on 9,590 path pairs: 0 differences. */
(function (root) {
  'use strict';
  var LABEL_ALIAS = { sectindex: 'sectionindex' };

  function keyValue(value) {
    // value = re.sub(r"^(datetime|guid)(?=')", '', value.strip(), flags=re.I).strip('\'"')
    value = value.trim().replace(/^(datetime|guid)(?=')/i, '').trim();
    value = value.replace(/^['"]+|['"]+$/g, '');
    // value = re.sub(r'^(\d+)[lL]$', r'\1', value)
    value = value.replace(/^(\d+)[lL]$/, '$1');
    return (!value || value.indexOf('{') !== -1) ? '{}' : value.toLowerCase();
  }

  function answerKeys(inside) {
    var out = inside.split(',').map(function (part) {
      var i = part.indexOf('=');
      var label, value;
      if (i === -1) { label = ''; value = part; } else { label = part.slice(0, i); value = part.slice(i + 1); }
      label = label.trim().toLowerCase();
      return (LABEL_ALIAS[label] || label) + '=' + keyValue(value);
    });
    out.sort(pySort);
    return '(' + out.join(',') + ')';
  }

  // Python sorts str by code point; JS default sort on BMP strings matches that.
  function pySort(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  function segmentsDetailed(path, patched) {
    path = (path || '').split('?')[0].replace(/^https?:\/\/[^/]+/, '').replace(/\/+$/, '');
    var out = [];
    path.split('/').forEach(function (raw) {
      var s = raw.replace(/\(([^)]*)\)/g, function (_, g) { return answerKeys(g); });
      var free = patched ? /^\{[^}]*\}$/.test(s) : /^(?:\{[^}]*\}|v\d+(\.\d+)?)$/.test(s);
      if (s) {
        var tok;
        if (free) tok = '{}';
        else if (patched) tok = s.toLowerCase().replace(/^v\d+(\.\d+)?$/, 'v#');
        else tok = s.toLowerCase();
        out.push({ raw: raw, tok: tok });
      }
    });
    if (out.length && out[0].tok === 'api') out = out.slice(1);
    return out;
  }

  function segments(path, patched) { return segmentsDetailed(path, patched).map(function (x) { return x.tok; }); }

  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\\/-]/g, '\\$&'); }

  function part(segment) {
    return segment.split(/\{[^}]*\}/).map(escapeRe).join('[^/,()]+');
  }

  function fullmatch(reSrc, s) { return new RegExp('^(?:' + reSrc + ')$').test(s); }

  // why one segment pair matches (or not), for the demo
  function segMatch(a, b, patched) {
    if (a === b) return 'equal';
    if (b === '{}') return 'free';
    if (patched && b === 'v#' && a === '{}') return 'version-placeholder';
    if (b.indexOf('{') !== -1 && fullmatch(part(b), a)) return 'partial';
    return null;
  }

  function same(got, want, patched) {
    if (got.length !== want.length) return false;
    for (var i = 0; i < got.length; i++) if (!segMatch(got[i], want[i], patched)) return false;
    return true;
  }

  function expands(address) {
    var m = /[?&]\$expand=([^&]*)/.exec(address);
    if (!m) return [];
    var names = [], depth = 0, cur = '', s = m[1] + ',';
    for (var i = 0; i < s.length; i++) {
      var ch = s[i];
      depth += (ch === '(' ? 1 : 0) - (ch === ')' ? 1 : 0);
      if (ch === ',' && depth === 0) { names.push(cur.split(/[(/]/)[0].trim()); cur = ''; }
      else cur += ch;
    }
    return names.filter(Boolean);
  }

  function restRoute(call, right, patched) {
    var got = segments(call.path || '', patched), want = segments(right.address, patched);
    if (right.match === 'prefix') got = got.slice(0, want.length);
    return (call.method || '').toUpperCase() === right.method.toUpperCase() && same(got, want, patched);
  }

  function restMatchesNoFields(call, right, patched) {
    if (!restRoute(call, right, patched)) return false;
    var query = String(call.path) + '&' + (call.fields || []).map(String).join('&');
    var need = (right.require_query ? [right.require_query] : []).concat(expands(right.address));
    return need.every(function (n) {
      return new RegExp('(?:^|[?&\\s])\\$?expand=[^&\\s]*\\b' + escapeRe(n) + '\\b', 'i').test(query);
    });
  }

  root.OBGrader = {
    segments: segments, segmentsDetailed: segmentsDetailed, same: same, segMatch: segMatch,
    restRoute: restRoute, restMatchesNoFields: restMatchesNoFields, expands: expands
  };
  if (typeof module !== 'undefined') module.exports = root.OBGrader;
})(typeof window !== 'undefined' ? window : globalThis);
