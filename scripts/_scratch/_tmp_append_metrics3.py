"""청약 지표를 1~7月 누계(전년 동기 대비) 기준으로 산출해 metrics.json 에 추가한다.

배경: 월별 1순위 청약자수는 그달에 대형 단지가 분양했는지에 따라 크게 흔들려
단월 전년동월 대비로는 추세를 읽기 어렵다. 동일 기간(1~7月) 누계로 비교한다.
"""
import json
from pathlib import Path

FACTS = Path('runs/2026-08/00_data/data_facts.json')
MET = Path('runs/2026-08/00_data/metrics.json')
facts = json.loads(FACTS.read_text(encoding='utf-8'))
met = json.loads(MET.read_text(encoding='utf-8'))
existing = {m['metric_id'] for m in met['metrics']}

MONTHS = 7


def ytd_sum(sheet, series, year, months=MONTHS):
    data = {str(p['period']): p['value'] for p in facts['sheets'][sheet]['series'][series]}
    vals = [data.get(f"{year}-{m:02d}") for m in range(1, months + 1)]
    if any(v is None for v in vals):
        raise SystemExit(f'결측: {sheet}/{series}/{year}')
    return sum(vals)


new = []


def add(mid, **kw):
    if mid in existing:
        raise SystemExit('중복 ' + mid)
    new.append({"metric_id": mid, **kw})


a26 = ytd_sum('청약현황', '1순위청약자수', 2026)
a25 = ytd_sum('청약현황', '1순위청약자수', 2025)
s26 = ytd_sum('청약현황', '일반공급', 2026)
s25 = ytd_sum('청약현황', '일반공급', 2025)
r26, r25 = a26 / s26, a25 / s25

add('m_s016', sheet='청약현황', series='1순위청약자수', metric_type='ytd_sum',
    period='2026-01~2026-07', value=a26,
    basis='2026년 1~7月 1순위 청약자수 합계 (월별 변동성 제거를 위한 동일 기간 누계)')
add('m_s017', sheet='청약현황', series='1순위청약자수', metric_type='ytd_sum',
    period='2025-01~2025-07', value=a25,
    basis='2025년 1~7月 1순위 청약자수 합계')
add('m_s018', sheet='청약현황', series='1순위청약자수', metric_type='ytd_yoy',
    period='2026-01~2026-07', value=a26, compare_period='2025-01~2025-07',
    compare_value=a25, delta_abs=a26 - a25, delta_pct=(a26 - a25) / a25 * 100,
    basis='1~7月 누계 1순위 청약자수 전년 동기 대비')
add('m_s019', sheet='청약현황', series='일반공급', metric_type='ytd_sum',
    period='2026-01~2026-07', value=s26, basis='2026년 1~7月 일반공급 물량 합계')
add('m_s020', sheet='청약현황', series='일반공급', metric_type='ytd_yoy',
    period='2026-01~2026-07', value=s26, compare_period='2025-01~2025-07',
    compare_value=s25, delta_abs=s26 - s25, delta_pct=(s26 - s25) / s25 * 100,
    basis='1~7月 누계 일반공급 물량 전년 동기 대비')
add('m_s021', sheet='청약현황', series='1순위경쟁률(右)', metric_type='ytd_ratio',
    period='2026-01~2026-07', value=r26, compare_period='2025-01~2025-07',
    compare_value=r25, delta_abs=r26 - r25,
    basis='1~7月 누계 1순위 청약자수 / 누계 일반공급 = 누계 경쟁률 (전년 동기와 비교)')

met['metrics'].extend(new)
met.setdefault('appended_by', []).append({
    "script": "scripts/_scratch/_tmp_append_metrics3.py",
    "count": len(new),
    "metric_ids": [m['metric_id'] for m in new]})
MET.write_text(json.dumps(met, ensure_ascii=False, indent=2), encoding='utf-8')

for m_ in new:
    print(m_['metric_id'], m_['series'], m_['period'], round(m_['value'], 3),
          '| delta_pct=', round(m_['delta_pct'], 2) if 'delta_pct' in m_ else '-',
          '| compare=', round(m_['compare_value'], 3) if 'compare_value' in m_ else '-')
