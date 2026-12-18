"""Assess health and trial proposed municipal endpoints without publishing data."""
import argparse
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import tempfile

import scrape
from firecrawl_collection import FirecrawlRecovery
from collection import begin_source, source_diagnostics, record_issue
from source_workbook import ROOT, REGISTRY, atomic_json, valid_url

HANDLERS = {"rss_html": {"url", "rss"}, "joomla": {"pages"},
            "civicplus": {"agenda_center_url", "base_url"}}


def validate_proposal(proposal, sources):
    source = sources[proposal["sourceId"]]
    handler = proposal["handler"]
    endpoints = proposal["endpoints"]
    if handler not in HANDLERS or set(endpoints) != HANDLERS[handler]:
        raise ValueError("Invalid recovery handler or endpoint fields")
    for field, value in endpoints.items():
        if field == "pages":
            if not isinstance(value, list) or not value or len(value) > 5:
                raise ValueError("Expected one to five archive pages")
            for url in value:
                valid_url(url)
        else:
            valid_url(value, allow_blank=field == "rss")
    return {**source, "handler": handler, "endpoints": endpoints}


def trial(source, browser=False, firecrawl=None):
    begin_source()
    try:
        items = scrape.collect_source(source, browser_trial=browser)
    except Exception as exc:
        record_issue(f"Trial failed: {type(exc).__name__}: {exc}")
        items = []
    diagnostics = source_diagnostics()
    fallback = None
    if firecrawl is not None:
        before = firecrawl.requests
        credits_before = firecrawl.credits_reported
        baseline = diagnostics
        # Never use an alternate retrieval path to evade a denial or challenge.
        blocked = any(re.search(r"\b(?:401|403|429)\b|verification|captcha|access denied",
                                issue, re.I) for issue in baseline["issues"])
        if items or blocked:
            fallback = {"status": "skipped_records_present" if items else "skipped_access_restriction",
                        "requests": 0, "creditsReported": 0}
        else:
            begin_source()
            try:
                items = scrape.collect_source(source, html_fetcher=firecrawl.fetch)
            except Exception as exc:
                record_issue(f"Firecrawl recovery collector failed: {type(exc).__name__}")
            diagnostics = source_diagnostics()
            fallback = {"status": "records_found" if items else "no_evidence",
                        "requests": firecrawl.requests - before,
                        "creditsReported": firecrawl.credits_reported - credits_before,
                        "baselineDiagnostics": baseline}
    parsed = sum(i.get("pdfStatus") == "parsed" for i in items)
    return {"itemsFound": len(items), "parsedDocuments": parsed,
            "diagnostics": diagnostics,
            "records": [{k: i.get(k) for k in ("id", "title", "date", "link", "docType", "pdfStatus")} for i in items],
            "reviewStatus": "review_required" if items else "no_evidence",
            **({"firecrawl": fallback} if fallback is not None else {})}


def health_queue(sources, health):
    statuses = {s["sourceId"]: s for s in health.get("sources", [])}
    queue = []
    for source in sources.values():
        report = statuses.get(source["id"], {})
        status = report.get("status", "not_checked")
        if status != "collected":
            queue.append({"sourceId": source["id"], "name": source["name"],
                          "status": status, "issues": report.get("issues", []),
                          "publicUrl": source["url"]})
    return queue


def expand_uncollected(proposals, sources, health):
    """Trial zero-record sources in their known public scope; never alter registry."""
    by_id = {p["sourceId"]: p for p in proposals}
    statuses = {s["sourceId"]: s for s in health.get("sources", [])}
    for source in sources.values():
        sid = source["id"]
        status = statuses.get(sid, {})
        if sid in by_id or status.get("itemsFound", 0) > 0:
            continue
        handler = source["handler"]
        endpoints = source.get("endpoints", {})
        if handler not in HANDLERS:
            handler = "rss_html"
            endpoints = {"url": source["url"], "rss": ""}
        by_id[sid] = {"sourceId": sid, "handler": handler, "endpoints": endpoints,
                      "note": "Read-only zero-record audit of the governed public source; no automatic promotion."}
    return list(by_id.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--source", action="append")
    parser.add_argument("--queue-only", action="store_true")
    parser.add_argument("--all-uncollected", action="store_true", help="Also trial every source with zero records in the last report")
    parser.add_argument("--firecrawl", action="store_true", help="Use bounded paid HTML retrieval only after a zero-record trial")
    parser.add_argument("--firecrawl-max-requests", type=int, default=5)
    args = parser.parse_args()
    firecrawl = None
    if args.firecrawl:
        if args.queue_only:
            parser.error("--firecrawl cannot be combined with --queue-only")
        try:
            firecrawl = FirecrawlRecovery(os.environ.get("FIRECRAWL_API_KEY"), args.firecrawl_max_requests)
        except ValueError as exc:
            parser.error(str(exc))
    out = args.output_dir.resolve()
    if out == ROOT or (ROOT / "public") in (out, *out.parents) or (ROOT / "config") in (out, *out.parents):
        parser.error("Recovery output must be outside public and config")
    sources = {s["id"]: s for s in json.loads(REGISTRY.read_text())}
    health_path = ROOT / "public/source-status.json"
    health = json.loads(health_path.read_text()) if health_path.exists() else {}
    proposals = json.loads((ROOT / "config/source-recovery-candidates.json").read_text())
    if args.all_uncollected:
        proposals = expand_uncollected(proposals, sources, health)
    if args.source and set(args.source) - {p["sourceId"] for p in proposals}:
        parser.error("Unknown recovery proposal")
    reports = []
    if not args.queue_only:
        for proposal in proposals:
            if args.source and proposal["sourceId"] not in args.source:
                continue
            source = validate_proposal(proposal, sources)
            print(f"Trial: {source['name']}", flush=True)
            reports.append({"sourceId": source["id"], "name": source["name"],
                            "proposal": proposal, **trial(source, args.browser, firecrawl)})
    atomic_json(out / "recovery-report.json", {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "baselineCheckedAt": health.get("checkedAt"),
        "queue": health_queue(sources, health), "trials": reports,
        "automaticPromotion": False,
        **({"firecrawl": {"requests": firecrawl.requests, "maxRequests": firecrawl.max_requests,
                          "creditsReported": firecrawl.credits_reported, "apiStopped": firecrawl.stopped}}
           if firecrawl is not None else {}),
    })


if __name__ == "__main__":
    main()
