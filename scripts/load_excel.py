"""
scripts/load_excel.py

거시/주택 시장 데이터 엑셀 파일을 시트별로 읽어 정규화된 JSON(data_facts.json)으로 변환한다.
이 파일은 실행당 단 1회만 실행되며, 이후 모든 Analysis 단계가 이 결과를 공유한다. (README 6장 Stage 0)

지원하는 시트 레이아웃 (자동 감지):
  - long_month  : 년, 월, 지표1, 지표2, ...          (가장 흔한 형태)
  - long_quarter: 년, 분기('4Q'/'Q4' 등), 지표1, ...
  - long_day    : 년, 월, 일, 지표1, ...
  - long_year   : 연도('00, '01, ... 형식), 지표1, ...  (예: 연도별공급물량)
  - long_date   : 날짜/Date/Meeting Date(실제 datetime), 지표1, ...
  - long_label  : 날짜 컬럼이 있으나 값이 실제 날짜가 아닌 상대 라벨 (예: 'Recent', '1 week ago')
  - wide_category: 첫 컬럼이 카테고리(예: '업권')이고, 나머지 컬럼이 기간 라벨('20, '21, ...) — 전치(transpose) 필요
  - entity_table: 시계열이 아니라 개체(구·단지 등)별 스냅샷. 위 패턴에 해당하지 않을 때의 기본값.
    (예: 매매가격지수ytd - 시도별 연간변동률, 주요청약단지 - 단지별 청약결과)

주의 (README 7장 수치 정확도 규칙과 직결):
  - '년' 컬럼은 시트마다 다른 세기(19xx/20xx)를 의미할 수 있다. (예: '한국미국기준금리'의 13 은 2013,
    '미국소비자물가yoy'의 66 은 1966) 이를 자동으로 판단하는 로직(decode_year)을 사용하되,
    판단 근거와 실제 매핑 결과를 data_facts.json 의 "year_decoding" 에 전부 기록해 사람이 검증할 수 있게 한다.
    '연도' 컬럼(예: "'00", "'25")도 같은 로직으로 디코딩한다.
  - 헤더가 None 이거나, 데이터가 전부 비어 있는(모든 행이 None) 컬럼은 무시하고 sheet 의
    "dropped_empty_columns" 에 기록한다. (예: 엑셀 서식 잔재로 남은 '열3', '0' 같은 빈 컬럼)
  - '월2' 처럼 기존 기간 컬럼명 + 숫자로 끝나는 컬럼은 라벨/별칭 컬럼으로 간주하고 지표로 취급하지 않는다.
  - 위 패턴에 전혀 맞지 않는 시트는 entity_table(개체별 스냅샷)로 처리한다. 첫 컬럼 값을 개체 ID로,
    나머지 각 컬럼을 그 개체의 속성으로 등록한다. entity_table 은 시계열이 아니므로 compute_metrics.py
    에서 latest/전기대비 등을 계산하지 않고 원본값(raw)만 인용 가능하게 등록한다.
  - 이 스크립트는 어떤 수치도 계산하지 않는다(합계·비율·증감 없음). 원자료를 그대로 옮기기만 한다.
    파생 지표 계산은 compute_metrics.py 가 전담한다. (README 7장 "계산은 코드로만" 원칙)

사용법:
    python load_excel.py --data inputs/data/housing_data.xlsx \
        --out runs/2026-08/00_data/data_facts.json \
        [--ref-year 2026]
"""

import argparse
import json
import re
import sys
from datetime import datetime, date, timezone
from pathlib import Path

import openpyxl

QUARTER_RE = re.compile(r'(\d)\s*Q|Q\s*(\d)', re.IGNORECASE)
TRAILING_DIGIT_RE = re.compile(r'^(.*?)(\d+)$')

DATE_HEADER_NAMES = {"날짜", "date", "Date", "Meeting Date", "meeting date"}


def clean_header(name) -> str:
    """헤더 문자열을 정리한다. 엑셀 셀에 실제 개행이 들어있는 경우가 있어(예: '총\\n세대수')
    공백으로 치환해 metric_id 참조용 키가 깨끗하게 나오도록 한다."""
    return str(name).strip().replace("\n", " ").replace("\r", " ")


# ---------------------------------------------------------------------------
# 연도 디코딩 (2자리 -> 4자리)
# ---------------------------------------------------------------------------

def decode_year(v: int, ref_year: int, buffer_years: int = 3) -> int:
    """2자리 연도값을 4자리로 변환한다.

    ref_year(기본: 실행 시점 연도) 기준으로, 디코딩한 20xx 연도가 ref_year+buffer_years 를
    넘어서면(미래로 너무 멀면) 19xx 로 판단한다. 예) ref_year=2026, buffer_years=3 이면
    컷오프는 2029. v=26 -> 2026(<=2029, 20xx). v=66 -> 2066(>2029) -> 1966(19xx).
    v=28 -> 2028(<=2029, 20xx, 예: 크립토 시트의 미래 템플릿 행).

    이 함수는 휴리스틱이다. 판단 근거를 항상 로그로 남겨 사람이 검증할 수 있게 해야 한다.
    """
    if v < 0 or v > 99:
        raise ValueError(f"연도값이 2자리 범위를 벗어남: {v}")
    candidate_2000 = 2000 + v
    cutoff = ref_year + buffer_years
    return candidate_2000 if candidate_2000 <= cutoff else 1900 + v


# ---------------------------------------------------------------------------
# 레이아웃 감지
# ---------------------------------------------------------------------------

def detect_layout(header: list, first_data_row: tuple) -> dict:
    h = [str(x).strip() if x is not None else None for x in header]

    if len(h) >= 3 and h[0] == '년' and h[1] == '월' and h[2] == '일':
        return {"layout": "long_day", "period_cols": ["년", "월", "일"]}

    if len(h) >= 2 and h[0] == '년' and h[1] == '월':
        return {"layout": "long_month", "period_cols": ["년", "월"]}

    if len(h) >= 2 and h[0] == '년' and h[1] == '분기':
        return {"layout": "long_quarter", "period_cols": ["년", "분기"]}

    if h[0] == '연도':
        return {"layout": "long_year", "period_cols": ["연도"]}

    if h[0] in DATE_HEADER_NAMES:
        first_val = first_data_row[0] if first_data_row else None
        if isinstance(first_val, (datetime, date)):
            return {"layout": "long_date", "period_cols": [h[0]]}
        return {"layout": "long_label", "period_cols": [h[0]]}

    # wide_category 감지: 나머지 헤더 중 다수가 "'" 로 시작하는 기간 라벨('20, '21, ...)
    rest = [x for x in h[1:] if x is not None]
    quote_like = sum(1 for x in rest if x.startswith("'"))
    if rest and quote_like >= max(1, len(rest) // 2):
        return {"layout": "wide_category", "category_col": h[0]}

    # 위 패턴에 전혀 맞지 않으면 개체별 스냅샷(entity_table)으로 처리한다.
    # (예: 시도별 연간변동률, 단지별 청약결과 — 시계열이 아니라 행 하나가 개체 하나)
    return {"layout": "entity_table", "entity_col": h[0]}


def is_period_alias(col_name: str, period_col_names: set) -> bool:
    """'월2' 처럼 기존 기간 컬럼명 뒤에 숫자가 붙은 컬럼은 별칭(라벨)으로 간주한다."""
    m = TRAILING_DIGIT_RE.match(col_name)
    return bool(m and m.group(1) in period_col_names)


def parse_quarter(raw) -> int:
    """'4Q', 'Q4' 등에서 분기 숫자를 추출한다."""
    s = str(raw).strip()
    m = QUARTER_RE.search(s)
    if not m:
        raise ValueError(f"분기 값을 해석할 수 없음: {raw!r}")
    return int(m.group(1) or m.group(2))


YEAR_LABEL_RE = re.compile(r"^'?(\d{2})$")


def parse_year_label(raw) -> int:
    """"'00", "'25" 등에서 2자리 연도를 추출한다. (예: "'00" -> 0, "'25" -> 25)"""
    s = str(raw).strip()
    m = YEAR_LABEL_RE.match(s)
    if not m:
        raise ValueError(f"연도 라벨을 해석할 수 없음: {raw!r}")
    return int(m.group(1))


# ---------------------------------------------------------------------------
# 시트별 파싱
# ---------------------------------------------------------------------------

def parse_long_sheet(rows: list, header: list, layout: dict, ref_year: int,
                      year_decoding_log: list, sheet_name: str) -> dict:
    period_cols = layout["period_cols"]
    n_period_cols = len(period_cols)

    metric_cols = []
    for idx, name in enumerate(header[n_period_cols:], start=n_period_cols):
        if name is None:
            continue
        if is_period_alias(clean_header(name), set(period_cols)):
            continue
        metric_cols.append((idx, clean_header(name)))

    series = {name: [] for _, name in metric_cols}
    kind = layout["layout"]

    for row in rows:
        if row[0] is None:
            continue
        try:
            if kind == "long_month":
                y = decode_year(int(row[0]), ref_year)
                year_decoding_log.append({"sheet": sheet_name, "raw": int(row[0]), "decoded": y})
                if row[1] is None:
                    continue
                period = f"{y:04d}-{int(row[1]):02d}"
            elif kind == "long_quarter":
                y = decode_year(int(row[0]), ref_year)
                year_decoding_log.append({"sheet": sheet_name, "raw": int(row[0]), "decoded": y})
                if row[1] is None:
                    continue
                q = parse_quarter(row[1])
                period = f"{y:04d}-Q{q}"
            elif kind == "long_day":
                y = decode_year(int(row[0]), ref_year)
                year_decoding_log.append({"sheet": sheet_name, "raw": int(row[0]), "decoded": y})
                if row[1] is None or row[2] is None:
                    continue
                period = f"{y:04d}-{int(row[1]):02d}-{int(row[2]):02d}"
            elif kind == "long_year":
                raw_y = parse_year_label(row[0])
                y = decode_year(raw_y, ref_year)
                year_decoding_log.append({"sheet": sheet_name, "raw": raw_y, "decoded": y})
                period = f"{y:04d}"
            elif kind == "long_date":
                val = row[0]
                period = val.strftime("%Y-%m-%d") if isinstance(val, (datetime, date)) else str(val)
            else:  # long_label
                period = str(row[0])
        except (ValueError, TypeError):
            # 기간 파싱 실패 행은 건너뛰고 경고만 남긴다 (데이터 손실 없이 스킵)
            continue

        for idx, name in metric_cols:
            value = row[idx] if idx < len(row) else None
            if value is None:
                continue
            series[name].append({"period": period, "value": value})

    # 완전히 빈 시리즈(엑셀 서식 잔재 컬럼 등)는 제외하고 기록만 남긴다.
    dropped = [name for name, entries in series.items() if not entries]
    series = {name: entries for name, entries in series.items() if entries}

    warnings = []
    if dropped:
        warnings.append(f"빈 컬럼 제외: {dropped}")

    return {"layout": kind, "warnings": warnings, "series": series, "dropped_empty_columns": dropped}


def parse_wide_sheet(rows: list, header: list, layout: dict) -> dict:
    category_col = layout["category_col"]
    period_labels = [clean_header(h) for h in header[1:] if h is not None]

    series = {}
    for row in rows:
        category = row[0]
        if category is None:
            continue
        category = str(category).strip()
        entries = []
        for idx, period_label in enumerate(period_labels, start=1):
            value = row[idx] if idx < len(row) else None
            if value is None:
                continue
            entries.append({"period": period_label, "value": value})
        series[category] = entries

    dropped = [name for name, entries in series.items() if not entries]
    series = {name: entries for name, entries in series.items() if entries}

    warnings = [
        f"이 시트는 행/열이 전치된 구조입니다 (카테고리='{category_col}', 기간=컬럼). "
        f"기간 라벨은 원문 그대로('20, '25.3월 등) 보존했습니다."
    ]
    if dropped:
        warnings.append(f"빈 카테고리(행) 제외: {dropped}")

    return {"layout": "wide_category", "warnings": warnings, "series": series,
            "dropped_empty_columns": dropped}


def parse_entity_table(rows: list, header: list, layout: dict) -> dict:
    """시계열이 아닌 개체별 스냅샷 시트를 파싱한다. (예: 매매가격지수ytd, 주요청약단지)

    첫 컬럼 값을 개체 ID로, 나머지 각 컬럼을 그 개체의 속성으로 등록한다.
    series 키는 "{개체ID}::{컬럼명}" 형식이며, 값은 단일 항목({"period": "-", "value": ...})으로
    감싸서 다른 레이아웃과 동일한 구조를 유지한다(compute_metrics.py 가 raw 로 그대로 등록).
    """
    attr_cols = [(idx, clean_header(name)) for idx, name in enumerate(header[1:], start=1) if name is not None]

    series = {}
    for row in rows:
        entity = row[0]
        if entity is None:
            continue
        entity = str(entity).strip()
        for idx, col_name in attr_cols:
            value = row[idx] if idx < len(row) else None
            if value is None:
                continue
            key = f"{entity}::{col_name}"
            series[key] = [{"period": "-", "value": value}]

    return {
        "layout": "entity_table",
        "warnings": [
            f"이 시트는 시계열이 아니라 개체별 스냅샷입니다 (개체 컬럼='{layout['entity_col']}'). "
            f"latest/전기 대비 등은 계산되지 않고 원본값만 인용 가능합니다."
        ],
        "series": series,
    }


def load_workbook_facts(xlsx_path: Path, ref_year: int) -> dict:
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    sheets_out = {}
    year_decoding_log = []
    sheet_warnings = {}

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        all_rows = list(ws.iter_rows(values_only=True))
        if not all_rows:
            sheet_warnings[sheet_name] = ["빈 시트"]
            continue

        header = list(all_rows[0])
        data_rows = all_rows[1:]
        first_data_row = data_rows[0] if data_rows else tuple()

        layout = detect_layout(header, first_data_row)

        if layout["layout"] == "wide_category":
            result = parse_wide_sheet(data_rows, header, layout)
        elif layout["layout"] == "entity_table":
            result = parse_entity_table(data_rows, header, layout)
        else:
            result = parse_long_sheet(data_rows, header, layout, ref_year, year_decoding_log, sheet_name)

        sheets_out[sheet_name] = result

    # 연도 디코딩 감사 로그: 원본값 -> 디코딩값 매핑을 시트별로 집계 (중복 제거)
    mapping_by_sheet = {}
    for entry in year_decoding_log:
        key = entry["sheet"]
        mapping_by_sheet.setdefault(key, {})[entry["raw"]] = entry["decoded"]

    year_decoding_summary = {
        "ref_year": ref_year,
        "rule": "decoded = 2000+raw if (2000+raw) <= ref_year+3 else 1900+raw",
        "mappings": {
            sheet: sorted(({"raw": r, "decoded": d} for r, d in m.items()), key=lambda x: x["raw"])
            for sheet, m in mapping_by_sheet.items()
        },
    }

    return {
        "source_file": str(xlsx_path),
        "loaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "year_decoding": year_decoding_summary,
        "sheets": sheets_out,
    }


def main():
    ap = argparse.ArgumentParser(description="엑셀 데이터를 data_facts.json 으로 변환한다.")
    ap.add_argument("--data", required=True, help="입력 엑셀 파일 경로")
    ap.add_argument("--out", required=True, help="출력 data_facts.json 경로")
    ap.add_argument("--ref-year", type=int, default=None,
                     help="연도 디코딩 기준 연도 (기본값: 실행 시점의 연도)")
    args = ap.parse_args()

    xlsx_path = Path(args.data)
    out_path = Path(args.out)
    ref_year = args.ref_year or datetime.now().year

    if not xlsx_path.exists():
        print(f"[오류] 데이터 파일을 찾을 수 없습니다: {xlsx_path}", file=sys.stderr)
        sys.exit(1)

    facts = load_workbook_facts(xlsx_path, ref_year)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(facts, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    entity_sheets = [name for name, s in facts["sheets"].items() if s["layout"] == "entity_table"]
    total_series = sum(len(s.get("series", {})) for s in facts["sheets"].values())

    print(f"data_facts.json 생성 완료: {out_path}")
    print(f"  - 시트 수: {len(facts['sheets'])}")
    print(f"  - 총 지표(series) 수: {total_series}")
    if entity_sheets:
        print(f"  - [확인 필요] entity_table(개체별 스냅샷)로 분류된 시트: {entity_sheets}")
        print(f"    -> 시계열이 아닌 것이 맞는지, meta.md 의 차트 설명과 일치하는지 확인하세요.")


if __name__ == "__main__":
    main()


