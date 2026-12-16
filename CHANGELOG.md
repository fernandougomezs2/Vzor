# Changelog

## 0.5.0

### Added

- Explicit opt-in validation rules in the Rust validation engine (`pattern`,
  `date_format`, `format`, `min_length`, `max_length`) emitting
  `pattern_mismatch`, `invalid_date_format`, `invalid_format`, and
  `length_violation` with stable external codes under `output_version = 1` and
  backward-compatible persistence under `format_version = 1`.
- Conservative, deterministic automatic data-quality warnings in
  `vzor.inspect(df)` (`all_null_column`, `whitespace_padding`,
  `null_like_string`, `category_variant`, `possible_typo`,
  `mixed_date_formats`, `numeric_outlier`) exposed via `InspectionReport.warnings`,
  `warning_count`, `has_warnings`, and `VZOR_QUALITY_*` CLI codes.
- Standalone, offline, accessible HTML5 reports with a dark default theme
  (`theme="dark"`), optional light theme (`theme="light"`), print-friendly light
  CSS, and bilingual English/Spanish localization (`lang="en"` / `lang="es"`).
- CLI `--html <path>`, `--lang {en,es}`, and `--theme {dark,light}` options on
  `inspect`, `validate`, `compare`, and `drift` while preserving stdout JSON
  (`output_version = 1`) and exit codes `0`, `1`, and `2`.

## 0.4.2

### Changed

- Vzor v0.4.2 and future releases use the standard MIT License. Previously
  published artifacts retain the historical license text distributed with
  each artifact; no historical tag or release is rewritten.
- Python package metadata now uses the PEP 639 `MIT` license expression and
  includes `LICENSE` and third-party notices as declared license files.
- PyPI-facing documentation now uses working GitHub links, documents wheel
  installation from PyPI, and exposes Repository, Issues, Documentation, and
  Changelog project URLs.
- Release validation now checks the MIT license expression, packaged license,
  project URLs, and all four supported wheel filenames.

### Unchanged

- This maintenance release makes no Rust core, Python public API, CLI,
  dependency, backend, compatibility-matrix, `output_version`, or persistence
  `format_version` change.

## 0.4.1

### Changed

- Vzor changed from the MIT License to the Vzor Community and SaaS License
  1.0. Vzor remains free for all uses except a commercial SaaS product that
  exceeds USD 5,000 in cumulative gross revenue; that product requires a
  USD 149/year license after a 30-calendar-day grace period. The license
  requires no telemetry.

### Unchanged

- This release makes no runtime, public API, CLI, dependency,
  `output_version`, or persistence `format_version` change.

## 0.4.0

### Changed

- v0.4.7 adds fixed-seed Rust property-based hardening targets and public edge
  regressions for extreme numeric inputs, HTML escaping, malformed persistence,
  CLI errors, and deterministic mixed-type reports. It also removes a Clippy
  redundant PyO3 borrow without changing behavior. The test-only `proptest`
  dependency is not linked into the extension or published wheels.
- v0.4.6 formalizes the CPython 3.12/3.13, Windows/Linux x86-64, pandas, and
  optional Polars compatibility policy in package metadata and documentation.
  It adds non-publishing CI and wheel workflows, fresh-install smoke coverage,
  and path/CLI/HTML/persistence compatibility regression coverage. Base-only
  installs now preserve the existing `TypeError` contract for unsupported
  inputs when the optional Polars package is absent. The final remote matrix
  passed on Windows/Linux and CPython 3.12/3.13, including pandas and Polars
  minimum/current lanes, fresh installs, and binary wheel smoke tests.
- v0.4.5 adds local-only large-data benchmark guardrails and memory metadata,
  including available physical memory and peak delta above the loaded frame.
- v0.4.4 sends safe non-null Polars numeric and Boolean series through the
  existing raw typed PyO3 path, avoiding its per-value Python normalizer while
  retaining checked fallback semantics for every other dtype.
- v0.4.3 adds an optional direct Polars DataFrame backend through private
  normalization, including mixed pandas/Polars compare and schema drift.
- v0.4.2-E completes the hardening audit and reruns the local final benchmark
  matrix. It records measured performance and memory changes without changing
  runtime behavior, public contracts, dependencies, or package versions.
- v0.4.2-D shares factual column traversal internally and lets schema drift
  avoid profile, observed-schema, and comparison-snapshot work it does not
  expose, while preserving structural error and ordering contracts.
- v0.4.2-C makes exact unique counting borrow input string slices while it
  profiles, removing the per-distinct-string `HashSet<String>` clone. Observed
  values retain their existing bounded, owned output behavior.
- v0.4.2-B removes the private whole-column normalized Python list and PyO3
  `Vec<Py<PyAny>>` materialization between pandas and Rust. It preserves the
  existing dtype, null, overflow, error, API, and output contracts.
- v0.4.2-A makes Rust profiling borrow `DatasetInput` for the observed,
  suggested, and inspection pipelines, eliminating their redundant deep input
  clones without changing public behavior.

### Added

- Local-only, reproducible benchmark and memory-inventory infrastructure for
  the v0.4.1 measurement subphase. It is outside Vzor's runtime and does not
  change package or output-format versions.

## 0.3.2

### Changed

- High-level report representations are compact structural summaries with
  five-item previews. Full report data, detailed individual model `repr`,
  `human_summary`, and deterministic HTML exports are unchanged.

## 0.3.1

### Added

- Complete, deterministic standalone HTML export through `report.to_html(path)`
  for all four public report types.

### Changed

- Plain-text representations show at most five items per collection while the
  underlying reports and HTML output retain every item.

## 0.3.0

### Added

- Python reporting API and deterministic human-readable summaries.
- Convenience properties for reports and existing exact column lookup.
- `AGENTS.md`, user documentation, and a self-contained workflow example.
- A formal MIT License (the license at that release; temporarily superseded by
  the Vzor Community and SaaS License 1.0 in v0.4.1 and restored for v0.4.2).

### Changed

- CLI help and operational error messages are clearer without changing JSON or
  exit-code contracts.
- Package metadata now includes the README and license file.

### Fixed

- Package version metadata is exposed as `vzor.__version__`.
- The Rust version function now derives its value from the Cargo manifest.
