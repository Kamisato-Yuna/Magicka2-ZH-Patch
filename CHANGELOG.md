# Changelog

## 1.0.0 — full independent localization

- Bundle all 2,751 independently translated entries; no existing third-party catalog.
- Default to the built-in catalog while retaining the optional local catalog override.
- Validate exact source IDs, native formatting controls and local resource round-trip.
- Publish the standalone tooling package without game assets or font files.
- Document the distinct translation license and original game rights.

## 0.1.0 — public toolkit

- Native game resource parsing, reconstruction, and hash-locked support for Steam build 3982521.
- Simplified Chinese glyph generation from local fonts, native line breaking, 24-unit cutscene subtitles, and dialogue width limits.
- Local transactional installation and original resource restore.
- Automated format and installation regression tests.
- Separate the independently authored public localization dataset from the private legacy-derived catalog; no copyrighted resource bundles, account or save utilities in the public repository.

## Prior private prototypes

- v1: native strings and font atlas patch.
- v2: systematic language review, Noto Serif SC Medium.
- v3: cutscene and NPC line-wrap improvements.
