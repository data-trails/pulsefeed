"""Assess health and trial proposed municipal endpoints without publishing data."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

import scrape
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


def trial(source, browser=False):
    begin_source()
    try:
        items = scrape.collect_source(source, browser_trial=browser)
    except Exception as exc:
        record_issue(f"Trial failed: {type(exc).__name__}: {exc}")
        items = []
    diagnostics = source_diagnostics()
    parsed = sum(i.get("pdfStatus") == "parsed" for i in items)
    return {"itemsFound": len(items), "parsedDocuments": parsed,
            "diagnostics": diagnostics,
            "records": [{k: i.get(k) for k in ("id", "title", "date", "link", "docType", "pdfStatus")} for i in items],
            "reviewStatus": "review_required" if items else "no_evidence"}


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--source", action="append")
    parser.add_argument("--queue-only", action="store_true")
    args = parser.parse_args()
    out = args.output_dir.resolve()
    if out == ROOT or (ROOT / "public") in (out, *out.parents) or (ROOT / "config") in (out, *out.parents):
        parser.error("Recovery output must be outside public and config")
    sources = {s["id"]: s for s in json.loads(REGISTRY.read_text())}
    health_path = ROOT / "public/source-status.json"
    health = json.loads(health_path.read_text()) if health_path.exists() else {}
    proposals = json.loads((ROOT / "config/source-recovery-candidates.json").read_text())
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
                            "proposal": proposal, **trial(source, args.browser)})
    atomic_json(out / "recovery-report.json", {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "baselineCheckedAt": health.get("checkedAt"),
        "queue": health_queue(sources, health), "trials": reports,
        "automaticPromotion": False,
    })


if __name__ == "__main__":
    main()
