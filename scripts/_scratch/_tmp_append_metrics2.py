import json
from pathlib import Path
FACTS=Path('runs/2026-08/00_data/data_facts.json'); MET=Path('runs/2026-08/00_data/metrics.json')
facts=json.loads(FACTS.read_text(encoding='utf-8')); met=json.loads(MET.read_text(encoding='utf-8'))
existing={m['metric_id'] for m in met['metrics']}
def val(sheet,name,period):
    for p in facts['sheets'][sheet]['series'][name]:
        if str(p['period'])==str(period): return p['value']
new=[]
def add(mid,sheet,ser,period,basis):
    if mid in existing: raise SystemExit('중복 '+mid)
    new.append({"metric_id":mid,"sheet":sheet,"series":ser,"metric_type":"point",
                "period":str(period),"value":val(sheet,ser,period),"basis":basis})
add('m_s011','지역별공급물량_인천','분양',2026,'지역별공급물량_인천 2026년 분양 물량 원값')
add('m_s012','지역별공급물량_인천','입주',2026,'지역별공급물량_인천 2026년 입주 물량 원값')
add('m_s013','지역별공급물량_경기','분양',2026,'지역별공급물량_경기 2026년 분양 물량 원값')
add('m_s014','지역별공급물량_경기','입주',2026,'지역별공급물량_경기 2026년 입주 물량 원값')
add('m_s015','지역별공급물량_경기','분양',2027,'지역별공급물량_경기 2027년 분양 물량 원값')
met['metrics'].extend(new)
met.setdefault('appended_by',[]).append({"script":"scripts/_scratch/_tmp_append_metrics2.py","count":len(new),
  "metric_ids":[m['metric_id'] for m in new]})
MET.write_text(json.dumps(met,ensure_ascii=False,indent=2),encoding='utf-8')
for m_ in new: print(m_['metric_id'],m_['sheet'],m_['series'],m_['period'],m_['value'])
