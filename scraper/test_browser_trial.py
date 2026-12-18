import unittest
from unittest.mock import patch
import scrape


class BrowserTrialTests(unittest.TestCase):
    source = {"handler": "candidate", "endpoints": {}, "url": "https://example.org/planning-commission"}

    def setUp(self):
        scrape.begin_source()

    def test_denied_source_is_not_retried_in_browser(self):
        def denied(*args, **kwargs):
            scrape.record_issue("HTTP 403 Forbidden")
            return []
        with patch.object(scrape, "scrape_rss", return_value=[]), patch.object(scrape, "scrape_html_source", side_effect=denied) as collect:
            self.assertEqual(scrape.collect_source(self.source, browser_trial=True), [])
            collect.assert_called_once()

    def test_only_fallback_when_enabled_and_no_html_records(self):
        with patch.object(scrape, "scrape_rss", return_value=[]), patch.object(scrape, "scrape_html_source", side_effect=[[], [{"id": "browser"}]]) as collect:
            self.assertEqual(scrape.collect_source(self.source, browser_trial=True), [{"id": "browser"}])
            self.assertEqual(collect.call_count, 2)
            self.assertTrue(collect.call_args.kwargs["browser"])

    def test_regular_collection_does_not_render(self):
        with patch.object(scrape, "scrape_rss", return_value=[]), patch.object(scrape, "scrape_html_source", return_value=[]) as collect:
            self.assertEqual(scrape.collect_source(self.source), [])
            self.assertEqual(collect.call_count, 1)

    def test_existing_html_results_do_not_trigger_browser(self):
        with patch.object(scrape, "scrape_rss", return_value=[]), patch.object(scrape, "scrape_html_source", return_value=[{"id": "html"}]) as collect:
            self.assertEqual(scrape.collect_source(self.source, browser_trial=True), [{"id": "html"}])
            self.assertEqual(collect.call_count, 1)
