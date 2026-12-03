#!/usr/bin/env python3
"""Run existing harvest QA with an isolated study registry; no live taxonomy edits."""
import sys,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT/'pipeline'));import verify
stage=pathlib.Path(__file__).resolve().parent.parent;m=json.loads((stage/'harvest-manifest.json').read_text());venues={}
for r in m['rows']:
 v=venues.setdefault(r['venue'],{'key':r['venue'],'display':r['venue'],'kind':'journal','status':'candidate','openalex_ids':r['source_ids'],'years':{}});v['years'][str(r['year'])]={'source':'openalex','id':r['source_ids'][0]}
p=stage/'completion'/'verification-registry.json';p.write_text(json.dumps({'_comment':'Isolated QA registry for harvested candidate journals; not a live ranking area.','areas':{'study':{'name':'Art-history source study only','default_on':False,'venues':list(venues.values())}}},indent=2)+'\n');verify.AREAS_JSON=str(p)
sys.argv=['verify.py','--phase','1','--cache-dir',str(stage/'cache')]
raise SystemExit(verify.main())
