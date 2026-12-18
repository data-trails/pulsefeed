"""Bounded OCR of already-downloaded public planning PDFs; never fetch gated pages."""
import hashlib
import json
import re
from urllib.parse import urlparse

import requests
from collection import record_issue
from pdf_cache import PdfCache

API_URL = "https://api.firecrawl.dev/v2/parse"
MAX_PAGES = 3
MAX_REQUESTS = 2
MAX_RESPONSE = 2 * 1024 * 1024
MAX_PDF = 10 * 1024 * 1024


class FirecrawlPdf:
    def __init__(self, api_key, directory=None):
        self._key = (api_key or "").strip()
        self.cache = PdfCache(directory, version="firecrawl-ocr-first-three-v1")
        self.memo = {}
        self.requests = self.recovered = self.cache_hits = self.credits_reported = 0
        self.stopped = False

    def recover(self, raw, url):
        parsed = urlparse(url)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username or parsed.password
                or len(raw) > MAX_PDF or not raw.lstrip().startswith(b"%PDF-")):
            return ""
        digest = hashlib.sha256(raw).hexdigest()
        if digest in self.memo:
            return self.memo[digest]
        attempted = False

        def parse(data):
            nonlocal attempted
            if not self._key or self.stopped or self.requests >= MAX_REQUESTS:
                return ""
            attempted = True
            return self._request(data, url)

        text = self.cache.extract(raw, parse)
        self.memo[digest] = text
        if text:
            self.recovered += 1
            if not attempted:
                self.cache_hits += 1
            print(f"    Firecrawl OCR {'cache hit' if not attempted else 'recovered'} (first {MAX_PAGES} pages at most): {url}", flush=True)
        return text

    def _request(self, raw, url):
        self.requests += 1
        options = {"formats": ["markdown"], "parsers": [
            {"type": "pdf", "mode": "ocr", "maxPages": MAX_PAGES}],
            "timeout": 45000}
        try:
            with requests.post(
                API_URL, headers={"Authorization": f"Bearer {self._key}"},
                files={"file": ("public-planning-record.pdf", raw, "application/pdf"),
                       "options": (None, json.dumps(options), "application/json")},
                timeout=(10, 60), allow_redirects=False, stream=True,
            ) as response:
                if response.status_code in {401, 402, 403, 429}:
                    self.stopped = True
                if response.status_code != 200:
                    record_issue(f"Firecrawl PDF HTTP {response.status_code}: {url}")
                    return ""
                chunks, size = [], 0
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size > MAX_RESPONSE:
                        record_issue(f"Firecrawl PDF response too large: {url}")
                        return ""
                    chunks.append(chunk)
                payload = json.loads(b"".join(chunks))
        except (requests.RequestException, ValueError, TypeError):
            record_issue(f"Firecrawl PDF request failed: {url}")
            return ""
        data = payload.get("data") if isinstance(payload, dict) and payload.get("success") is True else None
        if not isinstance(data, dict):
            record_issue(f"Firecrawl PDF unsuccessful result: {url}")
            return ""
        meta, markdown = data.get("metadata"), data.get("markdown")
        if not isinstance(meta, dict):
            record_issue(f"Firecrawl PDF missing metadata: {url}")
            return ""
        pages, total = meta.get("numPages"), meta.get("totalPages")
        credits = meta.get("creditsUsed")
        if type(credits) is int and credits >= 0:
            self.credits_reported += credits
            if credits > MAX_PAGES:
                self.stopped = True
        if type(pages) is not int or not 1 <= pages <= MAX_PAGES:
            self.stopped = True
            record_issue(f"Firecrawl PDF page count invalid: {url}")
            return ""
        if not isinstance(markdown, str) or not markdown.strip():
            record_issue(f"Firecrawl PDF no text: {url}")
            return ""
        if type(total) is not int or total > pages:
            record_issue(f"Firecrawl PDF OCR limited to first {pages} pages: {url}")
        # Remove markdown heading markers, retaining numbered agenda lines.
        return re.sub(r"(?m)^\s*#{1,6}[ \t]+", "", markdown)

    def summary(self):
        return {"requests": self.requests, "recoveredDocuments": self.recovered,
                "cacheHits": self.cache_hits, "creditsReported": self.credits_reported,
                "pageBudget": MAX_REQUESTS * MAX_PAGES, "stopped": self.stopped}
