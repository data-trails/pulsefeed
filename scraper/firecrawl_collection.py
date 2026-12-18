"""Bounded opt-in Firecrawl HTML retrieval for isolated recovery trials."""
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from collection import record_issue

API_URL = "https://api.firecrawl.dev/v2/scrape"
MAX_HTML = 5 * 1024 * 1024
MAX_RESPONSE = 8 * 1024 * 1024


class FirecrawlRecovery:
    """One request per exact URL, shared hard request limit, no retries."""

    def __init__(self, api_key, max_requests=5):
        if not api_key or not api_key.strip():
            raise ValueError("FIRECRAWL_API_KEY is required for Firecrawl recovery")
        if not 1 <= max_requests <= 10:
            raise ValueError("Firecrawl request limit must be between 1 and 10")
        self._api_key = api_key.strip()
        self.max_requests = max_requests
        self.requests = 0
        self.credits_reported = 0
        self.stopped = False
        self._cache = {}

    def fetch(self, url):
        if url in self._cache:
            value = self._cache[url]
            return self._soup(*value) if value else None
        if self.stopped or self.requests >= self.max_requests:
            record_issue("Firecrawl recovery paused: request limit or API refusal")
            return None
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            record_issue("Firecrawl recovery requires a public HTTP(S) URL")
            return None
        self._cache[url] = None
        self.requests += 1
        try:
            with requests.post(
                API_URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"url": url, "formats": ["html"], "onlyMainContent": False,
                      "proxy": "basic", "maxAge": 0, "timeout": 30000},
                timeout=(10, 45), allow_redirects=False, stream=True,
            ) as response:
                if response.status_code in {401, 402, 403, 429}:
                    self.stopped = True
                if response.status_code != 200:
                    record_issue(f"Firecrawl API HTTP {response.status_code}: {url}")
                    return None
                import json
                chunks, size = [], 0
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size > MAX_RESPONSE:
                        record_issue(f"Firecrawl response exceeds size limit: {url}")
                        return None
                    chunks.append(chunk)
                payload = json.loads(b"".join(chunks))
        except (requests.RequestException, ValueError, TypeError):
            # Do not log raw errors, response bodies or credentials.
            record_issue(f"Firecrawl request or response parsing failed: {url}")
            return None
        if not isinstance(payload, dict) or payload.get("success") is not True:
            record_issue(f"Firecrawl returned an unsuccessful result: {url}")
            return None
        data = payload.get("data")
        if not isinstance(data, dict):
            record_issue(f"Firecrawl response missing page data: {url}")
            return None
        meta = data.get("metadata") or {}
        if not isinstance(meta, dict):
            record_issue(f"Firecrawl response missing page metadata: {url}")
            return None
        credits = meta.get("creditsUsed")
        if isinstance(credits, int) and credits >= 0:
            self.credits_reported += credits
        final = meta.get("url") or meta.get("sourceURL") or url
        # Do not silently accept redirects to a different hostname or non-HTML pages.
        if (meta.get("statusCode") != 200 or not isinstance(final, str)
                or urlparse(final).scheme not in {"http", "https"}
                or (urlparse(final).hostname or "").removeprefix("www.") != parsed.hostname.removeprefix("www.")):
            record_issue(f"Firecrawl page status or destination rejected: {url}")
            return None
        html = data.get("html")
        if not isinstance(html, str) or not html.strip() or len(html.encode()) > MAX_HTML:
            record_issue(f"Firecrawl page HTML missing or too large: {url}")
            return None
        soup = self._soup(html, final)
        title = (meta.get("title") or "").lower() if isinstance(meta.get("title"), str) else ""
        if (any(marker in html.lower() for marker in ("sgcaptcha", "awswaf", "cf-chl-"))
                or any(marker in title for marker in ("access denied", "just a moment", "verify you are human"))):
            record_issue(f"Firecrawl page requires verification; manual review: {url}")
            return None
        self._cache[url] = (html, final)
        return soup

    @staticmethod
    def _soup(html, url):
        soup = BeautifulSoup(html, "lxml")
        soup._source_url = url
        return soup
