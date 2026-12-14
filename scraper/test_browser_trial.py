import unittest
from unittest.mock import patch
import scrape


class BrowserTrialTests(unittest.TestCase):
    source = {"handler": "candidate", "endpoints": {}, "url": "https://example.org/planning-commission"}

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
