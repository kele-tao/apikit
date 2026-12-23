"""Self-contained HTML report for an OpenAPI compatibility diff.

The report is a single HTML document with inline CSS and JavaScript: no external
fonts, scripts or stylesheets. That keeps it usable as a CI build artifact, as a
file opened from disk, or as a table of contents a reviewer can filter.
"""

from __future__ import annotations

import html
from typing import Any

from .diff import DiffResult, Finding

SEVERITIES = ("breaking", "warning", "info")
_SEVERITY_LABEL = {"breaking": "BREAKING", "warning": "WARNING", "info": "INFO"}
_SEVERITY_TITLE = {
    "breaking": "Breaking changes stop existing clients from working",
    "warning": "Warnings change behaviour that clients may depend on",
    "info": "Informational changes are additive or cosmetic",
}


def _e(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _finding_card(item: Finding) -> str:
    pointer = _e(item.location)
    search_blob = " ".join(
        [item.code, item.severity, item.message, item.fix, item.location, *item.locations]
    ).lower()
    parts: list[str] = [
        '<article class="finding" data-severity="' + _e(item.severity) + '"',
        ' data-text="' + _e(search_blob) + '">',
        '<div class="finding-head">',
        '<span class="badge badge-' + _e(item.severity) + '">'
        + _e(_SEVERITY_LABEL.get(item.severity, item.severity)) + "</span>",
        '<span class="code">' + _e(item.code) + "</span>",
        '<h3 class="finding-title">' + _e(item.message) + "</h3>",
        "</div>",
        '<div class="pointer-row">',
        '<code class="pointer" title="' + pointer + '">' + pointer + "</code>",
        '<button class="copy" type="button" data-copy="' + pointer + '">Copy pointer</button>',
        "</div>",
        '<p class="fix"><span class="fix-label">Fix</span>' + _e(item.fix) + "</p>",
    ]
    locations = item.locations or (item.location,)
    if len(locations) > 1:
        parts.append(
            '<details class="more"><summary>' + str(len(locations))
            + ' affected locations</summary><ul>'
        )
        for location in locations:
            parts.append("<li><code>" + _e(location) + "</code></li>")
        parts.append("</ul></details>")
    elif item.operation:
        parts.append('<p class="operation">operation ' + _e(item.operation) + "</p>")
    parts.append("</article>")
    return "".join(parts)


def _rule_table(result: DiffResult) -> str:
    """One row per rule code: how many findings and how many locations it covers."""
    grouped: dict[str, list[Finding]] = {}
    for item in result.findings:
        grouped.setdefault(item.code, []).append(item)
    order = {"breaking": 0, "warning": 1, "info": 2}
    rows = sorted(
        grouped.items(),
        key=lambda pair: (order.get(pair[1][0].severity, 3), -sum(f.occurrences for f in pair[1]),
                          pair[0]),
    )
    body: list[str] = []
    for code, items in rows:
        first = items[0]
        locations = sum(item.occurrences for item in items)
        body.append(
            "<tr>"
            '<td><span class="dot dot-' + _e(first.severity) + '"></span>'
            + _e(_SEVERITY_LABEL.get(first.severity, first.severity)) + "</td>"
            "<td><code>" + _e(code) + "</code></td>"
            '<td class="num">' + str(len(items)) + "</td>"
            '<td class="num">' + str(locations) + "</td>"
            "<td>" + _e(first.message) + "</td>"
            "</tr>"
        )
    if not body:
        return ""
    return (
        '<section class="panel">'
        "<h2>Findings by rule</h2>"
        '<table class="rules"><thead><tr><th>Severity</th><th>Rule</th>'
        '<th class="num">Findings</th><th class="num">Locations</th><th>Example message</th>'
        "</tr></thead><tbody>" + "".join(body) + "</tbody></table></section>"
    )


def _verdict(result: DiffResult) -> tuple[str, str]:
    """Return the (headline, sub-line) pair shown in the verdict banner."""
    bump = result.suggested_bump
    if bump == "major":
        return (
            "MAJOR release required",
            str(len(result.breaking))
            + " breaking change(s) would stop existing clients from working.",
        )
    if bump == "minor":
        return (
            "MINOR release suggested",
            str(len(result.warnings))
            + " warning(s) change behaviour clients may rely on; no breaking change found.",
        )
    if bump == "patch":
        return ("PATCH release suggested", "Only additive or informational changes were found.")
    return (
        "No compatibility findings",
        "The two specs are compatible: the change is additive-safe.",
    )


def _stat(label: str, value: str, tone: str = "") -> str:
    klass = "stat" + (" stat-" + tone if tone else "")
    return (
        '<div class="' + klass + '"><div class="stat-value">' + _e(value)
        + '</div><div class="stat-label">' + _e(label) + "</div></div>"
    )


def render_diff_html(result: DiffResult, old_name: str = "", new_name: str = "") -> str:
    """Render *result* as one standalone HTML document."""
    old_version = result.old_api_version or "?"
    new_version = result.new_api_version or "?"
    bump = result.suggested_bump
    headline, subline = _verdict(result)
    tone = {"major": "breaking", "minor": "warning", "patch": "info"}.get(bump, "ok")

    counts = {
        "breaking": len(result.breaking),
        "warning": len(result.warnings),
        "info": len(result.info),
    }

    cards: list[str] = []
    for severity in SEVERITIES:
        group = [item for item in result.findings if item.severity == severity]
        if not group:
            continue
        cards.append(
            '<section class="group" data-group="' + severity + '">'
            '<h2 class="group-title"><span class="dot dot-' + severity + '"></span>'
            + _e(_SEVERITY_LABEL[severity])
            + ' <span class="group-count">' + str(len(group)) + "</span>"
            + '<span class="group-note">' + _e(_SEVERITY_TITLE[severity]) + "</span></h2>"
        )
        cards.extend(_finding_card(item) for item in group)
        cards.append("</section>")

    if not cards:
        cards.append(
            '<section class="empty"><h2>No compatibility findings</h2>'
            "<p>The change is additive-safe: nothing in the candidate spec breaks a client "
            "that was built against the baseline.</p></section>"
        )

    chips = ['<button class="chip active" type="button" data-filter="all">All '
             '<span class="chip-count">' + str(len(result.findings)) + "</span></button>"]
    for severity in SEVERITIES:
        chips.append(
            '<button class="chip" type="button" data-filter="' + severity + '">'
            + _e(_SEVERITY_LABEL[severity].title()) + ' <span class="chip-count">'
            + str(counts[severity]) + "</span></button>"
        )

    source = ""
    if old_name or new_name:
        source = (
            '<p class="source"><code>' + _e(old_name or "old spec") + "</code>"
            '<span class="arrow">&rarr;</span>'
            "<code>" + _e(new_name or "new spec") + "</code></p>"
        )

    stats = "".join(
        [
            _stat("operations before", str(result.old_operations)),
            _stat("operations after", str(result.new_operations)),
            _stat("breaking", str(counts["breaking"]), "breaking" if counts["breaking"] else ""),
            _stat("warning", str(counts["warning"]), "warning" if counts["warning"] else ""),
            _stat("info", str(counts["info"]), "info" if counts["info"] else ""),
        ]
    )

    body = [
        "<!doctype html>\n",
        '<html lang="en" data-theme="dark">\n<head>\n<meta charset="utf-8">\n',
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        "<title>apikit compatibility report</title>\n",
        "<style>\n" + _CSS + "\n</style>\n</head>\n<body>\n",
        '<main class="page">\n',
        '<header class="masthead">\n',
        '<div class="brand"><span class="mark">api</span><span class="name">apikit</span>'
        '<span class="tag">compatibility report</span></div>\n',
        '<button class="theme" id="theme-toggle" type="button" aria-label="Toggle colour theme">'
        "Light theme</button>\n",
        "</header>\n",
        '<section class="hero hero-' + tone + '">\n',
        '<div class="hero-main">\n',
        '<p class="hero-kicker">' + _e(old_version) + ' <span class="arrow">&rarr;</span> '
        + _e(new_version) + "</p>\n",
        "<h1>" + _e(headline) + "</h1>\n",
        '<p class="hero-sub">' + _e(subline) + "</p>\n",
        source + "\n",
        "</div>\n",
        '<div class="hero-bump"><span class="bump-label">suggested version</span>'
        '<span class="bump-value">' + _e(result.suggested_version) + "</span>"
        '<span class="bump-note">' + _e(bump) + " bump</span></div>\n",
        "</section>\n",
        '<section class="stats">' + stats + "</section>\n",
        '<section class="toolbar">\n<div class="chips">' + "".join(chips) + "</div>\n",
        '<label class="search"><span class="search-label">Filter</span>'
        '<input id="search" type="search" placeholder="rule, pointer, message..." '
        'autocomplete="off" spellcheck="false"></label>\n',
        "</section>\n",
        '<div id="findings">\n' + "\n".join(cards) + "\n</div>\n",
        '<p class="no-match" id="no-match" hidden>No finding matches the current filter.</p>\n',
        _rule_table(result) + "\n",
        '<footer class="foot">Generated by <code>apikit diff --format html</code>'
        " - one self-contained file, no external resources.</footer>\n",
        "</main>\n<script>\n" + _JS + "\n</script>\n</body>\n</html>\n",
    ]
    return "".join(body)


_CSS = """
*{box-sizing:border-box}
:root{
  --bg:#080c14;--panel:#0f172a;--panel-2:#131c31;--border:#1e293b;--border-soft:#16203a;
  --text:#e5e7eb;--muted:#8b9bb4;--faint:#64748b;
  --red:#ff6b6b;--red-bg:rgba(255,107,107,.12);--amber:#fbbf24;--amber-bg:rgba(251,191,36,.12);
  --blue:#60a5fa;--blue-bg:rgba(96,165,250,.12);--green:#4ade80;--green-bg:rgba(74,222,128,.12);
  --accent:#22d3ee;
  --mono:ui-monospace,SFMono-Regular,Consolas,"Cascadia Mono",monospace;
  --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
}
html[data-theme="light"]{
  --bg:#f4f6fb;--panel:#ffffff;--panel-2:#f1f5f9;--border:#dbe3ef;--border-soft:#e8eef7;
  --text:#0f172a;--muted:#5b6b83;--faint:#7c8aa0;
  --red:#dc2626;--red-bg:#fee2e2;--amber:#b45309;--amber-bg:#fef3c7;
  --blue:#1d4ed8;--blue-bg:#dbeafe;--green:#15803d;--green-bg:#dcfce7;--accent:#0e7490;
}
html,body{margin:0;padding:0;background:var(--bg);color:var(--text);font-family:var(--sans)}
body{background-repeat:no-repeat;background-image:
  radial-gradient(1100px 340px at 12% -10%,rgba(34,211,238,.10),transparent),
  radial-gradient(900px 300px at 92% 0,rgba(96,165,250,.10),transparent)}
.page{max-width:1080px;margin:0 auto;padding:28px 28px 56px}
.masthead{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px}
.brand{display:flex;align-items:center;gap:10px}
.mark{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:8px;
  background:linear-gradient(135deg,#22d3ee,#3b82f6);color:#06121f;font:800 12px/1 var(--mono)}
.name{font:700 17px/1 var(--mono);letter-spacing:.02em}
.tag{color:var(--muted);font-size:13px;padding-left:10px;border-left:1px solid var(--border)}
.theme{background:var(--panel);color:var(--muted);border:1px solid var(--border);border-radius:8px;
  padding:7px 12px;font:500 12.5px/1 var(--sans);cursor:pointer}
.theme:hover{color:var(--text);border-color:var(--accent)}
.hero{display:flex;gap:24px;align-items:stretch;justify-content:space-between;padding:24px 26px;
  border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:14px;
  background:linear-gradient(180deg,var(--panel),var(--panel-2))}
.hero-breaking{border-left-color:var(--red)}
.hero-warning{border-left-color:var(--amber)}
.hero-info{border-left-color:var(--blue)}
.hero-ok{border-left-color:var(--green)}
.hero-kicker{margin:0 0 8px;color:var(--muted);font:600 13px/1 var(--mono);letter-spacing:.03em}
.hero h1{margin:0 0 8px;font-size:26px;line-height:1.2;letter-spacing:-.01em}
.hero-sub{margin:0;color:var(--muted);font-size:14.5px}
.source{margin:14px 0 0;font-size:12.5px;color:var(--muted);display:flex;gap:8px;flex-wrap:wrap}
.source code{background:rgba(127,127,127,.12);padding:2px 7px;border-radius:6px;
  font-family:var(--mono)}
.arrow{color:var(--accent);font-weight:700}
.hero-bump{display:flex;flex-direction:column;justify-content:center;align-items:flex-end;
  min-width:170px;padding-left:22px;border-left:1px dashed var(--border)}
.bump-label{color:var(--faint);font-size:11.5px;text-transform:uppercase;letter-spacing:.08em}
.bump-value{font:700 30px/1.25 var(--mono);color:var(--text)}
.bump-note{color:var(--muted);font-size:12.5px}
.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:16px 0}
.stat{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:14px 16px}
.stat-value{font:700 24px/1.2 var(--mono)}
.stat-label{color:var(--muted);font-size:12px;margin-top:4px;letter-spacing:.02em}
.stat-breaking .stat-value{color:var(--red)}.stat-warning .stat-value{color:var(--amber)}
.stat-info .stat-value{color:var(--blue)}
.toolbar{display:flex;align-items:center;justify-content:space-between;gap:16px;
  margin:6px 0 18px;flex-wrap:wrap}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{display:inline-flex;align-items:center;gap:7px;background:var(--panel);
  color:var(--muted);border:1px solid var(--border);border-radius:999px;padding:7px 13px;
  font:600 12.5px/1 var(--sans);cursor:pointer}
.chip:hover{color:var(--text)}
.chip.active{color:#06121f;background:var(--accent);border-color:var(--accent)}
.chip-count{font:700 11.5px/1 var(--mono);opacity:.85}
.search{display:flex;align-items:center;gap:8px;background:var(--panel);
  border:1px solid var(--border);border-radius:10px;padding:6px 12px}
.search-label{color:var(--faint);font-size:11.5px;text-transform:uppercase;letter-spacing:.08em}
.search input{background:transparent;border:0;outline:0;color:var(--text);
  font:13px/1.4 var(--sans);width:240px}
.group{margin-bottom:22px}
.group-title{display:flex;align-items:center;gap:9px;margin:0 0 10px;font:700 13px/1 var(--mono);
  letter-spacing:.08em;color:var(--muted)}
.group-count{font:700 11.5px/1 var(--mono);color:var(--text);background:var(--panel-2);
  border:1px solid var(--border);border-radius:999px;padding:3px 8px}
.group-note{font:400 12.5px/1 var(--sans);letter-spacing:0;color:var(--faint);margin-left:4px}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}
.dot-breaking{background:var(--red)}.dot-warning{background:var(--amber)}.dot-info{background:var(--blue)}
.finding{background:var(--panel);border:1px solid var(--border);border-left:3px solid var(--border);
  border-radius:11px;padding:14px 16px 13px;margin-bottom:9px}
.finding[data-severity="breaking"]{border-left-color:var(--red)}
.finding[data-severity="warning"]{border-left-color:var(--amber)}
.finding[data-severity="info"]{border-left-color:var(--blue)}
.finding[hidden]{display:none}
.finding-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.badge{font:700 10.5px/1 var(--mono);letter-spacing:.06em;padding:4px 7px;border-radius:5px;
  flex:none}
.badge-breaking{color:var(--red);background:var(--red-bg)}
.badge-warning{color:var(--amber);background:var(--amber-bg)}
.badge-info{color:var(--blue);background:var(--blue-bg)}
.code{font:700 12.5px/1 var(--mono);color:var(--accent);flex:none}
.finding-title{margin:0;font-size:15px;line-height:1.4;font-weight:600}
.pointer-row{display:flex;align-items:center;gap:10px;margin:9px 0 7px}
.pointer{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
  font:12.5px/1.5 var(--mono);color:var(--muted);background:var(--panel-2);
  border:1px solid var(--border-soft);border-radius:7px;padding:5px 9px}
.copy{flex:none;background:transparent;color:var(--muted);border:1px solid var(--border);
  border-radius:7px;padding:5px 9px;font:500 11.5px/1 var(--sans);cursor:pointer}
.copy:hover{color:var(--text);border-color:var(--accent)}
.fix{margin:0;font-size:13.5px;color:var(--text);line-height:1.5}
.fix-label{display:inline-block;font:700 10.5px/1 var(--mono);letter-spacing:.08em;
  color:var(--green);background:var(--green-bg);border-radius:5px;padding:3px 6px;
  margin-right:8px;vertical-align:1px}
.operation{margin:8px 0 0;font:12px/1 var(--mono);color:var(--faint)}
.more{margin-top:9px;font-size:13px;color:var(--muted)}
.more summary{cursor:pointer;color:var(--muted);font-size:12.5px}
.more ul{margin:8px 0 0;padding-left:18px}
.more li{margin:3px 0;font:12px/1.5 var(--mono);color:var(--muted)}
.empty,.no-match{background:var(--panel);border:1px dashed var(--border);border-radius:12px;
  padding:22px 24px;color:var(--muted);text-align:center;font-size:14px}
.empty h2{margin:0 0 6px;color:var(--green);font-size:17px}
.empty p{margin:0}
.panel{background:var(--panel);border:1px solid var(--border);border-radius:12px;
  padding:18px 20px;margin-top:26px}
.panel h2{margin:0 0 12px;font-size:15px;letter-spacing:-.01em}
table.rules{width:100%;border-collapse:collapse;font-size:13px}
table.rules th{text-align:left;color:var(--faint);font-weight:600;font-size:11.5px;
  text-transform:uppercase;letter-spacing:.07em;padding:0 10px 8px 0;
  border-bottom:1px solid var(--border)}
table.rules td{padding:8px 10px 8px 0;border-bottom:1px solid var(--border-soft);vertical-align:top}
table.rules tr:last-child td{border-bottom:0}
table.rules code{font:12.5px/1.4 var(--mono);color:var(--accent)}
table.rules .num{text-align:right;font-family:var(--mono);color:var(--muted)}
.foot{margin-top:26px;color:var(--faint);font-size:12px;text-align:center}
.foot code{font-family:var(--mono)}
@media (max-width:820px){.stats{grid-template-columns:repeat(2,1fr)}.hero{flex-direction:column}
  .hero-bump{align-items:flex-start;border-left:0;border-top:1px dashed var(--border);
  padding:14px 0 0}}
@media print{body{background:#fff}.theme,.toolbar{display:none}.finding{break-inside:avoid}}
"""

_JS = """
(function(){
  var root = document.documentElement;
  var toggle = document.getElementById('theme-toggle');
  function setTheme(name){
    root.setAttribute('data-theme', name);
    toggle.textContent = name === 'dark' ? 'Light theme' : 'Dark theme';
    try { localStorage.setItem('apikit-theme', name); } catch (err) { /* private mode */ }
  }
  try {
    var saved = localStorage.getItem('apikit-theme');
    if (saved === 'light' || saved === 'dark') { setTheme(saved); }
  } catch (err) { /* private mode */ }
  toggle.addEventListener('click', function(){
    setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
  });

  var state = { severity: 'all', query: '' };
  var findings = Array.prototype.slice.call(document.querySelectorAll('.finding'));
  var groups = Array.prototype.slice.call(document.querySelectorAll('.group'));
  var noMatch = document.getElementById('no-match');
  var input = document.getElementById('search');

  function apply(){
    var visible = 0;
    findings.forEach(function(el){
      var severity = el.getAttribute('data-severity');
      var okSeverity = state.severity === 'all' || severity === state.severity;
      var blob = el.getAttribute('data-text') || '';
      var okQuery = !state.query || blob.indexOf(state.query) !== -1;
      var show = okSeverity && okQuery;
      el.hidden = !show;
      if (show) { visible += 1; }
    });
    groups.forEach(function(group){
      var any = group.querySelector('.finding:not([hidden])');
      group.hidden = !any;
    });
    noMatch.hidden = visible > 0 || findings.length === 0;
  }

  Array.prototype.slice.call(document.querySelectorAll('.chip')).forEach(function(chip){
    chip.addEventListener('click', function(){
      state.severity = chip.getAttribute('data-filter');
      Array.prototype.slice.call(document.querySelectorAll('.chip')).forEach(function(other){
        other.classList.toggle('active', other === chip);
      });
      apply();
    });
  });

  input.addEventListener('input', function(){
    state.query = input.value.trim().toLowerCase();
    apply();
  });

  function copyText(text, button){
    var done = function(){
      var label = button.textContent;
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
  Array.prototype.slice.call(document.querySelectorAll('.copy')).forEach(function(button){
    button.addEventListener('click', function(){
      copyText(button.getAttribute('data-copy') || '', button);
    });
  });
})();
"""
