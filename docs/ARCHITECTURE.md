# Architecture

apikit is a handful of small modules plus a CLI. Everything below runs on the Python standard
library alone; `pyyaml` is an optional extra used only to read YAML specs.

```
src/apikit/
  pointer.py    JSON Pointer (RFC 6901) helpers and the error hierarchy
  loader.py     spec loading (JSON/YAML) and $ref dereferencing
  diff.py       the rule engine: 41 rules, severities, findings, semver verdict
  generate.py   seeded example generation from JSON Schema
  pattern.py    a small regex sampler used by "pattern"
  validate.py   the schema subset the mock server enforces
  mock.py       http.server-based router, validation and RFC 7807 errors
  console.py    the browser console page and the manifest built from the spec
  signer.py     canonical string, HMAC-SHA256 signing, replay cache
  style.py      ANSI styling shared by the CLI renderers and the mock server
  report.py     the self-contained HTML compatibility report
  cli.py        argparse surface, four renderers (text/markdown/json/html)
```

## The diff engine

`diff.py` dereferences both documents first, then walks paths, operations,
parameters, request bodies, responses, media types and nested schemas. Every
incompatibility is recorded as a `Finding` with a rule code, a severity, a JSON
pointer, a one-line message and a one-line fix.

Shared schemas are the interesting case: `#/components/schemas/Pet` is dereferenced
into every operation that returns it, so a single field removal is reported once per
usage site. Findings that share a rule code **and** a message are merged, keeping the
first location and counting the rest. Without merging, a change to a popular schema
buries the report; with merging, a reader sees one issue and knows it is everywhere.

## The mock server

The router compiles each OpenAPI path template into an anchored regular expression
(`/pets/{petId}` becomes `^/pets/(?P<petId>[^/]+)$`). A request is matched, path
and query parameters are coerced to the declared types, the body is validated against
the JSON Schema subset in `validate.py`, and a response is generated from the
operation's response schema with a per-node seeded RNG.

Response generation is deterministic per seed and operation id, not per request
order, so two servers started with the same seed return byte-identical bodies. That
is what makes the mock usable in a test suite.

## The browser console

`/__apikit` is a reserved path handled before the spec router: it never matches a
spec route and a spec cannot shadow it. Two endpoints exist - the HTML page and
`/__apikit/manifest.json` - and both are served with `Cache-Control: no-store`.

The manifest is derived from the same `Spec` the server uses: each operation carries
its merged parameters (with a schema-derived example value), its tags and its
request body example from `generate.request_body_example` - the helper `apikit
examples` uses, so the console and the CLI cannot drift apart. The page is one HTML
document with inline CSS and JavaScript; it issues real `fetch` calls against the
same origin, so the response pane shows what the mock actually returned, including
422 validation problems, 404/405 and `--error-rate` 503s. Parameter and response
values are escaped before they reach `innerHTML`.

## The HTML report

`report.py` renders a `DiffResult` into a single document: inline CSS, inline
JavaScript, no fonts, scripts or images fetched from anywhere. Filtering (severity
chips and free-text search) is client side over `data-*` attributes on the finding
cards, so the file works from disk, from a CI artifact or from a pull request
comment. Every location of a merged finding stays available inside a `<details>`
element; the JSON pointer is one click away from the clipboard. Like the Markdown
renderer it is a pure function of the result object.

## Design consequences

* No dependency on a schema library means apikit's validator understands a documented
  subset and ignores the rest. This is stated in the README instead of pretended
  otherwise.
* The mock never executes anything from the spec: no templates, no eval, no shell.
  A malicious spec can produce nonsense JSON but cannot run code.
* Every renderer is pure: the CLI builds a string and writes it once, so text, JSON
  and Markdown output all come from the same in-memory result.
