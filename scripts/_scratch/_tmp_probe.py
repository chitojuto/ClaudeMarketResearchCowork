import json, sys
m=json.load(open('runs/2026-08/00_data/metrics.json'))
sheets={}
for x in m['metrics']:
    sheets.setdefault(x['sheet'],{}).setdefault(x['series'],{})[x['metric_type']]=x
targets=sys.argv[1:]
for sh in targets:
    if sh not in sheets:
        print('!! no sheet', sh); continue
    print('='*70); print('SHEET:', sh)
    for ser, d in sheets[sh].items():
        l=d.get('latest'); c=d.get('change'); y=d.get('yoy'); s=d.get('streak'); mx=d.get('max'); mn=d.get('min'); r=d.get('raw')
        if r is not None:
            print(f"  [{ser}] raw {r['metric_id']} period={r['period']} value={r['value']}")
            continue
        line=f"  [{ser}]"
        if l: line+=f" latest({l['metric_id']}) {l['period']}={l['value']}"
        if c: line+=f" | chg({c['metric_id']}) vs {c['compare_period']}={c['compare_value']} d={c['delta_abs']:.4g} ({c['delta_pct'] if c['delta_pct'] is None else round(c['delta_pct'],3)}%)"
        if y: line+=f" | yoy({y['metric_id']}) vs {y['compare_period']}={y['compare_value']} d={y['delta_abs']:.4g} ({y['delta_pct'] if y['delta_pct'] is None else round(y['delta_pct'],3)}%)"
        if s: line+=f" | streak({s['metric_id']}) {s['value']}x {s.get('direction')}"
        if mx: line+=f" | max {mx['period']}={mx['value']}"
        if mn: line+=f" | min {mn['period']}={mn['value']}"
        print(line)
