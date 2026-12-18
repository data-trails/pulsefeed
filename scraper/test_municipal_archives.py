import unittest
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from municipal_archives import archive_candidates, validate_document

NOW=datetime(2026,12,18,tzinfo=timezone.utc)
class ArchiveTests(unittest.TestCase):
    def test_dropdowns(self):
        for sid, html in [('ALG-CHES-TWP-PC','<select><option value="minutes/PC2026-1109.pdf">Nov</option><option value="minutes/TB2026-1109.pdf">Nov</option></select>'),('ALG-VALL-TWP-PC','<select><option value="PCMinutes/2026_11PC.pdf">Nov</option><option value="BMinutes/2026_11.pdf">Nov</option></select>')]:
            self.assertEqual(len(archive_candidates(BeautifulSoup(html,'html.parser'),'https://example.gov/',sid,NOW)),1)
    def test_mixed_archive(self):
        html='<h2>Board of Trustees Meetings & Minutes</h2><h3>Minutes</h3><a href="/uploads/2026/11/board.pdf">November 12</a><h2>Planning Commission Meetings & Minutes</h2><h3>Minutes</h3><a href="/uploads/2026/11/pc.pdf">November 18 Special</a><h2>Zoning Board of Appeals</h2><a href="/uploads/2026/11/zba.pdf">November 22</a>'
        c=archive_candidates(BeautifulSoup(html,'html.parser'),'https://example.gov/','OTT-BLEN-TWP-PC',NOW)
        self.assertEqual(list(c),['https://example.gov/uploads/2026/11/pc.pdf'])
    def test_generic_packet(self):
        html='<h2>2026</h2><table><tr><td>November 16 Meeting</td><td><a href="/uploads/2026/11/packet.pdf">Agenda/Packet</a></td></tr></table>'
        c=archive_candidates(BeautifulSoup(html,'html.parser'),'https://example.gov/','OTT-GRHV-TWP-PC',NOW)
        self.assertEqual(next(iter(c.values()))[0].day,16)
    def test_document_identity_and_date(self):
        self.assertEqual(validate_document('Heath Township Planning Commission\nOctober 2026\nMet October 20, 2026\nMinutes','Heath').day,20)
        self.assertIsNone(validate_document('Township Board Meeting\nOctober 20, 2026\nPlanning Commission update','Heath'))
        self.assertIsNone(validate_document('Wrong Township Planning Commission\nOctober 20, 2026','Heath'))
    def test_month_only(self):
        html='<h2>Planning Commission</h2><h5>2026</h5><a href="/?download=2236">October 2026 Planning Commission Meeting</a>'
        self.assertEqual(len(archive_candidates(BeautifulSoup(html,'html.parser'),'https://example.gov/','OTT-POLK-TWP-PC',NOW)),1)

if __name__=='__main__':unittest.main()
