#!/usr/bin/env python3
"""Discover OA manuscript and publisher full-text locations for unresolved DOI works."""
import concurrent.futures,os,hashlib,json,pathlib,re,time,urllib.parse,urllib.request,urllib.error,collections
ROOT=pathlib.Path(__file__).resolve().parents[3]; OUT=ROOT/'data/refresh/english-affiliations-2026-11-12'
papers=[json.loads(x) for x in (OUT/'papers.jsonl').open()]
dois={}
for p in papers:
 if any(a['status']=='no_paper_specific_affiliation_found' for a in p['authors']):
  doi=(p.get('doi') or '').replace('https://doi.org/','').replace('http://doi.org/','').strip()
  if doi: dois.setdefault(doi,p)
print('unresolved works with DOI',len(dois),flush=True)
def get(item):
 doi,p=item; path=OUT/'unpaywall'/ (hashlib.sha256(doi.encode()).hexdigest()+'.json')
 if path.exists():
  try:return json.loads(path.read_text())
  except:pass
 url='https://api.unpaywall.org/v2/'+urllib.parse.quote(doi,safe='')+'?email='+urllib.parse.quote(os.environ.get('CROSSREF_MAILTO','mailto@example.com'))
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'ECERankings affiliation evidence research/1.0'})
  with urllib.request.urlopen(req,timeout=30) as r: status=r.status; data=json.loads(r.read())
  out={'doi':doi,'openalex_id':p['openalex_id'],'http':status,'oa_status':data.get('oa_status'),'best_oa_location':data.get('best_oa_location'),'oa_locations':data.get('oa_locations') or []}
  # Trim any author or unrelated API fields; preserve evidence location/provenance only.
  path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out,ensure_ascii=False))
  return out
 except urllib.error.HTTPError as e:return {'doi':doi,'openalex_id':p['openalex_id'],'status':'http_error','http':e.code}
 except Exception as e:return {'doi':doi,'openalex_id':p['openalex_id'],'status':'request_error','reason':type(e).__name__}
items=list(dois.items()); results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
 for i,r in enumerate(ex.map(get,items),1):
  results.append(r)
  if i%200==0: print(i,'/',len(items),'OA',sum(bool(x.get('best_oa_location')) for x in results),'errors',sum(bool(x.get('status')) for x in results),flush=True)
(OUT/'unpaywall-index.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in results))
print('done',len(results),'locations',sum(len(x.get('oa_locations') or []) for x in results),'best',sum(bool(x.get('best_oa_location')) for x in results),'statuses',dict(collections.Counter(x.get('status','ok') for x in results)),flush=True)
