# Municipal coverage baseline for December 15, 2026

Baseline is main at `6953c0f`, with the source status snapshot from 08:27 UTC. The workbook and registry have 52 active-scope entries, 36 automated, 5 manual and 11 pending. The collector reported 3 collected, 8 partial, 8 errors and 17 no matches among automated entries. The [52-row baseline](municipal-coverage-baseline.csv) preserves per-source diagnostics and trial counts. Blank coverage percentages indicate that the independent denominator is outstanding. Configured public URLs are registry values and still require independent confirmation for sources without evidence.

| Source | Before in main feed | Isolated archive test | Remaining work |
| --- | ---: | ---: | --- |
| Holland Charter Township | 1 | 6 parsed | Official agenda/minutes archive moved to DOCman PDF links. Independently visible HTML packets include December 1 and need a separate collector. Calendar and notices are open. |
| Spring Lake Township | 0 | 6 parsed | Official township category contains three agendas and three minutes for September 16, October 21 and November 18. Calendar and public notices are open. |
| Olive Township | 4 | 3 parsed from proposed archive | Three minutes are additional to the existing feed. Retain notices from the old source while developing a combined collection strategy. |
| Hopkins Township | 0 | 0 | Proposed planning page timed out. Board archive search produced Township Board documents, which need to be excluded from the PC baseline. |
| Coopersville | 2 | 0 | Mixed archive requires section/date validation and independent count. |
| Hudsonville | 0 | Pending isolated trial | Verify official dedicated archive and compare links against the current feed. |

The trial counts measure archive recovery only. A full 90-day coverage result requires types, dates, and links independently confirmed from official archive pages, notices and calendars. A successful request and a zero-match result are evidence of execution only.

## Evidence and maintenance

- [Holland agendas](https://hct.holland.mi.us/planning-commission-agendas/), [minutes](https://hct.holland.mi.us/planning-commission-minutes/), and [HTML packets](https://hct.holland.mi.us/planning-commission-packets/).
- [Spring Lake Township Planning Commission](https://www.springlaketwp.org/AgendaCenter/Township-Planning-Commission-10). The shared portal also has Village records. Use the township category.
- [Olive Township Planning Commission](https://olivetownship-mi.gov/planning-commission/) and [official notices](https://olivetownship-mi.gov/announcements/).
- [Hopkins board archive](https://www.hopkinstownship.org/board-minutes/) and [planning page](https://www.hopkinstownship.org/planning-and-zoning/).

Run source recovery outside the published data directory. Check the official document header and URL against the proposed source ID. Compare document type, meeting date, and municipality before editing the workbook and regenerating the registry. Retain endpoint IDs for relocated equivalents.

Targeted Firecrawl discovery for Hopkins used two credits. Daily collection keeps the existing GitHub Actions and Netlify split and adds no paid service. Actual monthly spend depends on account usage; this audit did not confirm billing totals.
