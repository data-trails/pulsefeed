import unittest
from unittest.mock import patch
import source_recovery as recovery


class RecoveryTests(unittest.TestCase):
    source = {"id": "test", "name": "Test Planning Commission", "url": "https://example.org/old",
              "handler": "rss_html", "endpoints": {"url": "https://example.org/old", "rss": ""}}

    def test_proposal_preserves_identity_and_baseline(self):
        proposal = {"sourceId": "test", "handler": "rss_html", "endpoints": {"url": "https://example.org/new", "rss": ""}}
        result = recovery.validate_proposal(proposal, {"test": self.source})
        self.assertEqual(result["id"], "test")
        self.assertEqual(self.source["endpoints"]["url"], "https://example.org/old")
        self.assertEqual(result["endpoints"]["url"], "https://example.org/new")

    def test_invalid_handler_rejected(self):
        with self.assertRaises(ValueError):
            recovery.validate_proposal({"sourceId": "test", "handler": "manual", "endpoints": {}}, {"test": self.source})

    def test_no_records_not_success(self):
        with patch.object(recovery.scrape, "collect_source", return_value=[]):
            self.assertEqual(recovery.trial(self.source)["reviewStatus"], "no_evidence")

    def test_records_still_require_review(self):
        with patch.object(recovery.scrape, "collect_source", return_value=[{"id": "1", "pdfStatus": "parsed"}]):
            report = recovery.trial(self.source)
            self.assertEqual(report["reviewStatus"], "review_required")
            self.assertEqual(report["parsedDocuments"], 1)

    def test_missing_health_is_not_checked(self):
        self.assertEqual(recovery.health_queue({"test": self.source}, {})[0]["status"], "not_checked")
