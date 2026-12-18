"""Scoped discovery for the twelve December 2026 municipal archive repairs.
Dates taken from archive context are hints; PDF heading validation owns final dates.
"""
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse, unquote
from collection import parse_date, document_link, PC

REPAIRED = {"ALG-CHES-TWP-PC", "ALG-FILL-TWP-PC", "ALG-GANG-TWP-PC",
 "ALG-HEAT-TWP-PC", "ALG-MONT-TWP-PC", "ALG-SAUG-TWP-PC", "ALG-VALL-TWP-PC",
 "OTT-BLEN-TWP-PC", "OTT-GRHV-TWP-PC", "OTT-POLK-TWP-PC", "OTT-ROBI-TWP-PC",
 "OTT-TALL-TWP-PC"}

def archive_candidates(soup, url, sid, now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = max(datetime(now.year, 1, 1, tzinfo=timezone.utc), now-timedelta(days=91))
    short = sid.split('-')[1]
    found = {}
    for a in soup.find_all(['a','option']):
        href = a.get('href') or a.get('value') or ''
        if not document_link(href) or a.find_parent(['nav','header','footer']):
            continue
        full = urljoin(url, href)
        if urlparse(full).netloc.lower().removeprefix('www.') != urlparse(url).netloc.lower().removeprefix('www.'):
            continue
        label = a.get_text(' ',strip=True)
        filename = unquote(urlparse(full).path.rsplit('/',1)[-1])
        heads = [(h.name,h.get_text(' ', strip=True)) for h in a.find_all_previous(['h1','h2','h3','h4','h5','h6','strong'], limit=20)]
        if short == 'CHES':
            scoped = a.name=='option' and bool(re.search(r'PC20\d{2}-\d{4}',filename,re.I))
        elif short == 'VALL':
            scoped = a.name=='option' and '/pcminutes/' in urlparse(full).path.lower()
        elif short == 'TALL':
            scoped = next((t for n,t in heads if n=='strong' and t in ('Planning Commission','Board','Zoning Board of Appeals')), '')=='Planning Commission'
        elif short in {'BLEN','POLK','SAUG','MONT','FILL'}:
            levels = {'BLEN':'h2','POLK':'h2','SAUG':'h3','MONT':'h3','FILL':'h3'}
            heading = next((t for n,t in heads if n==levels[short]),'')
            scoped = bool(re.search(r'planning commission',heading,re.I))
        else:
            scoped = short in {'GANG','HEAT','GRHV','ROBI'}
            if short=='GANG' and 'planning-commission-meeting-minutes' not in url:
                scoped=bool(re.search(r'agenda',label+' '+filename,re.I))
        if not scoped: continue
        row = a.find_parent('tr')
        row_label = row.get_text(' ',strip=True) if row and short=='GRHV' else ''
        if short=='GRHV' and ('cancel' in row_label.lower() or 'joint' in row_label.lower()):continue
        if short=='HEAT' and not (PC.search(filename) or 'plannning-commission' in filename.lower()): continue
        heading_year = next((re.search(r'\b20\d{2}\b',t).group() for n,t in heads if re.fullmatch(r'20\d{2}(?: Planning Commission Minutes| Meeting Minutes)?',t)), '')
        if short=='GRHV' and row:
            # Elementor uses year accordion headings; find table's nearest year title.
            table=row.find_parent('table')
            prev=table.find_previous(string=re.compile(r'^\s*20\d{2}\s*$')) if table else None
            heading_year=str(prev).strip() if prev else heading_year
        upload=re.search(r'/uploads/(20\d{2})/\d{2}/',full)
        year=heading_year or (upload.group(1) if upload else '')
        if short=='MONT':
            m=re.search(r'P\d{1,2}-(\d{2})\.pdf',filename,re.I)
            year='20'+m.group(1) if m else year
        date=parse_date(re.sub(r',(?=\d)', ', ', label))
        month_day=re.search(r'\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b',row_label or label,re.I)
        if not date and month_day and year:
            date=parse_date(f'{month_day[1]} {month_day[2]} {year}')
        if not date: date=parse_date(filename)
        if not date:
            compact=re.search(r'(?<!\d)(\d{2})(\d{2})(20\d{2})(?!\d)',filename)
            if compact:date=parse_date(f'{compact[3]}-{compact[1]}-{compact[2]}')
        if short=='GRHV' and not date and month_day and year:
            date=parse_date(f'{month_day[1]} {month_day[2]} {year}')
        if short=='CHES':
            m=re.search(r'PC(20\d{2})-(\d{2})(\d{2})',filename,re.I)
            if m: date=parse_date('-'.join(m.groups()))
        if not date:
            # Month-only archives (Valley/Polkton): only fetch months intersecting window.
            m=re.search(r'(20\d{2})_(\d{2})PC',filename,re.I)
            if m: date=parse_date(f'{m[1]}-{m[2]}-01')
            else:
                m=re.search(r'\b([A-Za-z]+) (20\d{2})\b',label)
                if m: date=parse_date(f'{m[1]} 1 {m[2]}')
        if not date:continue
        if date + timedelta(days=31 if short in {'VALL','POLK'} else 0)<cutoff or date>now+timedelta(days=365):continue
        # Exclude non-meeting planning documents and unrelated draft maps.
        if not (re.search(r'\b(?:agenda|packet|minutes|mins|meeting|draft)\b',label+' '+filename,re.I) or date or a.name=='option'):continue
        found[full]=(date,label)
    return found

def validate_document(text, municipality):
    """Require identifiable planning body and actual meeting date in PDF heading."""
    head=' '.join(text[:900].split())
    opening=' '.join([line for line in text.splitlines() if line.strip()][:8])
    if not re.search(r'planning\s+(?:commission|board)|\bP\s*\.?\s*C\.?\b',opening,re.I):return None
    if re.match(r'[^.]{0,100}(?:township board|board of trustees|zoning board of appeals)',head,re.I):return None
    if not re.search(r'planning\s+(?:commission|board)|\bP\s*\.?\s*C\.?\b',head,re.I):return None
    # Require local unit name, not simply a mention of planning in another board's minutes.
    if municipality not in {'Valley','Blendon'} and not re.search(r'\b'+re.escape(municipality)+r'\b',head,re.I):return None
    dates=[]
    # Parse dates appearing in heading order, avoiding approval dates in later text.
    for line in text.splitlines()[:18]:
        if re.match(r'[^a-z]*(?:approval of|approved|prior minutes|previous minutes)',line,re.I):continue
        dt=parse_date(re.sub(r',(?=\d)', ', ', line))
        if dt:dates.append(dt)
    return dates[0] if dates else None
