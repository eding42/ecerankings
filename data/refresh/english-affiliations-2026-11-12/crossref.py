#!/usr/bin/env python3
"""Retrieve DOI-specific Crossref metadata and preserve only exact byline-aligned affiliation evidence."""
import concurrent.futures,os,hashlib,json,pathlib,re,time,urllib.parse,urllib.request,urllib.error,collections,unicodedata
ROOT=pathlib.Path(__file__).resolve().parents[3]; OUT=ROOT/'data/refresh/english-affiliations-2026-11-12'
papers=[json.loads(x) for x in (OUT/'papers.jsonl').open()]
missing=[]
for p in papers:
 if any(a['status']=='no_paper_specific_affiliation_found' for a in p['authors']):
  doi=(p.get('doi') or '').replace('https://doi.org/','').replace('http://doi.org/','').strip()
  if doi: missing.append((doi,p))
def norm(s): return ' '.join(unicodedata.normalize('NFKC',s or '').casefold().split())
def get(item):
 doi,p=item; path=OUT/'crossref'/ (hashlib.sha256(doi.encode()).hexdigest()+'.json')
 if path.exists():
  try:return json.loads(path.read_text())
  except:pass
 url='https://api.crossref.org/works/'+urllib.parse.quote(doi,safe='')+'?mailto='+urllib.parse.quote(os.environ.get('CROSSREF_MAILTO','mailto@example.com'))
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'ECERankings affiliation research (mailto:mailto@example.com)','Accept':'application/json'})
  with urllib.request.urlopen(req,timeout=30) as r: status=r.status; msg=json.loads(r.read()).get('message') or {}
  authors=msg.get('author') or []; wanted=[a.get('name') or a.get('author_name') or '' for a in p['authors']]
  got=[str(a.get('given','')+' '+a.get('family','')).strip() for a in authors]
  aligned=len(got)==len(wanted) and all(norm(x)==norm(y) for x,y in zip(got,wanted))
  author_rows=[]
  for i,a in enumerate(authors):
   aff=[x.get('name') for x in (a.get('affiliation') or []) if x.get('name')]
   author_rows.append({'index':i,'name':got[i],'affiliations':aff if aligned else [],'raw_crossref_affiliations':aff,'status':'crossref_affiliation_exact_aligned' if aligned and aff else ('crossref_no_affiliation' if aligned else 'crossref_byline_misaligned')})
  result={'doi':doi,'openalex_id':p['openalex_id'],'http':status,'crossref_work_url':msg.get('URL'),'title':(msg.get('title') or [None])[0],'author_count':len(authors),'staged_author_count':len(wanted),'byline_aligned':aligned,'authors':author_rows,'link_metadata':[{'url':x.get('URL'),'content_type':x.get('content-type'),'intended_application':x.get('intended-application')} for x in msg.get('link') or []]}
  path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(result,ensure_ascii=False))
  return result
 except urllib.error.HTTPError as e:return {'doi':doi,'openalex_id':p['openalex_id'],'status':'http_error','http':e.code}
 except Exception as e:return {'doi':doi,'openalex_id':p['openalex_id'],'status':'request_error','reason':type(e).__name__}
print('Crossref DOI requests',len(missing),flush=True)
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
 for i,r in enumerate(ex.map(get,missing),1):
  results.append(r)
  if i%300==0: print(i,'/',len(missing),'aligned',sum(x.get('byline_aligned',False) for x in results),'affiliated slots',sum(a.get('status')=='crossref_affiliation_exact_aligned' for x in results for a in x.get('authors',[])),'errors',sum(bool(x.get('status')) for x in results),flush=True)
(OUT/'crossref-index.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in results))
print('done',len(results),'aligned',sum(x.get('byline_aligned',False) for x in results),'affiliated slots',sum(a.get('status')=='crossref_affiliation_exact_aligned' for x in results for a in x.get('authors',[])),'status',dict(collections.Counter(x.get('status','ok') for x in results)),flush=True)
