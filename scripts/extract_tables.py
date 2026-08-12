"""
scripts/extract_tables.py

원본 .xlsm 워크북(엑셀 "표(Table)" 기능으로 만들어진 시트들)을, load_excel.py 가 기대하는
표준 형태의 .xlsx 로 정규화한다. Stage 0 의 맨 앞 단계로, .xlsx 원본이 아니라 .xlsm 원본이
올라온 경우에만 실행한다. (README 6장 Stage 0 "0. 원본 xlsm 정규화" 참고)

무엇을 정규화하는가:
  - 각 시트의 엑셀 "표(Table)" 객체(ws.tables)를 찾아 그 범위만 추출한다. 표가 아닌 일반
    셀 범위는 대상에서 제외한다(표로 지정되어 있어야 이 스크립트가 인식한다).
  - 엑셀이 표를 만들 때 자동으로 붙이는 제네릭 헤더(열1, 열2, ...)를 HEADER_RENAME_MAP 에
    따라 실제 이름(년, 월, 일)으로 바꾼다. 이 매핑은 파일마다 다를 수 있으므로 하드코딩된
    2~3개 항목이 안 맞으면 이 상수를 직접 고쳐서 쓴다.
  - 원본에 병합 셀처럼 첫 행에만 값이 있고 나머지가 빈칸인 기간 컬럼(년/분기/월/일)을
    앞의 값으로 채운다(forward-fill).
  - '년' 컬럼에 따옴표가 섞여 있는 경우("'13" 등) 따옴표를 제거하고 숫자로 정리한다.
    (참고: load_excel.py 의 decode_year() 가 2자리 연도의 세기(19xx/20xx)를 판단하므로,
    여기서는 4자리로 확정하지 않고 원본 그대로의 2자리 숫자만 정리한다.)

무엇을 정규화하지 않는가:
  - 값 자체는 건드리지 않는다(계산·단위 변환 없음). README 7장 "계산은 코드로만" 원칙에 따라
    이 스크립트도 원자료 이동만 하고 어떤 수치도 계산하지 않는다.
  - 표로 지정되지 않은 시트/범위는 건너뛰고 콘솔에 경고를 남긴다. 원본에 표가 없으면
    사람이 확인해야 한다(엑셀에서 "표로 서식 지정"을 먼저 해야 할 수 있다).

사용법:
    python extract_tables.py --input inputs/data/housing_data.xlsm \
        --output inputs/data/housing_data.xlsx
"""

import argparse
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

# 엑셀이 표를 만들 때 자동으로 붙이는 제네릭 헤더 -> 실제 이름.
# 원본 파일마다 다를 수 있으므로 필요하면 이 매핑에 항목을 추가/수정한다.
HEADER_RENAME_MAP = {
    "열1": "년",
    "열2": "월",
    "열3": "일",
}

PERIOD_COLUMNS_FILL_ORDER = ["년", "분기", "월", "일"]

YEAR_QUOTE_RE = re.compile(r"^'?(\d+)$")


def sanitize_sheet_name(name: str, used_names: set) -> str:
    """엑셀 시트명 제약(31자, 특정 특수문자 금지)을 지키고, 중복되면 번호를 붙인다."""
    invalid_chars = r'[]:*?/\\'
    cleaned = "".join(c for c in str(name) if c not in invalid_chars).strip() or "sheet"
    cleaned = cleaned[:31]

    candidate = cleaned
    suffix = 1
    while candidate in used_names:
        suffix += 1
        tail = f"_{suffix}"
        candidate = cleaned[: 31 - len(tail)] + tail
    used_names.add(candidate)
    return candidate


def rename_headers(raw_headers: list) -> list:
    return [HEADER_RENAME_MAP.get(str(h).strip(), h) if h is not None else h for h in raw_headers]


def clean_year_column(series: pd.Series) -> pd.Series:
    """'13, '14 같은 따옴표 붙은 연도 표기를 숫자 문자열로 정리한다.
    (4자리 변환은 하지 않는다 — 세기 판단은 load_excel.py 의 decode_year() 몫이다.)"""
    def _clean(v):
        if v is None:
            return v
        s = str(v).strip()
        m = YEAR_QUOTE_RE.match(s)
        return m.group(1) if m else s

    cleaned = series.map(_clean)
    try:
        return pd.to_numeric(cleaned)
    except (ValueError, TypeError):
        return cleaned


def coerce_numeric_if_possible(series: pd.Series) -> pd.Series:
    """전체 컬럼이 숫자로 바뀔 수 있을 때만 바꾸고, 하나라도 실패하면 원본을 그대로 둔다.
    (pandas 최신 버전에서 to_numeric(errors='ignore') 가 제거되어 대신 사용하는 방식)"""
    try:
        return pd.to_numeric(series)
    except (ValueError, TypeError):
        return series


def extract_table(ws, table_range: str) -> pd.DataFrame:
    cells = ws[table_range]

    if isinstance(cells[0], tuple):  # 여러 행짜리 표
        header = rename_headers([c.value for c in cells[0]])
        data = [[c.value for c in row] for row in cells[1:]]
        df = pd.DataFrame(data, columns=header)

        for col in PERIOD_COLUMNS_FILL_ORDER:
            if col in df.columns:
                df[col] = df[col].ffill()

        if "년" in df.columns:
            df["년"] = clean_year_column(df["년"])
        for col in ("월", "일"):
            if col in df.columns:
                df[col] = coerce_numeric_if_possible(df[col])
    else:  # 헤더만 있고 데이터가 없는 표
        header = rename_headers([c.value for c in cells])
        df = pd.DataFrame([], columns=header)

    return df


def extract_all_tables(input_path: Path):
    wb = openpyxl.load_workbook(str(input_path), data_only=True)
    extracted = {}
    sheets_without_table = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        tables = getattr(ws, "tables", None)
        if not tables:
            sheets_without_table.append(sheet_name)
            continue

        for table_name, table_range in tables.items():
            try:
                df = extract_table(ws, table_range)
                extracted[table_name] = df
                print(f"  '{table_name}' ({sheet_name}): {df.shape[0]}행 x {df.shape[1]}열")
            except Exception as e:
                print(f"  [오류] '{table_name}' ({sheet_name}) 추출 실패: {e}", file=sys.stderr)

    wb.close()
    return extracted, sheets_without_table


def save_tables(extracted: dict, output_path: Path):
    used_names = set()
    with pd.ExcelWriter(str(output_path), engine="openpyxl") as writer:
        for table_name, df in extracted.items():
            safe_name = sanitize_sheet_name(table_name, used_names)
            df.to_excel(writer, sheet_name=safe_name, index=False)


def main():
    ap = argparse.ArgumentParser(description="xlsm 원본(엑셀 표)을 표준 xlsx 로 정규화한다.")
    ap.add_argument("--input", required=True, help="원본 .xlsm 파일 경로")
    ap.add_argument("--output", required=True, help="정규화된 .xlsx 출력 경로")
    args = ap.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"[오류] 입력 파일을 찾을 수 없습니다: {input_path}", file=sys.stderr)
        sys.exit(1)

    print(f"'{input_path}' 에서 표를 추출합니다...")
    extracted, sheets_without_table = extract_all_tables(input_path)

    if not extracted:
        print("[오류] 추출할 표를 하나도 찾지 못했습니다. 시트에 '표(Table)'로 서식이 "
              "지정되어 있는지 엑셀에서 확인하세요.", file=sys.stderr)
        sys.exit(1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    save_tables(extracted, output_path)

    print(f"\n총 {len(extracted)}개 표를 '{output_path}' 에 저장했습니다.")
    if sheets_without_table:
        print(f"[확인 필요] 표가 지정되지 않아 건너뛴 시트: {sheets_without_table}")
        print("  -> 원본에서 해당 시트가 실제로 비어 있는지, 표 서식이 빠진 것인지 확인하세요.")


if __name__ == "__main__":
    main()


