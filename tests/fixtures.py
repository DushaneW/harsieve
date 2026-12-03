import json
from pathlib import Path

SAMPLE = Path(__file__).parent / "data" / "sample.har"


def capture() -> dict:
    """Synthetic six-request capture; every private value contains FIXTURE_SECRET."""
    return json.loads(SAMPLE.read_text(encoding="utf-8"))
