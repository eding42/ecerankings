#!/usr/bin/env python3
"""Screen acquired PDF files against staged title/byline and preserve version provenance."""
import collections, hashlib, json, pathlib, re, sys, unicodedata
ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.tmp' / 'english-pdf-tools'))
import fitz

papers = {p['openalex_id']: p for p in (json.loads(x) for x in (OUT/'papers.jsonl').open())}
unpay = {x.get('openalex_id'): x for x in (json.loads(line) for line in (OUT/'unpaywall-index.jsonl').open())}
records = []
for x in json.load((OUT/'downloaded-pdfs.json').open())['files']:
    records.append({**x, 'version': None, 'origin_ledger': 'downloaded-pdfs.json'})
for x in (json.loads(line) for line in (OUT/'continuation-pdf-fetch.jsonl').open()):
    if x.get('status') == 'downloaded':
        records.append({**x, 'version': None, 'origin_ledger': 'continuation-pdf-fetch.jsonl'})

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+',' ',s).strip()
def tokens(s): return set(norm(s).split())

seen = set(); output=[]
for r in records:
    path = OUT / r.get('path','')
    sha = r.get('sha256')
    if not path.is_file() or not sha or sha in seen: continue
    seen.add(sha)
    p = papers.get(r.get('paper') or r.get('openalex_id'))
    if not p: continue
    oa = unpay.get(p['openalex_id']) or {}
    for loc in oa.get('oa_locations') or []:
        if r.get('url') in (loc.get('url'), loc.get('url_for_pdf'), loc.get('url_for_landing_page')):
            r['version'] = loc.get('version')
            r['repository'] = loc.get('repository_institution')
            r['license'] = loc.get('license')
            break
    try:
        doc = fitz.open(path)
        first = '\n'.join(doc[i].get_text() for i in range(min(3,len(doc))))
        metadata = doc.metadata or {}
        pages = len(doc)
        err = None
    except Exception as e:
        first=''; metadata={}; pages=0; err=type(e).__name__
    expected_title = p.get('title') or ''
    tt=tokens(expected_title); ft=tokens(first)
    title_ratio=(len(tt & ft)/len(tt)) if tt else 0
    byline=[]
    for a in p.get('authors',[]):
        name=a.get('name') or ''
        parts=[z for z in norm(name).split() if len(z)>1]
        matched=bool(parts and parts[-1] in ft and (len(parts)==1 or parts[0] in ft))
        byline.append({'name':name,'first_page_text_match':matched})
    placeholder=title_ratio < 0.18 or pages < 2
    likely_article=(title_ratio >= 0.45 and any(z['first_page_text_match'] for z in byline))
    output.append({'openalex_id':p['openalex_id'],'doi':p.get('doi'),'expected_title':expected_title,'pdf_path':r['path'],'sha256':sha,'url':r.get('url'),'source_version':r.get('version'),'pages':pages,'pdf_metadata':{k:metadata.get(k) for k in ('title','author','subject','keywords','creationDate','modDate')},'title_token_overlap_ratio':round(title_ratio,3),'byline_first_page_matches':byline,'classification':'article_pdf_candidate' if likely_article and not placeholder else ('placeholder_or_wrong_document' if placeholder else 'title_match_byline_unconfirmed'),'parse_error':err,'affiliation_evidence_applied':False,'image_verified':False})
(OUT/'pdf-content-audit.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in output))
print('unique audited files',len(output),'classifications',dict(collections.Counter(x['classification'] for x in output)))
print('placeholders:')
for x in output:
    if x['classification']=='placeholder_or_wrong_document': print(x['doi'],x['pdf_path'],x['expected_title'][:70],x['pdf_metadata'].get('title'))
