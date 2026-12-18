"""Compare public WordPress media candidates with the published feed."""
import argparse
from datetime import date, timedelta
import io
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

import pdfplumber
import requests

from collection import parse_date
from source_workbook import REGISTRY, ROOT, atomic_json

CANDIDATE = re.compile(r'planning[\s_-]*(?:commission|board)|\bpc\b|\bjoint[\s_-]+meeting', re.I)
PLANNING_BODY = re.compile(r"planning[\s_-]+(?:commission|board)", re.I)
DOCUMENT = re.compile(r'\bagenda\b|\bminutes\b|\bpacket\b|\bnotice\b', re.I)
MONTHS = 'January February March April May June July August September October November December'.split()


def compare_document(header, current, start, end):
    # Limit matching to the heading so references to earlier meetings cannot supply the date.
    heading = '\n'.join(line for line in header.splitlines() if line.strip())
    heading = re.split(r'(?m)^\s*1[.)]\s|\bcalled the meeting to order\b', heading, maxsplit=1, flags=re.I)[0][:650]
    meeting_date = parse_date(heading)
    body = PLANNING_BODY.search(heading)
    kind = DOCUMENT.search(heading)
    if not heading:
        return {'status': 'needs_ocr'}
    if not (body and kind and meeting_date):
        return {'status': 'manual_review'}
    day = meeting_date.date()
    result = {'meetingDate': day.isoformat(), 'documentType': kind.group().title(),
              'jointMeeting': bool(re.search(r'\bjoint\s+meeting', heading, re.I))}
    if day < start or day > end:
        return result | {'status': 'outside_window'}
    if current is None:
        return result | {'status': 'missing'}
    title = current.get('title', '')
    titled_date = parse_date(title)
    has_wrong_month = any(
        month != MONTHS[day.month - 1] and re.search(rf'\b{month}\b', title, re.I)
        for month in MONTHS
    )
    mismatch = (current.get('date') != day.isoformat() or
                (titled_date is not None and titled_date.date() != day) or has_wrong_month)
    return result | {'status': 'metadata_mismatch' if mismatch else 'captured', 'feedTitle': title,
                     'feedDate': current.get('date')}


def read_header(url):
    with requests.get(url, stream=True, timeout=15) as response:
        response.raise_for_status()
        data = io.BytesIO()
        for chunk in response.iter_content(64 * 1024):
            data.write(chunk)
            if data.tell() > 10 * 1024 * 1024:
                raise ValueError('PDF exceeds 10 MiB trial limit')
    data.seek(0)
    with pdfplumber.open(data) as pdf:
        return pdf.pages[0].extract_text() or ''


def audit(source, feed, end):
    start = end - timedelta(days=90)
    endpoint = urljoin(source['url'], '/wp-json/wp/v2/media')
    host = urlsplit(endpoint).netloc
    params = {'after': f'{start}T00:00:00', 'per_page': 100,
              '_fields': 'id,date,modified,source_url,title,mime_type'}
    report = {'sourceId': source['id'], 'endpoint': endpoint, 'windowStart': str(start),
              'asOf': str(end), 'records': [], 'issues': [], 'pdfsListed': 0}
    captured = {item['link']: item for item in feed if item.get('sourceId') == source['id']}
    for page in range(1, 11):
        try:
            query = params if page == 1 else params | {'page': page}
            response = requests.get(endpoint, params=query, timeout=15)
            response.raise_for_status()
            rows = response.json()
            if not isinstance(rows, list):
                raise ValueError('Expected a media array')
        except (requests.RequestException, ValueError) as error:
            report['issues'].append(f'Media page {page}: {error}')
            break
        pdfs = [row for row in rows if row.get('mime_type') == 'application/pdf'
                and row['date'][:10] <= end.isoformat()]
        report['pdfsListed'] += len(pdfs)
        for row in pdfs:
            url = row['source_url']
            parsed = urlsplit(url)
            if parsed.scheme != 'https' or parsed.netloc != host:
                continue
            title = row['title']['rendered']
            if not CANDIDATE.search(f'{title} {parsed.path.rsplit("/", 1)[-1]}'):
                continue
            record = {'url': url, 'mediaTitle': title, 'uploadedAt': row['date']}
            try:
                record.update(compare_document(read_header(url), captured.get(url), start,
                                               end + timedelta(days=30)))
            except Exception as error:
                record.update(status='extraction_error', issue=str(error))
            report['records'].append(record)
        if page >= int(response.headers.get('X-WP-TotalPages', page)):
            break
    else:
        report['issues'].append('Stopped at the ten-page audit limit')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', action='append', required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--as-of', type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output == ROOT or any((ROOT / name) in (output, *output.parents) for name in ('public', 'config')):
        parser.error('Audit output must be outside public and config')
    sources = {entry['id']: entry for entry in json.loads(REGISTRY.read_text())}
    if unknown := set(args.source) - sources.keys():
        parser.error(f'Unknown source IDs: {", ".join(sorted(unknown))}')
    feed = json.loads((ROOT / 'public/feed.json').read_text())
    atomic_json(output / 'wordpress-audit.json', [audit(sources[key], feed, args.as_of) for key in args.source])


if __name__ == '__main__':
    main()
