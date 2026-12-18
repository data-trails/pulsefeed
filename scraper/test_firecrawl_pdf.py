import json
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from firecrawl_pdf import FirecrawlPdf
import scrape

RAW = b"%PDF-test"
URL = "https://town.example/agenda.pdf"


def response(status=200, pages=1, text="# AGENDA\n1. Site plan review"):
    mock = MagicMock()
    mock.status_code = status
    mock.__enter__.return_value = mock
    mock.iter_content.return_value = [json.dumps({"success": True, "data": {
        "markdown": text, "metadata": {"numPages": pages, "totalPages": pages,
                                         "creditsUsed": pages}}}).encode()]
    return mock


class FirecrawlPdfTests(unittest.TestCase):
    @patch("firecrawl_pdf.requests.post")
    def test_budget_and_content_cache(self, post):
        post.return_value = response()
        with tempfile.TemporaryDirectory() as directory:
            client = FirecrawlPdf("key", directory)
            self.assertIn("Site plan", client.recover(RAW, URL))
            self.assertEqual(client.recover(RAW, URL), client.recover(RAW, URL + "?copy"))
            self.assertTrue(client.recover(RAW + b"2", URL))
            self.assertFalse(client.recover(RAW + b"3", URL))
            self.assertEqual(post.call_count, 2)
            options = json.loads(post.call_args.kwargs["files"]["options"][1])
            self.assertEqual(options["parsers"][0]["maxPages"], 3)
            self.assertFalse(post.call_args.kwargs["allow_redirects"])
            self.assertTrue(FirecrawlPdf(None, directory).recover(RAW, URL))
            self.assertEqual(post.call_count, 2)

    @patch("firecrawl_pdf.requests.post")
    def test_refusal_stops_and_no_key_makes_no_calls(self, post):
        post.return_value = response(402)
        client = FirecrawlPdf("key")
        self.assertFalse(client.recover(RAW, URL))
        self.assertFalse(client.recover(RAW + b"2", URL))
        self.assertFalse(FirecrawlPdf(None).recover(RAW, URL))
        self.assertEqual(post.call_count, 1)

    @patch("firecrawl_pdf.requests.post")
    def test_invalid_pdf_never_sent(self, post):
        self.assertFalse(FirecrawlPdf("key").recover(b"not pdf", URL))
        post.assert_not_called()

    @patch("firecrawl_pdf.requests.post")
    def test_unexpected_page_count_stops(self, post):
        post.return_value = response(pages=4)
        client = FirecrawlPdf("key")
        self.assertFalse(client.recover(RAW, URL))
        self.assertTrue(client.stopped)

    @patch.object(scrape, "fetch_pdf_bytes", return_value=RAW)
    @patch.object(scrape.PDF_CACHE, "extract", return_value="AGENDA\n1. Zoning review")
    @patch.object(scrape.PDF_OCR, "recover")
    def test_local_text_prevents_paid_call(self, recover, extract, fetch):
        self.assertEqual(scrape.parse_pdf_full(URL)["status"], "parsed")
        recover.assert_not_called()

    @patch.object(scrape, "fetch_pdf_bytes", return_value=RAW)
    @patch.object(scrape.PDF_CACHE, "extract", return_value="")
    @patch.object(scrape.PDF_OCR, "recover", return_value="AGENDA\n1. Zoning review")
    def test_blank_pdf_uses_existing_parser(self, recover, extract, fetch):
        result = scrape.parse_pdf_full(URL)
        self.assertEqual(result["status"], "parsed")
        self.assertIn("Zoning", result["items"])
        recover.assert_called_once_with(RAW, URL)
