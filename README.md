# harsieve

Turns a HAR capture into a bundle you can attach to a bug report: a minimal HAR
with every free-form value removed, a standalone HTML waterfall, and an audit
file listing what was dropped.

It does not try to spot secrets. It rebuilds the HAR from an allowlist of
metadata (timings, sizes, status codes, methods) and replaces hosts and paths
with per-capture aliases such as `https://host-001.invalid/path-003`. Headers,
cookies, query strings and bodies never reach the output.

Python 3.10+, standard library only, runs offline.

## Install

~~~sh
python -m pip install git+https://github.com/DushaneW/harsieve
~~~

Or from a checkout, `python -m pip install .`, or run it in place with
`python -m harsieve`.

## Usage

~~~sh
harsieve clean capture.har -o share-bundle
~~~

`share-bundle` must not exist yet; harsieve creates it and never overwrites
anything, including the input. It contains:

| File | Contents |
| --- | --- |
| `capture.har` | HAR 1.2 with aliased URLs and the original timings, sizes and statuses |
| `report.html` | Waterfall with search, status filter, slowest-first sort, p95 and byte totals |
| `audit.json` | Applied policy and counts of removed headers, cookies, query parameters and bodies |

The report is a single file with inline CSS and JS and a CSP that blocks all
network access.

~~~sh
# aggregate numbers only, as JSON
harsieve summary capture.har

# in CI: write the bundle, then exit 1 if any response was 400-599
harsieve clean capture.har -o bundle --fail-on-http-errors
~~~

The input can also be gzip-compressed, e.g. `capture.har.gz`.

Exit codes: 0 success, 1 the HTTP-error gate failed (bundle still written),
2 usage, input or I/O error. Status 0 means the browser recorded no response;
it is counted separately and does not trip the gate.

See [docs/cli.md](docs/cli.md) for every option.

## What is kept

| Removed or replaced | Kept |
| --- | --- |
| All headers and cookies | Status codes |
| Request and response bodies | Recorded header and body sizes |
| Hostnames, ports and full paths (aliased) | Which requests hit the same endpoint |
| URL credentials, query string and fragment | Relative start times and durations |
| Pages, IP addresses, connection IDs, comments | Standard HTTP methods, others become `OTHER` |
| Vendor fields such as `_webSocketMessages` | MIME type, if on a fixed list |
| Absolute dates, creator and browser strings | HAR timing phases |

Aliases are assigned in first-seen order and exist only in memory during the
run, so they cannot be matched across captures. Two requests to the same path
with different query strings share an alias.

The result is pseudonymized, not anonymous: request timing, sizes and order can
still reveal what someone was doing. [docs/privacy.md](docs/privacy.md) has the
exact rules and limits.

## Limits

- HAR 1.2 only. A request URL that is not http, https, ws or wss fails the run
  unless `--skip-unsupported-urls` is given, which drops those entries.
- Input is capped at 64 MiB, 100,000 entries and 64 levels of JSON nesting.
- Duplicate JSON keys and `NaN`/`Infinity` are rejected rather than guessed at.
- The report renders every row, so very large captures are slow to open.
- No independent security review.

## Development

~~~sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests
python -m ruff check .
python -m ruff format --check .
~~~

Bug reports should use synthetic captures only; see [CONTRIBUTING.md](CONTRIBUTING.md).

Design notes: [docs/architecture.md](docs/architecture.md).

## License

MIT
