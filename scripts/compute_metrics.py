"""
scripts/compute_metrics.py

data_facts.json(원자료)을 입력받아 파생 지표(전기 대비, 전년 대비, 최댓값/최솟값, 연속추세 등)를
계산해 metrics.json 을 생성한다. Analysis 단계는 이 metrics.json 의 metric_id 만 인용해야
하며, 어떤 수치도 암산하지 않는다. (README 7장 "계산은 코드로만" 원칙)

지원 레이아웃별 계산 범위:
  - long_month / long_quarter / long_day : latest, change(전기 대비), yoy(전년 대비), min, max, streak(연속추세)
  - long_year (예: 연도별공급물량)         : latest, change(전기 대비), min, max, streak
      · 연 단위 자체가 이미 전년 대비이므로 별도 yoy 는 계산하지 않는다(change 와 동일해짐).
  - long_date  (예: 미국기준금리전망)      : latest, change(전기 대비), min, max
      · 회의 일정이 불규칙(월 단위 아님)해 전년 대비(yoy)·연속추세는 계산하지 않는다.
  - wide_category (예: PF대출업권별연체율)  : latest, change(리스트상 이전 기간 대비), min, max, streak
      · 기간 간격이 불규칙(연간→분기)해 전년 대비(yoy)는 계산하지 않는다.
  - long_label (예: Fear_Greed_index)      : raw(원본값 그대로 인용 가능하게 개별 등록), min, max
      · 라벨이 시간순이 아니므로(예: 'Recent' 다음이 '1년 전') latest/change/streak는 계산하지 않는다.
  - entity_table (예: 매매가격지수ytd, 주요청약단지) : raw 만 등록.
      · 개체(시도·단지 등) 하나당 속성값이 하나뿐이라 latest/change/min/max/streak 개념이 없다.
  - 값이 숫자가 아닌 시리즈(예: 'Fear'/'Neutral' 같은 문자열)는 파생 계산 없이 raw 로만 등록한다.

사용법:
    python compute_metrics.py --facts runs/2026-08/00_data/data_facts.json \
        --out runs/2026-08/00_data/metrics.json
"""

import argparse
import json
import sys
from pathlib import Path


def is_numeric(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_period_key(period: str, layout: str):
    """정렬·YoY 매칭용 키를 만든다. 실패하면 None (해당 계산을 건너뛰는 신호)."""
    try:
        if layout == "long_month":
            y, m = period.split("-")
            return (int(y), int(m))
        if layout == "long_quarter":
            y, q = period.split("-Q")
            return (int(y), int(q))
        if layout == "long_day":
            y, m, d = period.split("-")
            return (int(y), int(m), int(d))
        if layout == "long_year":
            return int(period)
        if layout == "long_date":
            return period  # YYYY-MM-DD 문자열 그대로 비교 가능 (정렬용)
    except (ValueError, IndexError):
        return None
    return None


def yoy_period(period: str, layout: str):
    """1년 전에 해당하는 period 문자열을 만든다. (같은 달/분기/일, 연도-1)"""
    if layout == "long_month":
        y, m = period.split("-")
        return f"{int(y)-1:04d}-{m}"
    if layout == "long_quarter":
        y, q = period.split("-Q")
        return f"{int(y)-1:04d}-Q{q}"
    if layout == "long_day":
        y, m, d = period.split("-")
        return f"{int(y)-1:04d}-{m}-{d}"
    return None


class MetricIdGen:
    def __init__(self):
        self._n = 0

    def next(self) -> str:
        self._n += 1
        return f"m_{self._n:04d}"


def compute_streak(entries):
    """가장 최근 항목부터 거슬러 올라가며 같은 방향(증가/감소)이 몇 번 연속인지 계산한다."""
    if len(entries) < 2:
        return None
    diffs = []
    for i in range(1, len(entries)):
        prev_v, cur_v = entries[i - 1]["value"], entries[i]["value"]
        if cur_v > prev_v:
            diffs.append("increase")
        elif cur_v < prev_v:
            diffs.append("decrease")
        else:
            diffs.append("flat")

    last_dir = diffs[-1]
    if last_dir == "flat":
        return {"direction": "flat", "length": 1}

    length = 0
    for d in reversed(diffs):
        if d == last_dir:
            length += 1
        else:
            break
    return {"direction": last_dir, "length": length}


def compute_series_metrics(sheet_name, series_name, entries, layout, idgen: MetricIdGen):
    metrics = []
    numeric_entries = [e for e in entries if is_numeric(e["value"])]

    # 값이 숫자가 아닌 시리즈(예: 'Fear'/'Neutral') -> raw 로만 등록
    if not numeric_entries:
        for e in entries:
            metrics.append({
                "metric_id": idgen.next(),
                "sheet": sheet_name, "series": series_name, "metric_type": "raw",
                "period": e["period"], "value": e["value"],
                "basis": "원본값 그대로 (숫자형이 아니어서 파생 계산 없음)",
            })
        return metrics

    # long_label: 시간순이 아니므로 latest/change/streak 계산 안 함. raw + min/max 만.
    if layout == "long_label":
        for e in numeric_entries:
            metrics.append({
                "metric_id": idgen.next(),
                "sheet": sheet_name, "series": series_name, "metric_type": "raw",
                "period": e["period"], "value": e["value"],
                "basis": "원본값 그대로 (라벨이 시간순이 아니어서 latest/전기 대비 계산 없음)",
            })
        mn = min(numeric_entries, key=lambda e: e["value"])
        mx = max(numeric_entries, key=lambda e: e["value"])
        metrics.append({"metric_id": idgen.next(), "sheet": sheet_name, "series": series_name,
                         "metric_type": "min", "period": mn["period"], "value": mn["value"],
                         "basis": "라벨 전체 중 최솟값"})
        metrics.append({"metric_id": idgen.next(), "sheet": sheet_name, "series": series_name,
                         "metric_type": "max", "period": mx["period"], "value": mx["value"],
                         "basis": "라벨 전체 중 최댓값"})
        return metrics

    # entity_table: 개체 하나당 속성값 하나뿐이라 latest/change/min/max/streak 개념이 없다.
    # 원본값만 그대로 인용 가능하게 등록한다. (series_name 이 이미 "{개체}::{컬럼}" 형태)
    if layout == "entity_table":
        for e in numeric_entries:
            metrics.append({
                "metric_id": idgen.next(),
                "sheet": sheet_name, "series": series_name, "metric_type": "raw",
                "period": e["period"], "value": e["value"],
                "basis": "원본값 그대로 (개체별 스냅샷이라 시계열 계산 없음)",
            })
        return metrics

    # 나머지 레이아웃: period 기준 정렬
    if layout == "wide_category":
        # 기간이 '20, '21, ..., '25.3월 처럼 표준 파싱이 안 되는 라벨이다.
        # 대신 원본 컬럼 순서가 이미 시간순이므로(load_excel.py 가 헤더 순서를 그대로 보존)
        # 별도 파싱·정렬 없이 리스트 순서를 그대로 사용한다.
        ordered = numeric_entries
        if not ordered:
            return metrics
    else:
        keyed = [(parse_period_key(e["period"], layout), e) for e in numeric_entries]
        keyed = [(k, e) for k, e in keyed if k is not None]
        if not keyed:
            return metrics
        keyed.sort(key=lambda x: x[0])
        ordered = [e for _, e in keyed]

    latest = ordered[-1]
    prev = ordered[-2] if len(ordered) >= 2 else None

    metrics.append({
        "metric_id": idgen.next(),
        "sheet": sheet_name, "series": series_name, "metric_type": "latest",
        "period": latest["period"], "value": latest["value"],
        "basis": "가장 최근 기간의 값",
    })

    if prev is not None:
        delta_abs = latest["value"] - prev["value"]
        delta_pct = (delta_abs / abs(prev["value"]) * 100) if prev["value"] != 0 else None
        metrics.append({
            "metric_id": idgen.next(),
            "sheet": sheet_name, "series": series_name, "metric_type": "change",
            "period": latest["period"], "value": latest["value"],
            "compare_period": prev["period"], "compare_value": prev["value"],
            "delta_abs": delta_abs, "delta_pct": delta_pct,
            "basis": f"{latest['period']} 값 - {prev['period']} 값 (전기 대비)",
        })

    # YoY: 월/분기/일 단위에서만 계산 (날짜·와이드는 간격이 불규칙해 생략)
    if layout in ("long_month", "long_quarter", "long_day"):
        target_period = yoy_period(latest["period"], layout)
        match = next((e for e in ordered if e["period"] == target_period), None)
        if match is not None:
            delta_abs = latest["value"] - match["value"]
            delta_pct = (delta_abs / abs(match["value"]) * 100) if match["value"] != 0 else None
            metrics.append({
                "metric_id": idgen.next(),
                "sheet": sheet_name, "series": series_name, "metric_type": "yoy",
                "period": latest["period"], "value": latest["value"],
                "compare_period": match["period"], "compare_value": match["value"],
                "delta_abs": delta_abs, "delta_pct": delta_pct,
                "basis": f"{latest['period']} 값 - {match['period']} 값 (전년 동기 대비)",
            })

    mn = min(ordered, key=lambda e: e["value"])
    mx = max(ordered, key=lambda e: e["value"])
    metrics.append({"metric_id": idgen.next(), "sheet": sheet_name, "series": series_name,
                     "metric_type": "min", "period": mn["period"], "value": mn["value"],
                     "basis": "보유 데이터 전체 기간 중 최솟값"})
    metrics.append({"metric_id": idgen.next(), "sheet": sheet_name, "series": series_name,
                     "metric_type": "max", "period": mx["period"], "value": mx["value"],
                     "basis": "보유 데이터 전체 기간 중 최댓값"})

    # 연속추세: long_date 는 계산하지 않음(불규칙 회의 일정)
    if layout != "long_date":
        streak = compute_streak(ordered)
        if streak is not None:
            metrics.append({
                "metric_id": idgen.next(),
                "sheet": sheet_name, "series": series_name, "metric_type": "streak",
                "period": latest["period"], "value": streak["length"],
                "direction": streak["direction"],
                "basis": f"최근 기간부터 거슬러 같은 방향({streak['direction']})이 연속된 횟수",
            })

    return metrics


def compute_all(facts: dict) -> dict:
    idgen = MetricIdGen()
    all_metrics = []
    skipped_sheets = []

    for sheet_name, sheet in facts["sheets"].items():
        layout = sheet.get("layout")
        if layout == "unknown":
            skipped_sheets.append(sheet_name)
            continue
        for series_name, entries in sheet.get("series", {}).items():
            all_metrics.extend(
                compute_series_metrics(sheet_name, series_name, entries, layout, idgen)
            )

    return {
        "source_file": facts.get("source_file"),
        "computed_at": facts.get("loaded_at"),
        "metrics": all_metrics,
        "skipped_sheets": skipped_sheets,
    }


def main():
    ap = argparse.ArgumentParser(description="data_facts.json 을 계산해 metrics.json 을 생성한다.")
    ap.add_argument("--facts", required=True, help="입력 data_facts.json 경로")
    ap.add_argument("--out", required=True, help="출력 metrics.json 경로")
    args = ap.parse_args()

    facts_path = Path(args.facts)
    out_path = Path(args.out)

    if not facts_path.exists():
        print(f"[오류] data_facts.json 을 찾을 수 없습니다: {facts_path}", file=sys.stderr)
        sys.exit(1)

    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    result = compute_all(facts)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print(f"metrics.json 생성 완료: {out_path}")
    print(f"  - 총 metric 수: {len(result['metrics'])}")
    if result["skipped_sheets"]:
        print(f"  - [경고] 레이아웃 인식 실패로 건너뛴 시트: {result['skipped_sheets']}")


if __name__ == "__main__":
    main()


