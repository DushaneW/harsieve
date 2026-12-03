# Architecture

The rule the code is built around: the original HAR never reaches the report
renderer or any output file. Only the object returned by `core.sanitize` does.

1. `io.load` reads at most 64 MiB, decodes UTF-8 and parses JSON, rejecting
   duplicate keys, `NaN`/`Infinity` and nesting deeper than 64 levels.
2. `core.sanitize` validates the parts of the HAR it uses and builds a new HAR
   from those fields only. Nothing is copied from the input wholesale, so an
   unknown field cannot leak through.
3. `report.summary` computes the aggregate numbers; `report.render` builds the
   HTML from the sanitized HAR with the CSS and JS from the package inlined.
4. `io.write_bundle` creates the output directory (it must not exist) and
   writes the three files. Everything is rendered before the directory is
   created, so validation errors leave nothing behind.
5. `cli.main` maps errors to exit code 2. Error messages describe the problem
   without quoting input values or paths.

Aliases are sequential counters, not hashes, so they carry no information about
the original value.

The report escapes every string it prints, although the strings it receives are
already limited to aliases and fixed vocabularies. Its CSP blocks network
access and external resources.

Retaining a new field changes what users can safely share. Any such change
needs an update to [privacy.md](privacy.md) and a test that a canary in that
field does not survive where it should not.
