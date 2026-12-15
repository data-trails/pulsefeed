from datetime import date
import unittest

from wordpress_audit import compare_document


class WordpressAuditTest(unittest.TestCase):
    start = date(2026, 9, 16)
    end = date(2026, 12, 15)

    def check(self, heading, current=None):
        return compare_document(heading, current, self.start, self.end)

    def test_agendas(self):
        for heading in (
            'AGENDA\nCITY OF COOPERSVILLE\nREGULAR MEETING OF THE PLANNING COMMISSION\nNovember 16, 2026',
            'AGENDA\nSPECIAL JOINT MEETING\nCITY COUNCIL AND PLANNING COMMISSION\nDecember 14, 2026',
        ):
            with self.subTest(heading=heading):
                self.assertEqual(self.check(heading)['status'], 'missing')

    def test_month_in_feed_title_conflicts_with_document_date(self):
        heading = 'AGENDA\nPLANNING COMMISSION\nOctober 19, 2026'
        feed = {'title': 'November Planning Commission Agenda', 'date': '2026-10-19'}
        self.assertEqual(self.check(heading, feed)['status'], 'metadata_mismatch')

    def test_meeting_date_controls_scope(self):
        heading = 'MINUTES\nPLANNING COMMISSION\nSeptember 2, 2026'
        self.assertEqual(self.check(heading)['status'], 'outside_window')

    def test_empty_header_reports_ocr_needed(self):
        self.assertEqual(self.check('')['status'], 'needs_ocr')

    def test_previous_meeting_in_agenda_body_is_ignored(self):
        heading = 'AGENDA\nPLANNING COMMISSION\n1. Approval of minutes of September 2, 2026'
        self.assertEqual(self.check(heading)['status'], 'manual_review')

    def test_other_joint_meeting_requires_review(self):
        heading = 'AGENDA\nJOINT MEETING OF CITY COUNCIL AND DDA\nDecember 14, 2026'
        self.assertEqual(self.check(heading)['status'], 'manual_review')
