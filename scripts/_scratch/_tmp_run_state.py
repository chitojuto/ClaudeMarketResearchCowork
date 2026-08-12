import hashlib, json, shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path

RID='2026-08'; RUN=Path('runs')/RID
KST=timezone(timedelta(hours=9)); now=datetime.now(KST).isoformat(timespec='seconds')
def sha(p): return 'sha256:'+hashlib.sha256(Path(p).read_bytes()).hexdigest()

smap=json.loads((RUN/'slide_map.json').read_text(encoding='utf-8'))
a=json.loads((RUN/'01_analysis/analysis.json').read_text(encoding='utf-8'))
s=json.loads((RUN/'02_search/search.json').read_text(encoding='utf-8'))
v=json.loads((RUN/'04_output/verification_report.json').read_text(encoding='utf-8'))

state={
 "run_id":RID,"market":smap['market'],
 "inputs":{"prefix":smap['prefix'],
   "data_file":"inputs/data/housing_data.xlsx",
   "data_file_original":"inputs/data/housing_data.xlsm",
   "data_hash":sha('inputs/data/housing_data.xlsx'),
   "data_hash_original":sha('inputs/data/housing_data.xlsm'),
   "slides":[p['page'] for p in smap['pages']],
   "meta_file":smap['meta_file'],"meta_hash":sha(smap['meta_file'])},
 "stages":{
   "data":{"status":"done","updated_at":now,"version":1},
   "analysis":{"status":"done","updated_at":now,"version":1},
   "search":{"status":"done","updated_at":now,"version":1},
   "summary":{"status":"done","updated_at":now,"version":1}},
 "last_verification":{"passed":v['passed'],
   "unmatched_numbers":v['unmatched_numbers'],
   "checked_numbers":sum(f['total_numbers'] for f in v['files'])},
 "counts":{"pages":len(smap['pages']),"charts":sum(len(p['charts']) for p in smap['pages']),
   "quantitative_analysis":len(a['quantitative_analysis']),
   "search_tasks":len(a['search_tasks']),"research_results":len(s['research_results']),
   "discrepancies":len(a['discrepancies']),"warnings":len(a['warnings'])},
 "archive":{"path":f"inputs/_archive/{RID}","applied":True},
}
(RUN/'run_state.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')

# --- 입력 아카이브 (전체 실행 성공 시에만, README 6장 Stage 0-6) ---
AR=Path('inputs/_archive')/RID
(AR/'slides').mkdir(parents=True,exist_ok=True); (AR/'data').mkdir(parents=True,exist_ok=True)
moved=[]
for f in sorted(Path('inputs/slides').glob('*')):
    if f.is_file(): shutil.move(str(f),str(AR/'slides'/f.name)); moved.append(f.name)
for f in sorted(Path('inputs/data').glob('*')):
    if f.is_file(): shutil.move(str(f),str(AR/'data'/f.name)); moved.append(f.name)
print('run_state.json 생성 완료 / 아카이브 이동:',len(moved),'개 ->',AR)
print('  남은 inputs/slides:',len(list(Path('inputs/slides').glob('*'))),
      '| inputs/data:',len(list(Path('inputs/data').glob('*'))))
