# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-23

### Added

- `apikit diff --format html` and `--output FILE` - a self-contained HTML
  compatibility report with severity filters, free-text search, copyable JSON
  pointers, collapsible merged locations, a per-rule table and a light/dark theme.
  One file, no external assets. `--output` works for text, Markdown and JSON too.
- Browser console for `apikit mock` at `/__apikit` (manifest at
  `/__apikit/manifest.json`): operation list grouped by tag, editable parameters and
  JSON body, real requests showing status, latency, headers and highlighted JSON,
  and "Copy as curl".
- Terminal output polish: ruled severity headings in `apikit diff`, severity-grouped
  `apikit rules`, coloured `sign`/`verify`/`examples` output, a boxed `mock` startup
  banner naming the console URL, and a verb-coloured access log.

### Changed

- `Style` lives in `apikit.style` and is shared by the CLI and the mock server;
  `request_body_example` lives in `apikit.generate` and is shared by `apikit examples`
  and the console manifest.
- A `GET /` that matches no route now points at `/__apikit`.

### Fixed

- The test suite no longer requires the optional `pyyaml` extra: YAML loading is
  tested through an injected parser stub, so a bare install runs all tests.

## [1.0.0] - 2026-11-23

### Added

- `apikit diff` - OpenAPI 3 breaking-change detector with 30 documented rules,
  severity levels, JSON-pointer locations, one-line fixes and a suggested
  semantic version bump.
- `apikit mock` - deterministic mock server built on `http.server` with
  schema-driven example generation, request validation, RFC 7807 errors,
  latency/error injection, CORS and a colourised access log.
- `apikit sign` / `apikit verify` - HMAC-SHA256 request signing over a
  canonical request string with replay-window and nonce-replay protection.
- `apikit examples` - curl, HTTPie and pure-Python snippets for every
  operation in a spec.
- Library API: `from apikit import diff_specs, generate_example, sign_request`.
- 30-rule reference table, runnable petstore v1/v2 example, committed signing
  test vectors and a benchmark suite.
