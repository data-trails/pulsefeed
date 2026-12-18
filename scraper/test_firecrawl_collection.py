import json
import unittest
from unittest.mock import MagicMock, patch

from collection import begin_source, source_diagnostics
from firecrawl_collection import FirecrawlRecovery
import source_recovery
import scrape
from bs4 import BeautifulSoup


URL = "https://town.example/planning-commission"
HTML = '<main><a href="/planning-commission-minutes-2026-12-01.pdf">December 1, 2026 minutes</a></main>'


def response(status=200, html=HTML, url=URL, success=True):
    mock = MagicMock()
    mock.status_code = status
    mock.__enter__.return_value = mock
    mock.iter_content.return_value = [json.dumps({"success": success, "data": {
        "html": html, "metadata": {"url": url, "statusCode": 200, "creditsUsed": 1}}}).encode()]
    return mock


class FirecrawlTests(unittest.TestCase):
    def setUp(self):
        begin_source()

    @patch("firecrawl_collection.requests.post")
    def test_fetch_bounded_cached_no_redirects(self, post):
        post.return_value = response()
        client = FirecrawlRecovery("test-key", 1)
        self.assertEqual(client.fetch(URL)._source_url, URL)
        self.assertIsNotNone(client.fetch(URL))
        self.assertIsNone(client.fetch(URL + "/other"))
        self.assertEqual(client.requests, 1)
        self.assertEqual(client.credits_reported, 1)
        post.assert_called_once()
        args = post.call_args.kwargs
        self.assertEqual(args["json"]["formats"], ["html"])
        self.assertEqual(args["json"]["proxy"], "basic")
        self.assertFalse(args["allow_redirects"])

    @patch("firecrawl_collection.requests.post")
    def test_rate_limit_stops_other_requests(self, post):
        post.return_value = response(429)
        client = FirecrawlRecovery("test-key", 5)
        self.assertIsNone(client.fetch(URL))
        self.assertIsNone(client.fetch(URL + "/other"))
        self.assertTrue(client.stopped)
        post.assert_called_once()

    @patch("firecrawl_collection.requests.post")
    def test_rejects_foreign_redirect_and_verification(self, post):
        post.side_effect = [response(url="https://other.example/archive"), response(html="<html>cf-chl-</html>")]
        client = FirecrawlRecovery("test-key", 3)
        self.assertIsNone(client.fetch(URL))
        self.assertIsNone(client.fetch(URL + "/other"))
        self.assertEqual(client.requests, 2)
        self.assertTrue(source_diagnostics()["issues"])

    def test_missing_key_and_invalid_limit(self):
        for key, count in (("", 5), ("key", 0), ("key", 11)):
            with self.assertRaises(ValueError):
                FirecrawlRecovery(key, count)

    @patch.object(scrape, "collect_source")
    def test_fallback_only_on_zero_records(self, collect):
        source = {"id": "trial"}
        client = FirecrawlRecovery("test-key")
        collect.side_effect = [[], [{"id": "document", "pdfStatus": "parsed"}]]
        result = source_recovery.trial(source, firecrawl=client)
        self.assertEqual(result["reviewStatus"], "review_required")
        self.assertEqual(result["firecrawl"]["status"], "records_found")
        self.assertEqual(collect.call_args.kwargs["html_fetcher"], client.fetch)
        collect.reset_mock(side_effect=True)
        collect.return_value = [{"id": "baseline"}]
        result = source_recovery.trial(source, firecrawl=client)
        self.assertEqual(result["firecrawl"]["status"], "skipped_records_present")
        collect.assert_called_once()

    @patch.object(scrape, "collect_source")
    def test_access_restriction_skips_fallback(self, collect):
        from collection import record_issue
        def blocked(*args, **kwargs):
            record_issue("403 Client Error")
            return []
        collect.side_effect = blocked
        result = source_recovery.trial({"id": "trial"}, firecrawl=FirecrawlRecovery("test-key"))
        self.assertEqual(result["firecrawl"]["status"], "skipped_access_restriction")
        collect.assert_called_once()

    @patch.object(scrape, "is_within_window", return_value=True)
    @patch.object(scrape, "parse_pdf_full", return_value={"status":"parsed", "items":"", "parcels":[], "doc_type":"Minutes"})
    def test_existing_collector_validates_firecrawl_html(self, pdf, window):
        soup = BeautifulSoup(HTML, "lxml")
        soup._source_url = URL
        items = scrape.collect_source({"id": "trial", "county": "Allegan", "name": "Test",
            "handler": "rss_html", "endpoints": {"url": URL, "rss": ""}}, html_fetcher=lambda url: soup)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["date"], "2026-12-01")
        self.assertEqual(items[0]["pdfStatus"], "parsed")
        self.assertEqual(items[0]["docType"], "Minutes")


if __name__ == "__main__":
    unittest.main()
