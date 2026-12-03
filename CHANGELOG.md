# Changelog

## Unreleased

### Removed

- `harsieve demo` and its built-in fake capture.

### Added

- gzip-compressed input, detected from the file content.
- `-` as the input path reads standard input.
- `--skip-unsupported-urls` drops `data:`, `blob:` and other non-HTTP entries
  instead of failing; the audit counts them as `skipped_entries` and the
  report shows the count.
- `summary` reports status classes, origin and endpoint counts, p50, max and
  capture span, and has `--format text`.
- `summary` includes `skipped_entries`, so a summary taken with
  `--skip-unsupported-urls` says how much it left out.
- More MIME types are kept: GIF, AVIF, icons, WOFF/TTF/OTF, XML, wasm, PDF,
  event streams and basic audio/video.

### Fixed

- Python 3.10 rejected timestamps that 3.11+ accepted (7-digit fractions,
  short fractions, `+0100` offsets).
- Lowercase `http/1.0` was reported as HTTP/1.1. HTTP versions are now matched
  case-insensitively and written as HTTP/1.0, HTTP/1.1, HTTP/2 or HTTP/3.
- Usage messages said `__main__.py` when run with `python -m harsieve`.
- The sdist did not include the test fixture its tests need.

## 0.1.0

- Metadata-only HAR 1.2 projection with origin and whole-path aliases.
- Offline waterfall report with search, status filtering and duration ordering.
- Aggregate audit and summary JSON.
- Bounded JSON loading, duplicate-key rejection and exclusive output directories.
