"""Render public JavaScript pages during isolated source trials only."""
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from collection import record_issue


def render_public_page(url):
    if urlparse(url).scheme not in {"http", "https"}:
        record_issue("Browser trial requires an HTTP(S) URL")
        return None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(accept_downloads=False, service_workers="block")
                page = context.new_page()
                page.route("**/*", lambda route: route.abort() if route.request.resource_type in {"image", "media", "font"} else route.continue_())
                response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
                if response is None or response.status != 200:
                    record_issue(f"Browser navigation unavailable: {url}")
                    return None
                # Allow bounded hydration; never solve challenges or authenticate.
                page.wait_for_timeout(2500)
                html = page.content()
                if len(html.encode("utf-8")) > 5 * 1024 * 1024:
                    record_issue(f"Rendered page exceeds size limit: {url}")
                    return None
                soup = BeautifulSoup(html, "lxml")
                title = (soup.title.get_text(" ", strip=True) if soup.title else "").lower()
                if any(marker in html.lower() for marker in ("sgcaptcha", "awswaf", "cf-chl-")) or any(marker in title for marker in ("access denied", "just a moment", "verify you are human")):
                    record_issue(f"Browser verification required; manual review: {url}")
                    return None
                soup._source_url = page.url
                return soup
            finally:
                browser.close()
    except Exception as exc:
        record_issue(f"Browser trial failed for {url}: {type(exc).__name__}: {exc}")
        return None
