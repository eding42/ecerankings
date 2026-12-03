#!/usr/bin/env python3
import sys,json,pathlib,shutil,contextlib
ROOT=pathlib.Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT/'pipeline'));import adjudication
p=pathlib.Path(__file__).resolve().parent;stage=p.parent
choices={'ALEX KITNICK is Brant Foundation Fellow':'I39661318','Sabine Kriebel is the author':'I27577105','Sarah-Neel Smith teaches':'I148143595'};found={}
for f in (stage/'enriched-cache').glob('*/*/works.jsonl'):
 for line in f.read_text().splitlines():
  w=json.loads(line)
  for a in w.get('authorships',[]):
   for raw in a.get('raw_affiliations',[]):
    for prefix,iid in choices.items():
     if raw.startswith(prefix):found[raw]={'raw_affiliation':raw,'decision':'corrected','institution_id':iid,'evidence':f"OpenAlex work authorship for {a['author_name']}, work {w['id']}, DOI {w.get('doi')}, contains this biography explicitly naming their appointment/teaching institution. Only named active role used; cited publisher names and past positions excluded. Raw response preserved in openalex-affiliation-batches; institution name and country checked in local index.",'decided_by':'gpt-6.1-sol'}
assert len(found)==3
f=p/'raw-decisions.json';f.write_text(json.dumps({'decisions':list(found.values())},indent=2)+'\n')
adjudication.MAP_CSV=p/'staged-affiliation-map.csv';adjudication.LEDGER=p/'staged-affiliation-decisions.jsonl'
if not adjudication.MAP_CSV.exists():shutil.copyfile(ROOT/'data/affiliation-map.csv',adjudication.MAP_CSV)
class Check:show=15
class Apply:files=[str(f)];dry_run=False;override=False
with (p/'adjudication-check-before.txt').open('w') as o, contextlib.redirect_stdout(o):adjudication.cmd_check(Check())
with (p/'adjudication-apply.txt').open('w') as o, contextlib.redirect_stdout(o):result=adjudication.cmd_apply(Apply())
with (p/'adjudication-check-after.txt').open('w') as o, contextlib.redirect_stdout(o):check=adjudication.cmd_check(Check())
print('apply',result,'trap-check',check,'raw decisions',len(found),'staged only')
