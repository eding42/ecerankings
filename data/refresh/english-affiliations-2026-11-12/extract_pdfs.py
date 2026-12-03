#!/usr/bin/env python3
import collections,hashlib,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[3]; OUT=ROOT/'data/refresh/english-affiliations-2026-11-12';sys.path.insert(0,str(ROOT/'pipeline'))
import pdf_affiliations
papers=[json.loads(x) for x in (OUT/'papers.jsonl').open()]
byurl={z.get('pdf_url'):p for p in papers for z in p['oa_locations'] if z.get('pdf_url')}
fetch=[json.loads(x) for x in (OUT/'pdf-fetch.jsonl').open()]
out=[];counts=collections.Counter()
for f in fetch:
 if f['status'] not in ('downloaded','downloaded_cached'): continue
 p=byurl.get(f['url']); path=OUT/f['path']
 if not p: continue
 names=[a['name'] or '' for a in p['authors']]
 try:
  text=pdf_affiliations.first_page_text(path)
  parsed=pdf_affiliations.extract(text,names)
  status='pdf_extraction_draft_'+parsed['confidence']
  result={'venue':p['venue'],'year':p['year'],'doi':p['doi'],'openalex_id':p['openalex_id'],'title':p['title'],'pdf_url':f['url'],'pdf_path':f['path'],'pdf_sha256':f.get('sha256'),'extractor':'pipeline/pdf_affiliations.py','extractor_version':pdf_affiliations.EXTRACTOR_VERSION,'image_verified':False,'applied':False,'paper_status':status,'layout':parsed['layout'],'confidence':parsed['confidence'],'anchored':parsed['anchored'],'reason':parsed['reason'],'authors':[]}
  for i,a in enumerate(p['authors']):
   aff=parsed['affiliations'][i] if i<len(parsed['affiliations']) else []
   result['authors'].append({'index':i,'name':a['name'],'status':'pdf_text_affiliation_draft' if aff else ('pdf_text_no_affiliation' if parsed['anchored'] else 'pdf_text_author_unanchored'),'affiliations':aff,'institution_ids':[]})
  out.append(result);counts[status]+=1
 except Exception as e:
  out.append({'venue':p['venue'],'year':p['year'],'doi':p['doi'],'openalex_id':p['openalex_id'],'title':p['title'],'pdf_url':f['url'],'pdf_path':f['path'],'image_verified':False,'applied':False,'paper_status':'pdf_extraction_error','error':type(e).__name__})
  counts['pdf_extraction_error']+=1
(OUT/'pdf-extraction-drafts.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in out))
print('papers extracted',len(out),'statuses',dict(counts),'author drafts',sum(a['status']=='pdf_text_affiliation_draft' for p in out for a in p.get('authors',[])),'author unanchored',sum(a['status']=='pdf_text_author_unanchored' for p in out for a in p.get('authors',[])))
