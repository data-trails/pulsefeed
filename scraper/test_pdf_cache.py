import tempfile
import unittest
from unittest.mock import Mock
from pdf_cache import PdfCache


class PdfCacheTests(unittest.TestCase):
    def test_persistent_hit_and_changed_content(self):
        with tempfile.TemporaryDirectory() as directory:
            parser = Mock(side_effect=lambda raw: raw.decode())
            self.assertEqual(PdfCache(directory).extract(b"first", parser), "first")
            self.assertEqual(PdfCache(directory).extract(b"first", parser), "first")
            self.assertEqual(PdfCache(directory).extract(b"revised", parser), "revised")
            self.assertEqual(parser.call_count, 2)

    def test_empty_extraction_retried(self):
        with tempfile.TemporaryDirectory() as directory:
            parser = Mock(side_effect=["", "recovered"])
            cache = PdfCache(directory)
            self.assertEqual(cache.extract(b"document", parser), "")
            self.assertEqual(cache.extract(b"document", parser), "recovered")

    def test_isolated_cache_disabled(self):
        parser = Mock(return_value="text")
        cache = PdfCache(None)
        cache.extract(b"document", parser)
        cache.extract(b"document", parser)
        self.assertEqual(parser.call_count, 2)
