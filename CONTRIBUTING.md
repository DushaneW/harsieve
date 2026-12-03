# Contributing

Never attach a real HAR file to an issue or pull request. Build a synthetic
reproduction instead; `tests/data/sample.har` is a starting point.

Before sending a change, run the commands from the Development section of the
README. New behaviour needs a test. Anything that changes what ends up in the
output also needs a matching update to `docs/privacy.md`.

The runtime has no dependencies and makes no network calls; keep it that way.
