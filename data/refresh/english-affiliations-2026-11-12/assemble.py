#!/usr/bin/env python3
"""Join source lookup ledgers into durable per-paper/per-author evidence records."""
import collections,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[3]; OUT=ROOT/'data/refresh/english-affiliations-2026-11-12'
def read(name): return [json.loads(x) for x in (OUT/name).open()]
papers=read('papers.jsonl'); unpay=read('unpaywall-index.jsonl'); cr=read('crossref-index.jsonl'); pdf=read('pdf-fetch.jsonl'); drafts=read('pdf-extraction-drafts.jsonl')
u={x.get('openalex_id'):x for x in unpay}; c={x.get('openalex_id'):x for x in cr}; f={x.get('paper'):x for x in pdf}; d={x.get('openalex_id'):x for x in drafts}
for p in papers:
 oid=p['openalex_id']; x=u.get(oid); y=c.get(oid); z=f.get(oid); q=d.get(oid)
 p['unpaywall']={'status':((x.get('status') or 'queried') if x else ('not_queried_no_doi' if not p.get('doi') else 'not_queried_priority_scope')),'oa_status':x.get('oa_status') if x else None,'best_oa_location':x.get('best_oa_location') if x else None,'oa_locations':x.get('oa_locations',[]) if x else []}
 if y:
  p['crossref']={k:y.get(k) for k in ('status','http','crossref_work_url','title','author_count','staged_author_count','byline_aligned')}
  for a in p['authors']:
   if a['status']!='no_paper_specific_affiliation_found': continue
   idx=a['index']; cr_author=(y.get('authors') or [])
   a['crossref_status']=(cr_author[idx].get('status') if y.get('byline_aligned') and idx<len(cr_author) else ('crossref_http_'+str(y['http']) if y.get('http') else y.get('status','crossref_not_found')))
   if a['crossref_status']=='crossref_affiliation_exact_aligned':
    a['crossref_raw_affiliations']=cr_author[idx].get('raw_crossref_affiliations') or []
 else:
  p['crossref']={'status':'not_queried_no_doi' if not p.get('doi') else 'not_queried_priority_scope'}
 p['pdf_retrieval']={'status':z.get('status') if z else ('no_direct_oa_pdf_url' if not any(x.get('pdf_url') for x in p['oa_locations']) else 'not_attempted'),'url':z.get('url') if z else None,'http':z.get('http') if z else None,'reason':z.get('reason') if z else None,'path':z.get('path') if z else None,'sha256':z.get('sha256') if z else None}
 p['pdf_text_extraction']={'status':q.get('paper_status') if q else ('not_retrieved' if not z or z.get('status') not in ('downloaded','downloaded_cached') else 'not_processed'),'image_verified':False,'applied':False}
(OUT/'papers.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in papers))
# summary stats
slot=collections.Counter(a['status'] for p in papers for a in p['authors'])
summary={'scope':{'venues':sorted({p['venue'] for p in papers}),'years':'2016-2025','input':'data/refresh/english-venues-2026-11-12/cache'},'works':len(papers),'author_slots':sum(len(p['authors']) for p in papers),'author_status_counts':dict(slot),'papers_with_unresolved_authors':sum(any(a['status']=='no_paper_specific_affiliation_found' for a in p['authors']) for p in papers),'openalex_resolved_ids':4193,'unpaywall_doi_status_counts':dict(collections.Counter(p['unpaywall'].get('oa_status','not queried') for p in papers if p['unpaywall']['status']=='queried')),'unpaywall_dois_with_best_oa_location':sum(bool(p['unpaywall']['best_oa_location']) for p in papers),'crossref_request_status_counts':dict(collections.Counter('http_'+str(x['http']) if x.get('http') else (x.get('status') or 'ok') for x in cr)),'crossref_byline_aligned':sum(bool(x.get('byline_aligned')) for x in cr),'crossref_exact_aligned_affiliation_slots':sum(a.get('status')=='crossref_affiliation_exact_aligned' for x in cr for a in x.get('authors',[])),'pdf_fetch_status_counts':dict(collections.Counter(x['status'] for x in pdf)),'successful_pdf_files':sum(x['status']=='downloaded' for x in pdf),'pdf_text_extraction_status_counts':dict(collections.Counter(x.get('paper_status','unknown') for x in drafts)),'image_verified_pdfs':0,'applied_pdf_affiliations':0,'live_files_modified':False}
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
