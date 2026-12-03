"""Self-contained report rendered only from the sanitized projection."""

from __future__ import annotations

import html
import math
from collections import Counter
from datetime import datetime
from importlib.resources import files
from urllib.parse import urlsplit

from .core import EPOCH


def _percentile(ordered: list[float], fraction: float) -> float:
    """Nearest-rank percentile of an ascending list; 0 when empty."""
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)] if ordered else 0


def _offsets(entries: list[dict]) -> list[float]:
    """Start of each entry in ms after the rebased capture start."""
    return [
        (
            datetime.fromisoformat(e["startedDateTime"].replace("Z", "+00:00")) - EPOCH
        ).total_seconds()
        * 1000
        for e in entries
    ]


def summary(clean: dict) -> dict:
    entries = clean["log"]["entries"]
    durations = sorted(entry["time"] for entry in entries)
    statuses = Counter(
        f"{e['response']['status'] // 100}xx" if e["response"]["status"] else "none"
        for e in entries
    )
    urls = [e["request"]["url"] for e in entries]
    return {
        "requests": len(entries),
        "http_errors": sum(e["response"]["status"] >= 400 for e in entries),
        "no_response": sum(e["response"]["status"] == 0 for e in entries),
        "status_classes": dict(sorted(statuses.items())),
        "origins": len({urlsplit(url).netloc for url in urls}),
        "endpoints": len(set(urls)),
        "p50_ms": _percentile(durations, 0.5),
        "p95_ms": _percentile(durations, 0.95),
        "max_ms": durations[-1] if durations else 0,
        "span_ms": max(
            (start + e["time"] for start, e in zip(_offsets(entries), entries, strict=True)),
            default=0,
        ),
        "known_response_bytes": sum(max(0, e["response"]["bodySize"]) for e in entries),
        "unknown_response_sizes": sum(e["response"]["bodySize"] < 0 for e in entries),
    }


def render(clean: dict, audit: dict) -> str:
    """Internal renderer; accepts sanitize() output, never an original HAR."""
    entries = clean["log"]["entries"]
    stats = summary(clean)
    offsets = _offsets(entries)
    span = stats["span_ms"] or 1

    rows = []
    for index, (entry, offset) in enumerate(zip(entries, offsets, strict=True), 1):
        request, response = entry["request"], entry["response"]
        url = html.escape(request["url"])
        status = response["status"]
        group = "error" if status >= 400 else "none" if status == 0 else "ok"
        left = max(0, min(100, offset / span * 100))
        width = max(0.2, min(100 - left, entry["time"] / span * 100))
        size = response["bodySize"]
        size_text = f"{size:,} B" if size >= 0 else "unknown"
        rows.append(
            f'<tr data-group="{group}" data-duration="{entry["time"]}">'
            f'<td class="index">{index:03d}</td>'
            f'<td><span class="method">{html.escape(request["method"])}</span>'
            f'<span class="endpoint">{url}</span></td>'
            f'<td><span class="status {group}">{status or "—"}</span></td>'
            f'<td class="number">{size_text}</td>'
            f'<td class="number">{entry["time"]:,.1f} ms</td>'
            f'<td><div class="track"><span class="bar {group}" '
            f'style="left:{left:.4f}%;width:{width:.4f}%"></span></div></td></tr>'
        )

    cards = [
        ("REQUESTS", str(stats["requests"]), "captured entries"),
        ("HTTP ERRORS", str(stats["http_errors"]), "status 400–599"),
        ("P95 DURATION", f"{stats['p95_ms']:,.1f} ms", "nearest-rank percentile"),
        (
            "RESPONSE DATA",
            f"{stats['known_response_bytes'] / 1024:,.1f} KiB",
            f"{stats['unknown_response_sizes']} unknown sizes",
        ),
    ]
    card_html = "".join(
        f'<article class="metric"><p>{title}</p><strong>{value}</strong><small>{note}</small></article>'
        for title, value, note in cards
    )
    policy = "".join(f"<li>{html.escape(line)}</li>" for line in audit["policy"])
    skipped = audit["skipped_entries"]
    skipped_html = f"<div><dt>SKIPPED ENTRIES</dt><dd>{skipped}</dd></div>" if skipped else ""
    css = files("harsieve").joinpath("report.css").read_text(encoding="utf-8")
    js = files("harsieve").joinpath("report.js").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>HARSieve · Capture overview</title><style>{css}</style></head><body>
<header>
  <a class="brand" href="#top"><span class="mark">H/</span><span>HARSieve</span></a>
</header>
<main id="top">
<section class="hero">
  <div class="hero-copy">
    <p class="eyebrow">CAPTURE ANALYSIS</p>
    <h1>Capture overview</h1>
    <p class="intro">Hosts and paths are replaced by aliases. Headers, cookies, query strings and bodies were removed; timings, sizes and status codes are as recorded.</p>
  </div>
  <aside class="hero-note">
    <span class="check">✓</span>
    <strong>Metadata-only profile</strong>
    <dl>
      <div><dt>ORIGINS</dt><dd>{audit["origins_aliased"]}</dd></div>
      <div><dt>PATHS</dt><dd>{audit["paths_aliased"]}</dd></div>
      <div><dt>EXTERNAL RESOURCES</dt><dd>NONE</dd></div>
      {skipped_html}
    </dl>
  </aside>
</section>
<section class="metrics" aria-label="Capture summary">{card_html}</section>
<section class="network">
  <div class="section-title">
    <div><p class="eyebrow">01 / REQUESTS</p><h2>Request waterfall</h2></div>
    <span class="capture-span">{stats["span_ms"]:,.1f} ms span</span>
  </div>
  <div class="toolbar">
    <label class="search-label">Filter endpoints <input id="search" type="search" placeholder="host-001, POST…" autocomplete="off"></label>
    <label>Status <select id="status"><option value="all">All requests</option><option value="error">HTTP errors</option><option value="none">No response</option></select></label>
    <label>Order <select id="sort"><option value="capture">Capture order</option><option value="slow">Slowest first</option></select></label>
    <span id="count" aria-live="polite">{len(entries)} requests</span>
  </div>
  <div class="table-wrap"><table><thead><tr><th>#</th><th>ENDPOINT ALIAS</th><th>STATUS</th><th>BODY SIZE</th><th>DURATION</th><th>RELATIVE TIMELINE</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
  <p id="empty" {"hidden" if entries else ""}>No requests match this view.</p>
</section>
<section class="policy">
  <div><p class="eyebrow">02 / PRIVACY</p><h2>What was removed</h2><ul>{policy}</ul></div>
  <aside><strong>Pseudonymized ≠ anonymous.</strong><p>Timing, sizes, status codes and traffic shape can reveal activity. Review before sharing. Header and body debugging requires the original capture, kept locally.</p><p>Status 0 means no recorded HTTP response. Unknown sizes are excluded from the byte total. SSL timing overlaps connect timing and is not added again.</p></aside>
</section>
<footer>HARSieve {html.escape(audit["tool_version"])} <span>{html.escape(audit["profile"])}</span></footer>
</main><script>{js}</script></body></html>"""
