#!/usr/bin/env python3
"""Preserve paper-specific raw strings omitted by harvest.trim_work; isolated sidecar only."""
import sys,json,pathlib,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT/'pipeline'));import harvest
stage=pathlib.Path(__file__).resolve().parent.parent;out=stage/'completion';batches=out/'openalex-affiliation-batches';batches.mkdir(exist_ok=True);key=harvest.load_env().get('OPENALEX_API_KEY');files=list(sorted((stage/'cache').glob('*/*/works.jsonl')));works={}
for f in files:
 for line in f.read_text().splitlines():
  w=json.loads(line);works[w['id']]=w
ids=sorted(works);native={};attempts=[]
for start in range(0,len(ids),50):
 chunk=ids[start:start+50];f=batches/f'batch-{start//50:04d}.json'
 try:
  if f.exists():j=json.loads(f.read_text())
  else:
   j=harvest.api_get('/works',{'filter':'openalex_id:'+'|'.join(i.rsplit('/',1)[-1] for i in chunk),'per-page':50,'select':'id,doi,title,authorships'},key);f.write_text(json.dumps(j)+'\n')
  for w in j.get('results',[]):native[w['id']]=w
  attempts.append({'batch':f.name,'requested':len(chunk),'returned':len(j.get('results',[])),'status':'complete'})
 except Exception as e:attempts.append({'batch':f.name,'requested':len(chunk),'status':'failed','error':type(e).__name__})
 (out/'raw-enrichment-batches.json').write_text(json.dumps(attempts,indent=2)+'\n')
manifest=[];unmatched=[]
for f in files:
 new=[]
 for line in f.read_text().splitlines():
  w=json.loads(line);n=native.get(w['id']);old=w.get('authorships',[]);authors=n.get('authorships',[]) if n else []
  if n and len(old)==len(authors) and all(a.get('author_id')==(b.get('author')or{}).get('id') for a,b in zip(old,authors)):
   for a,b in zip(old,authors):a['raw_affiliations']=b.get('raw_affiliation_strings') or []
  else:unmatched.append(w['id'])
  new.append(w)
 dest=stage/'enriched-cache'/f.relative_to(stage/'cache');dest.parent.mkdir(parents=True,exist_ok=True);b=('\n'.join(json.dumps(w) for w in new)+'\n').encode();dest.write_bytes(b);manifest.append({'path':str(dest.relative_to(stage)),'count':len(new),'sha256':hashlib.sha256(b).hexdigest()})
(out/'raw-enrichment-manifest.json').write_text(json.dumps({'pipeline_api_client':'pipeline/harvest.py','native_work_records':len(native),'requested_unique_work_ids':len(works),'byline_unmatched_work_ids':unmatched,'rows':manifest},indent=2)+'\n');print('unique requested',len(works),'returned',len(native),'byline mismatches',len(unmatched),'failed batches',sum(r['status']=='failed' for r in attempts))
