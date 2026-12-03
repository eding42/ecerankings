#!/usr/bin/env python3
import concurrent.futures,hashlib,json,pathlib,time,urllib.request,urllib.error,collections,sys
ROOT=pathlib.Path(__file__).resolve().parents[3]; OUT=ROOT/'data/refresh/english-affiliations-2026-11-12';
rows=[json.loads(x) for x in (OUT/'papers.jsonl').open()]
tasks=[]
for x in rows:
 if not any(a['status']=='no_paper_specific_affiliation_found' for a in x['authors']): continue
 for z in x['oa_locations']:
  u=z.get('pdf_url')
  if u and z.get('is_oa'): tasks.append((x,u,z))
seen=set(); jobs=[]
for x,u,z in tasks:
 if u in seen: continue
 seen.add(u); jobs.append((x,u,z))
print('unique public OA PDF URLs',len(jobs),flush=True)
def get(t):
 x,u,z=t
 fn=hashlib.sha256(u.encode()).hexdigest()+'.pdf'; path=OUT/'publications'/fn
 if path.exists(): return {'paper':x['openalex_id'],'url':u,'status':'downloaded_cached','path':str(path.relative_to(OUT))}
 try:
  req=urllib.request.Request(u,headers={'User-Agent':'ECERankings affiliation research (mailto:mailto@example.com)','Accept':'application/pdf,*/*'})
  with urllib.request.urlopen(req,timeout=40) as r:
   status=r.status; ctype=r.headers.get('Content-Type',''); body=r.read(30_000_001)
  if status==200 and (body.startswith(b'%PDF') or 'pdf' in ctype.lower()):
   path.write_bytes(body); return {'paper':x['openalex_id'],'url':u,'status':'downloaded','http':status,'content_type':ctype,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'path':str(path.relative_to(OUT))}
  return {'paper':x['openalex_id'],'url':u,'status':'not_pdf_or_too_large','http':status,'content_type':ctype,'bytes':len(body)}
 except urllib.error.HTTPError as e: return {'paper':x['openalex_id'],'url':u,'status':'http_error','http':e.code}
 except Exception as e: return {'paper':x['openalex_id'],'url':u,'status':'fetch_error','reason':type(e).__name__}
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
 for i,r in enumerate(ex.map(get,jobs),1):
  results.append(r)
  if i%50==0: print(i,'/',len(jobs),collections.Counter(x['status'] for x in results),flush=True)
(OUT/'pdf-fetch.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in results))
print(collections.Counter(x['status'] for x in results),flush=True)
