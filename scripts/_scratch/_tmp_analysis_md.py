import json
from pathlib import Path
RUN=Path('runs/2026-08')
a=json.loads((RUN/'01_analysis/analysis.json').read_text(encoding='utf-8'))
smap=json.loads((RUN/'slide_map.json').read_text(encoding='utf-8'))
titles={p['page']:p['page_title'] for p in smap['pages']}
L=[]
L.append('# 2026-08 주택시장 Stage 1 분석 요약\n')
L.append(f"- 시장: {a['market']} / 데이터: `{a['source_file']}`")
L.append(f"- 분석 시각(UTC): {a['analysis_timestamp']}")
L.append(f"- 분석 페이지: {', '.join(str(p) for p in a['analyzed_pages'])} (총 {len(a['analyzed_pages'])}장)")
L.append(f"- 분석 항목 {len(a['quantitative_analysis'])}건 / 검색과제 {len(a['search_tasks'])}건 / 불일치 {len(a['discrepancies'])}건\n")
L.append('---\n')
for page in a['analyzed_pages']:
    L.append(f"## Page {page} — {titles.get(page,'')}\n")
    for q in a['quantitative_analysis']:
        if q['page']!=page: continue
        cr=q['chart_ref']
        L.append(f"### [{cr['position']}] {cr['title']}  `{q['chart_id']}`\n")
        L.append(f"- 계열: " + ', '.join(f"{s['name']}({s['style']})" for s in q['series_ref']))
        L.append(f"- 참조 테이블: `{q['table_name']}`")
        L.append(f"- 인용 지표: {', '.join('`'+m+'`' for m in q['metric_refs']) if q['metric_refs'] else '(없음)'}")
        L.append(f"- {q['summary_text']}\n")
    for s in a['search_tasks']:
        if s['page']!=page: continue
        L.append(f"> **검색과제** — {s['topic']}")
        L.append(f"> {s['guideline']}\n")
    L.append('---\n')
L.append('## 불일치(discrepancies)\n')
for d in a['discrepancies']:
    L.append(f"- **Page {d['page']} / {d['chart_id']} — {d['type']}**")
    L.append(f"  - 기대: {d['expected']}")
    L.append(f"  - 관측: {d['observed']}")
    L.append(f"  - 조치: {d['action']}")
L.append('\n## 경고(warnings)\n')
for w in a['warnings']:
    L.append(f"- {w}")
(RUN/'01_analysis/analysis.md').write_text('\n'.join(L)+'\n',encoding='utf-8')
print('analysis.md 생성 완료', len('\n'.join(L)), 'chars')
