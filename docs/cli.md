# CLI reference

## Input

Every command reads one HAR 1.2 file, either plain JSON or gzip-compressed
(detected from the content, not the file name). The limit is 64 MiB after
decompression. Pass `-` instead of a file name to read standard input:

~~~sh
zcat capture.har.gz | harsieve summary -
~~~

## clean

~~~sh
harsieve clean INPUT.har -o NEW_DIRECTORY [--fail-on-http-errors] [--skip-unsupported-urls]
~~~

Creates capture.har, audit.json and report.html. The parent directory must exist;
the destination must not exist, even if it is empty. Input is never modified.

With the optional gate, a successful write is followed by exit 1 if any recorded
HTTP status is 400–599. Status 0 is shown separately, not treated as an HTTP error.

Browsers also record `data:`, `blob:` and extension URLs. By default any URL
that is not http, https, ws or wss fails the run. With `--skip-unsupported-urls`
those entries are dropped and counted as `skipped_entries` in audit.json; the
remaining timestamps are rebased to the first kept entry. `summary` accepts the
same flag.

## summary

~~~sh
harsieve summary INPUT.har [--format json|text]
~~~

Prints aggregate JSON computed from the sanitized capture, so it contains no
original strings:

| Key | Meaning |
| --- | --- |
| `requests` | Number of entries |
| `http_errors` | Responses with status 400-599 |
| `no_response` | Entries with status 0 |
| `status_classes` | Counts per `2xx`, `3xx`, ... and `none` for status 0 |
| `origins`, `endpoints` | Distinct origins and distinct origin+path pairs |
| `p50_ms`, `p95_ms`, `max_ms` | Request durations; percentiles use nearest rank |
| `span_ms` | From the first request start to the last request end |
| `known_response_bytes` | Sum of response body sizes that were recorded |
| `unknown_response_sizes` | Responses whose body size is -1 |

`--format text` prints the same values as aligned lines for reading in a terminal.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Completed |
| 1 | Bundle written; requested HTTP-error gate failed |
| 2 | Usage, input, validation or output error |

## Run without installation

Replace harsieve with python -m harsieve from the source directory.

## CI usage

~~~sh
python -m harsieve clean test-results/network.har -o debug-bundle --fail-on-http-errors
~~~

Keep the input capture private. Review artifact-upload rules before attaching any
bundle; metadata still reveals traffic shape. The tool itself uploads nothing.
