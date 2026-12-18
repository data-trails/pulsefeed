import unittest
from unittest.mock import patch
from bs4 import BeautifulSoup
import scrape


class ParkCancellationTests(unittest.TestCase):
    @patch.object(scrape, "is_within_window", return_value=True)
    @patch.object(scrape, "parse_pdf_full", return_value={"items": "", "parcels": [], "doc_type": "Agenda", "status": "parsed"})
    def test_canceled_joint_meeting_rows_are_excluded(self, parse, window):
        soup = BeautifulSoup("""<h2>Planning Commission</h2><table>
          <tr><td>10/15/26 Joint Meeting - CANCELED</td><td>
            <a href="PC-agenda-10-15-2026.pdf">Agenda</a>
            <a href="PC-packet-10-8-2026.pdf">Packet</a></td></tr>
          <tr><td>10/22/26 Regular Meeting</td><td>
            <a href="PC-agenda-10-22-2026.pdf">Agenda</a></td></tr>
        </table>""", "lxml")
        soup._source_url = "https://parktownship.org/planning_commission.php"
        source = {"id": "OTT-PARK-TWP-PC", "county": "Ottawa",
                  "name": "Park Township Planning Commission", "url": soup._source_url}
        items = scrape.scrape_html_source(source, set(), fetch_page=lambda url: soup)
        self.assertEqual([item["date"] for item in items], ["2026-10-22"])
        parse.assert_called_once()
