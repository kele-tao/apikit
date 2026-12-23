"""Browser console served by the mock server at ``/__apikit``.

The console is a single HTML page with inline CSS and JavaScript plus a JSON
manifest built from the spec. It talks to the same mock server the client
teams use, so "Send request" exercises the real routing, coercion, validation
and error injection instead of a simulation of it.
"""

from __future__ import annotations

import json
from typing import Any

from .generate import GenerationError, generate_example, request_body_example
from .loader import Spec

CONSOLE_PATH = "/__apikit"
MANIFEST_PATH = "/__apikit/manifest.json"
_RESERVED = (CONSOLE_PATH, CONSOLE_PATH + "/", MANIFEST_PATH)


def is_console_path(path: str) -> bool:
    """True when *path* belongs to the console and must not hit the spec router."""
    return path in _RESERVED


def _type_label(schema: dict[str, Any]) -> str:
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = "|".join(str(item) for item in kind)
    label = str(kind or "string")
    fmt = schema.get("format")
    if isinstance(fmt, str) and fmt:
        label += " (" + fmt + ")"
    return label


def _example_text(schema: dict[str, Any], name: str) -> str:
    try:
        value = generate_example(schema, seed=0, name="param/" + name)
    except GenerationError:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if value is None:
        return ""
    return str(value)


def _parameter_rows(operation: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for parameter in operation.get("parameters") or []:
        if not isinstance(parameter, dict):
            continue
        where = parameter.get("in")
        if where not in ("path", "query", "header"):
            continue
        name = str(parameter.get("name") or "")
        if not name:
            continue
        schema = parameter.get("schema")
        if not isinstance(schema, dict):
            schema = {}
        enum = schema.get("enum")
        rows.append(
            {
                "name": name,
                "in": where,
                "required": bool(parameter.get("required")) or where == "path",
                "type": _type_label(schema),
                "example": _example_text(schema, name),
                "enum": [str(item) for item in enum][:12] if isinstance(enum, list) else [],
                "description": str(parameter.get("description") or "").strip(),
            }
        )
    return rows


def build_manifest(spec: Spec, server: dict[str, Any] | None = None) -> dict[str, Any]:
    """Describe every operation of *spec* for the browser console."""
    info = spec.document.get("info")
    if not isinstance(info, dict):
        info = {}
    operations: list[dict[str, Any]] = []
    for path, method, operation in spec.operations():
        tags = operation.get("tags")
        tag_names = [str(tag) for tag in tags] if isinstance(tags, list) and tags else ["default"]
        body = request_body_example(operation)
        operations.append(
            {
                "key": method.upper() + " " + path,
                "method": method.upper(),
                "path": path,
                "operationId": str(operation.get("operationId") or ""),
                "summary": str(operation.get("summary") or "").strip(),
                "description": str(operation.get("description") or "").strip(),
                "tags": tag_names,
                "parameters": _parameter_rows(operation),
                "hasBody": "requestBody" in operation,
                "bodyExample": "" if body is None else json.dumps(body, indent=2,
                                                                   ensure_ascii=False),
            }
        )
    return {
        "generator": "apikit",
        "title": str(info.get("title") or "API"),
        "version": str(info.get("version") or ""),
        "openapi": str(spec.document.get("openapi") or ""),
        "server": dict(server or {}),
        "operations": operations,
    }


def render_console_html(spec_path: str = "") -> str:
    """Return the console page. All data is fetched from the manifest endpoint."""
    source = ""
    if spec_path:
        source = '<span class="src">' + _escape(spec_path) + "</span>"
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>apikit mock console</title>\n"
        "<style>\n" + _CSS + "\n</style>\n</head>\n<body>\n"
        '<header class="top">\n'
        '  <div class="brand"><span class="mark">api</span><span class="name">apikit</span>'
        '<span class="tag">mock console</span>' + source + "</div>\n"
        '  <div class="spec"><span id="spec-title">loading spec...</span>'
        '<span class="ver" id="spec-version"></span></div>\n'
        '  <div class="flags" id="flags"></div>\n'
        "</header>\n"
        '<div class="layout">\n'
        '  <aside class="side">\n'
        '    <label class="search"><input id="op-search" type="search" '
        'placeholder="Filter operations" autocomplete="off" spellcheck="false"></label>\n'
        '    <nav id="op-list" class="op-list"></nav>\n'
        '    <p class="side-foot" id="op-count"></p>\n'
        "  </aside>\n"
        '  <main class="main">\n'
        '    <div id="placeholder" class="placeholder">Loading the console...</div>\n'
        '    <div id="op" hidden>\n'
        '      <section class="op-head">\n'
        '        <div class="op-line"><span class="method" id="op-method"></span>'
        '<span class="op-path" id="op-path"></span></div>\n'
        '        <p class="op-summary" id="op-summary"></p>\n'
        '        <p class="op-desc" id="op-desc"></p>\n'
        '        <div class="op-meta" id="op-meta"></div>\n'
        "      </section>\n"
        '      <section class="card">\n'
        '        <div class="card-head"><h3>Request</h3><span class="card-note" '
        'id="op-id"></span></div>\n'
        '        <div id="params"></div>\n'
        '        <div id="body-block" hidden>\n'
        '          <label class="field-label" for="body">JSON body</label>\n'
        '          <textarea id="body" spellcheck="false" autocomplete="off"></textarea>\n'
        "        </div>\n"
        '        <div class="actions">\n'
        '          <button id="send" class="btn primary" type="button">Send request</button>\n'
        '          <button id="copy-curl" class="btn" type="button">Copy as curl</button>\n'
        '          <button id="reset" class="btn ghost" type="button">Reset</button>\n'
        '          <span class="hint" id="hint"></span>\n'
        "        </div>\n"
        "      </section>\n"
        '      <section class="card">\n'
        '        <div class="card-head"><h3>Response</h3><span class="card-note" '
        'id="resp-note"></span></div>\n'
        '        <div id="resp-empty" class="resp-empty">Press <b>Send request</b> to call '
        "this operation on the mock server.</div>\n"
        '        <div id="resp" hidden>\n'
        '          <div class="resp-line"><span class="status" id="resp-status"></span>'
        '<span class="resp-meta" id="resp-meta"></span></div>\n'
        '          <pre class="body" id="resp-body"></pre>\n'
        '          <details class="hdrs"><summary>Response headers</summary>'
        '<pre id="resp-headers"></pre></details>\n'
        "        </div>\n"
        "      </section>\n"
        "    </div>\n"
        "  </main>\n"
        "</div>\n<script>\n" + _JS + "\n</script>\n</body>\n</html>\n"
    )


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;")
    )


_CSS = """
*{box-sizing:border-box}
:root{
  --bg:#080c14;--panel:#0f172a;--panel-2:#131c31;--border:#1e293b;--border-soft:#16203a;
  --text:#e5e7eb;--muted:#8b9bb4;--faint:#64748b;--accent:#22d3ee;
  --red:#ff6b6b;--amber:#fbbf24;--blue:#60a5fa;--green:#4ade80;--purple:#c084fc;
  --mono:ui-monospace,SFMono-Regular,Consolas,"Cascadia Mono",monospace;
  --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--text);font-family:var(--sans);font-size:14px}
.top{display:flex;align-items:center;gap:22px;height:56px;padding:0 22px;
  background:rgba(15,23,42,.86);border-bottom:1px solid var(--border);position:sticky;top:0;
  z-index:5;backdrop-filter:blur(8px)}
.brand{display:flex;align-items:center;gap:9px;flex:none}
.mark{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:8px;
  background:linear-gradient(135deg,#22d3ee,#3b82f6);color:#06121f;font:800 11px/1 var(--mono)}
.name{font:700 15.5px/1 var(--mono);letter-spacing:.02em}
.tag{color:var(--muted);font-size:12.5px;padding-left:10px;border-left:1px solid var(--border)}
.src{color:var(--faint);font:12px/1 var(--mono);padding-left:10px;
  border-left:1px solid var(--border)}
.spec{display:flex;align-items:center;gap:9px;margin-left:auto;min-width:0}
#spec-title{font-weight:600;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  max-width:360px}
.ver{font:600 11.5px/1 var(--mono);color:var(--accent);background:rgba(34,211,238,.12);
  border:1px solid rgba(34,211,238,.3);border-radius:999px;padding:4px 9px}
.flags{display:flex;gap:7px;flex:none}
.flag{font:600 11px/1 var(--mono);color:var(--muted);background:var(--panel-2);
  border:1px solid var(--border);border-radius:999px;padding:5px 9px}
.flag.on{color:var(--green);border-color:rgba(74,222,128,.35);background:rgba(74,222,128,.08)}
.layout{display:grid;grid-template-columns:318px minmax(0,1fr);height:calc(100vh - 56px)}
.side{border-right:1px solid var(--border);background:rgba(15,23,42,.55);display:flex;
  flex-direction:column;min-height:0}
.search{display:block;padding:12px 14px 6px}
.search input{width:100%;background:var(--panel);border:1px solid var(--border);border-radius:9px;
  color:var(--text);font:13px/1.4 var(--sans);padding:8px 11px;outline:0}
.search input:focus{border-color:var(--accent)}
.op-list{flex:1;overflow-y:auto;padding:6px 10px 14px}
.tag-name{color:var(--faint);font:700 10.5px/1 var(--mono);letter-spacing:.1em;
  text-transform:uppercase;padding:12px 6px 6px}
.op-item{display:flex;flex-direction:column;gap:4px;width:100%;text-align:left;cursor:pointer;
  background:transparent;border:1px solid transparent;border-radius:9px;padding:8px 9px;
  color:var(--text)}
.op-item:hover{background:var(--panel)}
.op-item.active{background:var(--panel-2);border-color:var(--accent)}
.op-item-top{display:flex;align-items:center;gap:8px;min-width:0}
.op-item-path{font:12.5px/1.3 var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.op-item-sum{color:var(--muted);font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.method{display:inline-block;font:700 10.5px/1 var(--mono);letter-spacing:.04em;padding:4px 6px;
  border-radius:5px;min-width:52px;text-align:center;flex:none}
.m-get{color:#7dd3fc;background:rgba(56,189,248,.14)}
.m-post{color:#86efac;background:rgba(74,222,128,.14)}
.m-put{color:#fde68a;background:rgba(251,191,36,.14)}
.m-patch{color:#d8b4fe;background:rgba(192,132,252,.14)}
.m-delete{color:#ff9b9b;background:rgba(255,107,107,.14)}
.m-head,.m-options{color:var(--muted);background:rgba(139,155,180,.14)}
.side-foot{margin:0;padding:9px 16px;border-top:1px solid var(--border);color:var(--faint);
  font-size:11.5px}
.main{overflow-y:auto;padding:24px 28px 48px}
.placeholder{color:var(--muted);padding:40px 4px}
.op-head{padding-bottom:16px;border-bottom:1px solid var(--border);margin-bottom:18px}
.op-line{display:flex;align-items:center;gap:11px;flex-wrap:wrap}
.op-path{font:700 20px/1.3 var(--mono);letter-spacing:-.01em}
.op-summary{margin:9px 0 0;font-size:15px;color:var(--text)}
.op-desc{margin:6px 0 0;font-size:13.5px;color:var(--muted);line-height:1.55;white-space:pre-wrap}
.op-meta{display:flex;gap:8px;margin-top:11px;flex-wrap:wrap}
.op-meta .flag{font-weight:500}
.card{background:var(--panel);border:1px solid var(--border);border-radius:13px;
  padding:16px 18px 18px;margin-bottom:16px}
.card-head{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:12px}
.card h3{margin:0;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);
  font-family:var(--mono)}
.card-note{font:12px/1 var(--mono);color:var(--faint)}
.param{display:grid;grid-template-columns:190px minmax(0,1fr);gap:12px;align-items:center;
  padding:7px 0;border-bottom:1px solid var(--border-soft)}
.param:last-child{border-bottom:0}
.p-meta{display:flex;align-items:center;gap:7px;flex-wrap:wrap;min-width:0}
.p-name{font:600 13px/1.2 var(--mono);color:var(--text)}
.p-in{font:600 10px/1 var(--mono);color:var(--muted);border:1px solid var(--border);
  border-radius:4px;padding:3px 5px;text-transform:uppercase;letter-spacing:.05em}
.p-type{font:11.5px/1 var(--mono);color:var(--accent)}
.p-req{font:600 10px/1 var(--mono);color:var(--red);text-transform:uppercase}
.p-input,textarea#body{width:100%;background:var(--panel-2);border:1px solid var(--border);
  border-radius:8px;color:var(--text);font:12.5px/1.5 var(--mono);padding:8px 10px;outline:0}
.p-input:focus,textarea#body:focus{border-color:var(--accent)}
textarea#body{min-height:118px;resize:vertical;white-space:pre;overflow-x:auto}
.field-label{display:block;margin:14px 0 7px;color:var(--muted);font-size:12px}
.none-note{margin:0;color:var(--faint);font-size:13px}
.actions{display:flex;align-items:center;gap:10px;margin-top:16px;flex-wrap:wrap}
.btn{background:var(--panel-2);color:var(--text);border:1px solid var(--border);border-radius:9px;
  padding:9px 15px;font:600 13px/1 var(--sans);cursor:pointer}
.btn:hover{border-color:var(--accent)}
.btn.primary{background:linear-gradient(135deg,#22d3ee,#3b82f6);border-color:transparent;color:#06121f}
.btn.primary:hover{filter:brightness(1.07)}
.btn.primary[disabled]{opacity:.6;cursor:progress}
.btn.ghost{background:transparent;color:var(--muted)}
.hint{color:var(--faint);font-size:12px;margin-left:auto}
.resp-empty{color:var(--muted);font-size:13.5px;padding:8px 0 4px}
.resp-line{display:flex;align-items:center;gap:12px;margin-bottom:11px;flex-wrap:wrap}
.status{font:700 12px/1 var(--mono);padding:6px 10px;border-radius:7px}
.st-2{color:#06121f;background:var(--green)}
.st-3{color:#06121f;background:var(--accent)}
.st-4{color:#06121f;background:var(--amber)}
.st-5{color:#fff;background:var(--red)}
.st-0{color:var(--text);background:var(--panel-2)}
.resp-meta{color:var(--muted);font:12px/1 var(--mono)}
pre.body{margin:0;background:#060a12;border:1px solid var(--border);border-radius:10px;
  padding:14px 16px;font:12.5px/1.6 var(--mono);color:#d1d5db;overflow-x:auto;white-space:pre;
  max-height:420px}
.j-key{color:#7dd3fc}.j-str{color:#86efac}.j-num{color:#fde68a}.j-bool{color:#c084fc}.j-null{color:#94a3b8}
.hdrs{margin-top:12px}
.hdrs summary{cursor:pointer;color:var(--muted);font-size:12.5px}
.hdrs pre{margin:9px 0 0;background:var(--panel-2);border:1px solid var(--border);border-radius:9px;
  padding:11px 13px;font:12px/1.55 var(--mono);color:var(--muted);overflow-x:auto}
@media (max-width:900px){.layout{grid-template-columns:1fr;height:auto}.side{border-right:0;
  border-bottom:1px solid var(--border);max-height:260px}.main{padding:18px}}
"""

_JS = """
(function(){
  var manifestPath = '__MANIFEST_PATH__';
  var listEl = document.getElementById('op-list');
  var countEl = document.getElementById('op-count');
  var searchEl = document.getElementById('op-search');
  var placeholder = document.getElementById('placeholder');
  var opEl = document.getElementById('op');
  var state = { manifest: null, current: null, fields: {}, query: '' };

  function esc(value){
    return String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function methodClass(method){ return 'm-' + method.toLowerCase(); }

  function load(){
    fetch(manifestPath, {cache: 'no-store'}).then(function(response){
      if (!response.ok) { throw new Error('manifest returned ' + response.status); }
      return response.json();
    }).then(function(manifest){
      state.manifest = manifest;
      document.getElementById('spec-title').textContent = manifest.title;
      document.getElementById('spec-version').textContent = manifest.version || manifest.openapi;
      renderFlags(manifest.server);
      renderList();
      if (manifest.operations.length) { select(manifest.operations[0].key); }
      placeholder.hidden = true;
      placeholder.textContent = '';
    }).catch(function(error){
      placeholder.textContent = 'Cannot load the console manifest: ' + error.message;
    });
  }

  function renderFlags(server){
    var el = document.getElementById('flags');
    var parts = [];
    var seed = server.seed === undefined ? 0 : server.seed;
    parts.push('<span class="flag">seed ' + esc(seed) + '</span>');
    if (server.stateful) { parts.push('<span class="flag on">stateful</span>'); }
    if (server.cors) { parts.push('<span class="flag on">cors</span>'); }
    if (server.latency_ms) {
      parts.push('<span class="flag on">latency ' + esc(server.latency_ms) + 'ms</span>');
    }
    if (server.error_rate) {
      parts.push('<span class="flag on">error rate ' + esc(server.error_rate) + '</span>');
    }
    el.innerHTML = parts.join('');
  }

  function matches(op){
    if (!state.query) { return true; }
    var blob = (op.method + ' ' + op.path + ' ' + op.operationId + ' ' + op.summary).toLowerCase();
    return blob.indexOf(state.query) !== -1;
  }

  function renderList(){
    var ops = state.manifest.operations.filter(matches);
    var groups = {};
    var order = [];
    ops.forEach(function(op){
      op.tags.forEach(function(tag){
        if (!groups[tag]) { groups[tag] = []; order.push(tag); }
        groups[tag].push(op);
      });
    });
    var html = '';
    order.forEach(function(tag){
      html += '<div class="tag-name">' + esc(tag) + '</div>';
      groups[tag].forEach(function(op){
        var active = state.current && state.current.key === op.key ? ' active' : '';
        html += '<button type="button" class="op-item' + active + '" data-key="'
          + esc(op.key) + '">'
          + '<span class="op-item-top"><span class="method ' + methodClass(op.method) + '">'
          + esc(op.method) + '</span><span class="op-item-path">' + esc(op.path) + '</span></span>'
          + (op.summary ? '<span class="op-item-sum">' + esc(op.summary) + '</span>' : '')
          + '</button>';
      });
    });
    listEl.innerHTML = html
      || '<p class="none-note" style="padding:12px 6px">No operation matches.</p>';
    Array.prototype.slice.call(listEl.querySelectorAll('.op-item')).forEach(function(item){
      item.addEventListener('click', function(){ select(item.getAttribute('data-key')); });
    });
    countEl.textContent = ops.length + ' of ' + state.manifest.operations.length + ' operations';
  }

  function findOperation(key){
    return state.manifest.operations.filter(function(op){ return op.key === key; })[0];
  }

  function select(key){
    var op = findOperation(key);
    if (!op) { return; }
    state.current = op;
    state.fields = {};
    opEl.hidden = false;
    document.getElementById('op-method').className = 'method ' + methodClass(op.method);
    document.getElementById('op-method').textContent = op.method;
    document.getElementById('op-path').textContent = op.path;
    document.getElementById('op-summary').textContent = op.summary || op.operationId || '';
    document.getElementById('op-desc').textContent = op.description || '';
    document.getElementById('op-summary').hidden = !(op.summary || op.operationId);
    document.getElementById('op-desc').hidden = !op.description;
    document.getElementById('op-id').textContent = op.operationId || '';
    var meta = [];
    meta.push('<span class="flag">' + op.parameters.length + ' parameter(s)</span>');
    if (op.hasBody) { meta.push('<span class="flag">json body</span>'); }
    meta.push('<span class="flag">tags: ' + esc(op.tags.join(', ')) + '</span>');
    document.getElementById('op-meta').innerHTML = meta.join('');
    renderParams(op);
    var bodyBlock = document.getElementById('body-block');
    bodyBlock.hidden = !op.hasBody;
    document.getElementById('body').value = op.bodyExample || '';
    document.getElementById('resp').hidden = true;
    document.getElementById('resp-empty').hidden = false;
    document.getElementById('resp-note').textContent = '';
    document.getElementById('hint').textContent = '';
    renderList();
  }

  function renderParams(op){
    var host = document.getElementById('params');
    if (!op.parameters.length) {
      host.innerHTML = '<p class="none-note">This operation takes no path, query or header '
        + 'parameters.</p>';
      return;
    }
    host.innerHTML = op.parameters.map(function(param){
      var key = param.in + ':' + param.name;
      var hint = param.description || (param.enum.length ? 'one of: ' + param.enum.join(', ') : '');
      return '<div class="param" title="' + esc(hint) + '">'
        + '<div class="p-meta"><span class="p-name">' + esc(param.name) + '</span>'
        + '<span class="p-in">' + esc(param.in) + '</span>'
        + '<span class="p-type">' + esc(param.type) + '</span>'
        + (param.required ? '<span class="p-req">required</span>' : '')
        + '</div>'
        + '<input class="p-input" data-key="' + esc(key) + '" value="' + esc(param.example)
        + '" spellcheck="false" autocomplete="off"></div>';
    }).join('');
    Array.prototype.slice.call(host.querySelectorAll('.p-input')).forEach(function(input){
      state.fields[input.getAttribute('data-key')] = input;
    });
  }

  function fieldValue(inKind, name){
    var input = state.fields[inKind + ':' + name];
    return input ? input.value.trim() : '';
  }

  function buildRequest(op){
    var path = op.path;
    var query = [];
    var headers = {};
    op.parameters.forEach(function(param){
      var value = fieldValue(param.in, param.name);
      if (param.in === 'path') {
        path = path.split('{' + param.name + '}').join(encodeURIComponent(value));
      } else if (param.in === 'query') {
        if (value !== '') {
          query.push(encodeURIComponent(param.name) + '=' + encodeURIComponent(value));
        }
      } else if (param.in === 'header') {
        if (value !== '') { headers[param.name] = value; }
      }
    });
    var url = window.location.origin + path + (query.length ? '?' + query.join('&') : '');
    var body = null;
    if (op.hasBody && op.method !== 'GET' && op.method !== 'HEAD') {
      var raw = document.getElementById('body').value.trim();
      if (raw !== '') { body = raw; headers['Content-Type'] = 'application/json'; }
    }
    return { url: url, method: op.method, headers: headers, body: body };
  }

  function curlText(op, request){
    var parts = ['curl -sS -X ' + request.method + " '" + request.url + "'"];
    Object.keys(request.headers).forEach(function(name){
      parts.push("-H '" + name + ': ' + request.headers[name] + "'");
    });
    if (request.body !== null) {
      parts.push("-d '" + request.body.replace(/'/g, "'\\\\''") + "'");
    }
    return parts.join(' ');
  }

  function copyText(text, button){
    var label = button.textContent;
    var done = function(){
      button.textContent = 'Copied';
      window.setTimeout(function(){ button.textContent = label; }, 1200);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function(){ fallback(text, done); });
    } else {
      fallback(text, done);
    }
  }
  function fallback(text, done){
    var area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    try { document.execCommand('copy'); done(); } catch (err) { /* clipboard blocked */ }
    document.body.removeChild(area);
  }

  function highlightJson(text){
    var re = /("(?:\\\\.|[^"\\\\])*")(\\s*:)?|\\b(true|false|null)\\b|(-?\\d+(?:\\.\\d+)?)/g;
    var out = '';
    var last = 0;
    var match = re.exec(text);
    while (match !== null) {
      out += esc(text.slice(last, match.index));
      if (match[1]) {
        out += '<span class="' + (match[2] ? 'j-key' : 'j-str') + '">' + esc(match[1]) + '</span>';
        if (match[2]) { out += esc(match[2]); }
      } else if (match[3]) {
        var kind = match[3] === 'null' ? 'j-null' : 'j-bool';
        out += '<span class="' + kind + '">' + esc(match[3]) + '</span>';
      } else if (match[4]) {
        out += '<span class="j-num">' + esc(match[4]) + '</span>';
      }
      last = re.lastIndex;
      match = re.exec(text);
    }
    out += esc(text.slice(last));
    return out;
  }

  function prettyBody(text){
    try { return JSON.stringify(JSON.parse(text), null, 2); } catch (err) { return text; }
  }

  function showResponse(status, statusText, headers, text, ms){
    var pill = document.getElementById('resp-status');
    var cls = status >= 500 ? 'st-5' : status >= 400 ? 'st-4' : status >= 300 ? 'st-3'
      : status >= 200 ? 'st-2' : 'st-0';
    pill.className = 'status ' + cls;
    pill.textContent = status + ' ' + (statusText || '');
    var size = text.length + ' B';
    var ctype = headers['content-type'] || 'unknown content type';
    document.getElementById('resp-meta').textContent = ms + ' ms  |  ' + size + '  |  ' + ctype;
    var pretty = prettyBody(text);
    document.getElementById('resp-body').innerHTML = highlightJson(pretty);
    var lines = [];
    Object.keys(headers).sort().forEach(function(name){
      lines.push(name + ': ' + headers[name]);
    });
    document.getElementById('resp-headers').textContent = lines.join('\\n');
    document.getElementById('resp').hidden = false;
    document.getElementById('resp-empty').hidden = true;
    document.getElementById('resp-note').textContent = 'from ' + window.location.host;
  }

  function send(){
    var op = state.current;
    if (!op) { return; }
    var request = buildRequest(op);
    var button = document.getElementById('send');
    button.disabled = true;
    button.textContent = 'Sending...';
    document.getElementById('hint').textContent = '';
    var started = performance.now();
    var headers = {};
    Object.keys(request.headers).forEach(function(name){
      if (name.toLowerCase() !== 'content-type') { headers[name] = request.headers[name]; }
    });
    var options = { method: request.method, headers: headers, cache: 'no-store' };
    if (request.body !== null) {
      headers['Content-Type'] = request.headers['Content-Type'];
      options.body = request.body;
    }
    fetch(request.url, options).then(function(response){
      return response.text().then(function(text){
        var collected = {};
        response.headers.forEach(function(value, name){ collected[name] = value; });
        showResponse(response.status, response.statusText, collected, text,
          Math.round(performance.now() - started));
      });
    }).catch(function(error){
      document.getElementById('hint').textContent = 'Request failed: ' + error.message;
    }).then(function(){
      button.disabled = false;
      button.textContent = 'Send request';
    });
  }

  document.getElementById('send').addEventListener('click', send);
  document.getElementById('copy-curl').addEventListener('click', function(){
    if (!state.current) { return; }
    copyText(curlText(state.current, buildRequest(state.current)), this);
  });
  document.getElementById('reset').addEventListener('click', function(){
    if (state.current) { select(state.current.key); }
  });
  searchEl.addEventListener('input', function(){
    state.query = searchEl.value.trim().toLowerCase();
    renderList();
  });
  window.addEventListener('keydown', function(event){
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') { send(); }
  });
  load();
})();
""".replace("__MANIFEST_PATH__", MANIFEST_PATH)
