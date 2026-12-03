#!/usr/bin/env python3
"""Reproducible public affiliation-evidence discovery for staged English venues."""
import collections, hashlib, json, os, pathlib, time, urllib.parse, urllib.request, urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[3]
STAGE=ROOT/'data/refresh/english-venues-2026-11-12/cache'
OUT=ROOT/'data/refresh/english-affiliations-2026-11-12'
MAILTO=os.environ.get('CROSSREF_MAILTO','mailto@example.com')
def key():
 p=ROOT/'.env'
 if p.exists():
  for line in p.read_text().splitlines():
   if line.startswith('OPENALEX_API_KEY='): return line.split('=',1)[1].strip().strip("\"'")
 return None
def load():
 works=[]
 for p in sorted(STAGE.glob('*/*/works.jsonl')):
  for line in p.open():
   w=json.loads(line); w['_venue']=p.parts[-3]; w['_year']=int(p.parts[-2]); works.append(w)
 return works
def req(ids, n):
 params={'filter':'ids.openalex:'+'|'.join(x.rstrip('/').split('/')[-1] for x in ids),'per-page':str(len(ids)),'select':'id,doi,title,publication_year,authorships,locations,best_oa_location,open_access'}
 url='https://api.openalex.org/works?'+urllib.parse.urlencode(params,safe=':|,')+'&mailto='+MAILTO
 h={'User-Agent':'ECERankings public affiliation evidence discovery'}
 if key(): h['Authorization']='Bearer '+key()
 for attempt in range(5):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=60) as r: b=r.read()
   (OUT/'openalex'/f'batch-{n:04d}.json').write_bytes(b)
   return json.loads(b)
  except Exception as e:
   if attempt==4: return {'error':type(e).__name__+': '+str(e)}
   time.sleep(2**attempt)
def main():
 works=load(); byid={w.get('id'):w for w in works if w.get('id')}; unique=list(byid)
 print('staged works',len(works),'unique OA ids',len(unique),'key available',bool(key()),flush=True)
 rich={}
 for i in range(0,len(unique),50):
  batch=unique[i:i+50]; result=req(batch,i//50)
  if result.get('error'):
   (OUT/'openalex'/f'batch-{i//50:04d}.error.json').write_text(json.dumps(result))
   continue
  for x in result.get('results',[]): rich[x.get('id')]=x
  if i%500==0: print('queried',min(i+50,len(unique)),'/',len(unique),'resolved',len(rich),flush=True)
 (OUT/'openalex'/'index.json').write_text(json.dumps({'queried':len(unique),'resolved':len(rich)},indent=2))
 manifest=[]; totals=collections.Counter(); venue=collections.defaultdict(collections.Counter)
 for w in works:
  x=rich.get(w.get('id')); authors=w.get('authorships') or []; ra=(x or {}).get('authorships') or []
  # match by order only when author names align, otherwise record mismatch and don't transfer.
  aligned=len(ra)==len(authors) and all((a.get('author_name') or '').casefold().strip()==((r.get('author') or {}).get('display_name') or '').casefold().strip() for a,r in zip(authors,ra))
  item={'venue':w['_venue'],'year':w['_year'],'openalex_id':w.get('id'),'doi':w.get('doi'),'title':w.get('title'),'paper_status':'openalex_enriched' if x else 'openalex_lookup_failed','authors':[],'oa_locations':[]}
  if x:
   for loc in x.get('locations') or []:
    if loc.get('landing_page_url') or loc.get('pdf_url'):
     item['oa_locations'].append({'source':(loc.get('source') or {}).get('display_name'),'landing_page_url':loc.get('landing_page_url'),'pdf_url':loc.get('pdf_url'),'is_oa':loc.get('is_oa')})
  for idx,a in enumerate(authors):
   old=a.get('institutions') or []; richer=(ra[idx].get('institutions') or []) if aligned else []
   paper_raw=(ra[idx].get('raw_affiliation_strings') or []) if aligned else []
   status='already_has_institutions' if old else ('openalex_affiliation_found' if richer else ('openalex_raw_affiliation_only' if paper_raw else ('byline_alignment_failed' if x and not aligned else 'no_paper_specific_affiliation_found')))
   insts=old or richer
   item['authors'].append({'index':idx,'name':a.get('author_name'),'author_id':a.get('author_id'),'status':status,'institution_ids':[i.get('id') for i in insts],'institutions':insts if not old else [],'raw_affiliations':paper_raw,'evidence_source':'staged_openalex' if old else ('openalex_work_authorship' if richer or paper_raw else None)})
   totals[status]+=1; venue[w['_venue']][status]+=1
  manifest.append(item)
 # duplicate DOI records preserved by venue/year; explicit JSONL per paper.
 with (OUT/'papers.jsonl').open('w') as f:
  for row in manifest: f.write(json.dumps(row,ensure_ascii=False)+'\n')
 summary={'works':len(works),'unique_openalex_ids':len(unique),'openalex_resolved_ids':len(rich),'author_status_counts':dict(totals),'by_venue':{k:dict(v) for k,v in venue.items()},'paper_count':len(manifest),'oa_location_records':sum(len(x['oa_locations']) for x in manifest)}
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__': main()
