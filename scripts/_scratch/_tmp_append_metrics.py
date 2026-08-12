# Stage 1 보조 계산 — metrics.json 에 append (README 6장 Stage 1-2 / 7장 "계산은 코드로만")
import json
from pathlib import Path

FACTS = Path('runs/2026-08/00_data/data_facts.json')
MET   = Path('runs/2026-08/00_data/metrics.json')

facts = json.loads(FACTS.read_text(encoding='utf-8'))
met   = json.loads(MET.read_text(encoding='utf-8'))
existing = {m['metric_id'] for m in met['metrics']}

def series(sheet, name):
    return facts['sheets'][sheet]['series'][name]

def val(sheet, name, period):
    for p in series(sheet, name):
        if str(p['period']) == str(period):
            return p['value']
    return None

new = []
def add(mid, sheet, ser, mtype, period, value, basis, **kw):
    if mid in existing:
        raise SystemExit(f'metric_id 중복: {mid}')
    rec = {"metric_id": mid, "sheet": sheet, "series": ser, "metric_type": mtype,
           "period": period, "value": value, "basis": basis}
    rec.update(kw)
    new.append(rec)

# 1) 연도별공급물량 — 슬라이드(P7-C2)에 표시되는 '26/'27 값
add('m_s001', '연도별공급물량', '분양', 'point', '2026', val('연도별공급물량','분양','2026'),
    '연도별공급물량 시트 2026년 분양 물량 원값')
add('m_s002', '연도별공급물량', '입주', 'point', '2026', val('연도별공급물량','입주','2026'),
    '연도별공급물량 시트 2026년 입주 물량 원값')
add('m_s003', '연도별공급물량', '분양', 'point', '2027', val('연도별공급물량','분양','2027'),
    '연도별공급물량 시트 2027년 분양 물량 원값')
add('m_s004', '연도별공급물량', '입주', 'point', '2027', val('연도별공급물량','입주','2027'),
    '연도별공급물량 시트 2027년 입주 물량 원값')

# 2) 지역별공급물량_서울 — 슬라이드(P13-C6)에 표시되는 '26/'27 값
add('m_s005', '지역별공급물량_서울', '분양', 'point', '2026', val('지역별공급물량_서울','분양','2026'),
    '지역별공급물량_서울 시트 2026년 분양 물량 원값')
add('m_s006', '지역별공급물량_서울', '입주', 'point', '2026', val('지역별공급물량_서울','입주','2026'),
    '지역별공급물량_서울 시트 2026년 입주 물량 원값')
add('m_s007', '지역별공급물량_서울', '분양', 'point', '2027', val('지역별공급물량_서울','분양','2027'),
    '지역별공급물량_서울 시트 2027년 분양 물량 원값')

# 3) 부산 매매가 YoY 플러스 전환 — 직전 플러스 시점까지의 경과 개월 수
pts = [p for p in series('지역별가격yoy_부산','부산') if p['value'] is not None]
i = len(pts) - 1
while i >= 0 and pts[i]['value'] > 0:
    i -= 1
start = pts[i+1]['period']          # 현재 플러스 구간 시작
j = i
while j >= 0 and pts[j]['value'] <= 0:
    j -= 1
last_pos = pts[j]['period']         # 그 이전 마지막 플러스
def ym(s):
    y, m_ = s.split('-'); return int(y)*12 + int(m_)
gap = ym(start) - ym(last_pos)
add('m_s008', '지역별가격yoy_부산', '부산', 'turnaround', start, gap,
    f'전년동월대비 상승률이 {start} 에 플러스로 전환. 직전 플러스는 {last_pos} 로 {gap}개월 만의 전환',
    compare_period=last_pos, compare_value=pts[j]['value'])

# 4) 전국 아파트매매거래량 — 슬라이드(P3-C1) 5년평균선 대비 (5년평균은 엑셀에 없어 산출)
vol = [p for p in series('아파트매매거래량','전국') if p['value'] is not None]
last = vol[-1]
window = [p['value'] for p in vol if '2021-07' <= p['period'] <= '2026-06']
avg5 = sum(window)/len(window)
add('m_s009', '아파트매매거래량', '전국', 'avg', '2021-07~2026-06', avg5,
    f'최근 60개월(2021-07~2026-06) 전국 아파트매매거래량 산술평균, n={len(window)}')
add('m_s010', '아파트매매거래량', '전국', 'ratio', last['period'], last['value']/avg5 - 1,
    '최신월 거래량 / 최근 60개월 평균 - 1',
    compare_period='2021-07~2026-06', compare_value=avg5,
    delta_abs=last['value']-avg5, delta_pct=(last['value']/avg5-1)*100)

met['metrics'].extend(new)
met.setdefault('appended_by', []).append(
    {"script": "scripts/_scratch/_tmp_append_metrics.py", "count": len(new),
     "metric_ids": [m['metric_id'] for m in new]})
MET.write_text(json.dumps(met, ensure_ascii=False, indent=2), encoding='utf-8')
for m_ in new:
    print(m_['metric_id'], m_['sheet'], m_['series'], m_['metric_type'], m_['period'], m_['value'])
print('총 metric 수:', len(met['metrics']))
