"""
scripts/verify_numbers.py

04_output/ 의 최종 산출물(요약문·발표원고)에 등장하는 수치가 00_data/metrics.json(사내 수치)
또는 02_search/search.json(외부 수치)에 실제로 존재하는 값인지 대조한다. (README 6장 Stage 3,
"scripts/verify_numbers.py 를 실행해 산출물의 모든 숫자가 metrics.json 또는 search.json 출처에
대응되는지 대조한다")

무엇을 검사하는가:
  - 단위가 붙은 숫자만 검사 대상으로 삼는다 (%, %p, 조원, 억원, 만원, 건, 호, 가구, 명, 점, 배 등).
    "3페이지", "'26年" 같은 페이지 번호·날짜 표기는 단위가 아니므로 대상에서 제외된다.
  - metrics.json 의 각 metric 은 value/compare_value/delta_abs(원본 스케일)와, 그 값에 *100 을
    적용한 후보(비율(0.025)로 저장된 값이 텍스트에서는 %(2.5%)로 표기되는 경우 대응)를 함께
    비교 후보로 삼는다. delta_pct 는 이미 % 스케일이므로 *100 을 적용하지 않는다.
  - metrics.json 에 없으면 search.json(findings/future_outlook 텍스트에 등장하는 단위 붙은 수치)과도
    대조한다. 대외 수치는 여기서 매칭된다.
  - 반올림 차이는 소수점 자릿수를 텍스트 표기 기준으로 맞춰 허용한다.

무엇을 검사하지 않는가 (한계 — 사람이 최종 확인해야 함, README 5장/조직 이용원칙과 동일한 취지):
  - 숫자가 맞게 인용됐는지는 확인하지만, 그 숫자가 붙은 서술(맥락·인과관계)이 사실인지는 검사하지 않는다.
  - 단위가 없는 숫자(예: 순위, 개수를 문장 속에 자연스럽게 쓴 경우)는 놓칠 수 있다.
  - 이 스크립트의 통과가 "수치가 100% 정확함"을 보장하지 않는다. 원문 대조는 여전히 필요하다.

사용법:
    python verify_numbers.py \
        --text runs/2026-08/04_output/2026-08_요약문.md \
        --text runs/2026-08/04_output/2026-08_발표원고.md \
        --metrics runs/2026-08/00_data/metrics.json \
        --search runs/2026-08/02_search/search.json \
        --out runs/2026-08/04_output/verification_report.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

# 단위가 뒤따르는 숫자만 검사 대상으로 삼는다. (페이지 번호·연/월/일 표기 등 오탐 방지)
UNITS = ["%p", "%", "조원", "억원", "만원", "천원", "원",
         "만 건", "건", "만 호", "호", "만 가구", "가구", "만 명", "명",
         "점", "배", "만 대", "대"]
UNITS_PATTERN = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))

NUMBER_RE = re.compile(
    r'(?P<sign>[+\-△]?)\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>' + UNITS_PATTERN + r')'
)


def extract_numbers(text: str):
    """텍스트에서 단위가 붙은 숫자를 (float값, 원문표기, 소수자릿수, 문맥스니펫) 튜플로 추출한다."""
    results = []
    for m in NUMBER_RE.finditer(text):
        raw_num = m.group("num").replace(",", "")
        sign = -1.0 if m.group("sign") == "△" else (-1.0 if m.group("sign") == "-" else 1.0)
        value = sign * float(raw_num)
        decimals = len(raw_num.split(".")[1]) if "." in raw_num else 0

        start = max(0, m.start() - 20)
        end = min(len(text), m.end() + 10)
        snippet = text[start:end].replace("\n", " ").strip()
        window_start = max(0, m.start() - CONTEXT_WINDOW_CHARS)
        window = text[window_start:m.start()]
        is_delta_context = bool(DELTA_CONTEXT_RE.search(window[-15:]))

        results.append({
            "value": value,
            "raw_text": m.group(0).strip(),
            "decimals": decimals,
            "context": snippet,
            "window": window,
            "is_delta_context": is_delta_context,
        })
    return results


TOKEN_RE = re.compile(r'[가-힣A-Za-z0-9]+')


def extract_keywords(*names: str) -> set:
    """시트명·시리즈명에서 2글자 이상 토큰을 뽑아 문맥 대조용 키워드로 쓴다."""
    tokens = set()
    for name in names:
        if not name:
            continue
        for tok in TOKEN_RE.findall(name):
            if len(tok) >= 2:
                tokens.add(tok)
    return tokens


def build_metric_candidates(metrics: list):
    """metrics.json 의 각 metric 에서 비교 후보 숫자들을 만든다.
    (value/compare_value/delta_abs 는 *100 스케일 후보도 함께 추가. delta_pct 는 그대로만.)

    candidate_kind 로 'delta'(전기/전년 대비 성격: delta_abs, delta_pct)와
    'point'(시점값: value, compare_value)를 구분해 둔다. 텍스트에 "대비/전월/전기/전년" 같은
    표현이 있으면 delta 후보를 먼저 찾아, 우연히 값이 같은 무관한 시점값에 잘못 매칭되는 것을
    줄인다. 또한 sheet/series 이름에서 뽑은 keywords 를 함께 저장해, 문맥(가까운 문장)에 그
    키워드가 등장하는 후보를 우선시한다 — 같은 kind 안에서도 값이 우연히 겹치는 무관한 지표
    (예: "가계신용"과 무관한 "M1/M2 비율"의 YoY 값이 우연히 같은 경우)를 걸러내기 위함이다.
    """
    candidates = []
    for m in metrics:
        keywords = extract_keywords(m.get("sheet", ""), m.get("series", ""))
        for field in ("value", "compare_value"):
            v = m.get(field)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                candidates.append({"value": float(v), "metric_id": m["metric_id"], "field": field,
                                    "kind": "point", "keywords": keywords})
                candidates.append({"value": float(v) * 100, "metric_id": m["metric_id"], "field": f"{field}*100",
                                    "kind": "point", "keywords": keywords})
        v = m.get("delta_abs")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            candidates.append({"value": float(v), "metric_id": m["metric_id"], "field": "delta_abs",
                                "kind": "delta", "keywords": keywords})
            candidates.append({"value": float(v) * 100, "metric_id": m["metric_id"], "field": "delta_abs*100",
                                "kind": "delta", "keywords": keywords})
        v = m.get("delta_pct")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            candidates.append({"value": float(v), "metric_id": m["metric_id"], "field": "delta_pct",
                                "kind": "delta", "keywords": keywords})
    return candidates


DELTA_CONTEXT_RE = re.compile(r'대비|전월|전기|전년|전분기|동기|MoM|YoY|QoQ')
CONTEXT_WINDOW_CHARS = 40


def build_search_candidates(search_data: dict):
    """search.json 의 findings/future_outlook 텍스트에서 단위 붙은 숫자를 후보로 추출한다."""
    candidates = []
    for result in search_data.get("research_results", []):
        for field in ("findings", "future_outlook"):
            text = result.get(field, "") or ""
            for n in extract_numbers(text):
                candidates.append({"value": n["value"], "topic": result.get("topic", ""), "field": field})
    return candidates


def values_match(extracted_value: float, extracted_decimals: int, candidate_value: float) -> bool:
    """반올림 허용 범위 내에서 두 값이 같은지 판단한다."""
    d = max(extracted_decimals, 0)
    if round(extracted_value, d) == round(candidate_value, d):
        return True
    # 표기 소수자리와 후보 소수자리가 달라 생기는 반올림 차이 허용 (1자리 기준 재확인)
    if round(extracted_value, 1) == round(candidate_value, 1):
        return True
    return False


def find_metric_match(n: dict, metric_candidates: list):
    """문맥이 '대비/전월/전년' 등이면 delta 성격 후보를 먼저 찾고, 아니면 point 성격을 먼저 찾는다.
    같은 kind 안에서도, sheet/series 키워드가 가까운 문맥에 등장하는 후보를 먼저 본다.
    이렇게 우선순위를 두는 이유: 값만으로 대조하면 우연히 같은 값을 가진 무관한 지표에
    잘못 매칭될 수 있다(예: '가계신용' 문장의 +0.7% 가 실제로는 무관한 'M1/M2 비율'의
    전년 대비 변화율과 우연히 같은 경우).
    """
    kinds_in_order = ("delta", "point") if n["is_delta_context"] else ("point", "delta")
    window = n["window"]

    for kind in kinds_in_order:
        # 1차: 같은 kind + 문맥에 sheet/series 키워드가 등장하는 후보
        for c in metric_candidates:
            if c["kind"] != kind:
                continue
            if not any(kw in window for kw in c["keywords"]):
                continue
            if values_match(n["value"], n["decimals"], c["value"]):
                return {"source": "metrics.json", "metric_id": c["metric_id"], "field": c["field"],
                        "context_match": True}
        # 2차: 같은 kind, 키워드 문맥 일치는 없지만 값은 일치
        for c in metric_candidates:
            if c["kind"] != kind:
                continue
            if values_match(n["value"], n["decimals"], c["value"]):
                return {"source": "metrics.json", "metric_id": c["metric_id"], "field": c["field"],
                        "context_match": False}
    return None


def verify_text(text: str, metric_candidates: list, search_candidates: list):
    matched, unmatched = [], []

    for n in extract_numbers(text):
        hit = find_metric_match(n, metric_candidates)
        if hit is None:
            for c in search_candidates:
                if values_match(n["value"], n["decimals"], c["value"]):
                    hit = {"source": "search.json", "topic": c["topic"], "field": c["field"]}
                    break

        entry = {
            "raw_text": n["raw_text"], "value": n["value"], "context": n["context"],
        }
        if hit:
            entry.update(hit)
            matched.append(entry)
        else:
            unmatched.append(entry)

    return matched, unmatched


def main():
    ap = argparse.ArgumentParser(description="최종 산출물의 수치를 metrics.json/search.json 과 대조한다.")
    ap.add_argument("--text", required=True, action="append",
                     help="검사할 텍스트 파일 경로 (여러 번 지정 가능: 요약문 + 발표원고)")
    ap.add_argument("--metrics", required=True, help="00_data/metrics.json 경로")
    ap.add_argument("--search", default=None, help="02_search/search.json 경로 (없으면 생략 가능)")
    ap.add_argument("--out", required=True, help="검증 리포트 출력 경로")
    args = ap.parse_args()

    metrics_path = Path(args.metrics)
    if not metrics_path.exists():
        print(f"[오류] metrics.json 을 찾을 수 없습니다: {metrics_path}", file=sys.stderr)
        sys.exit(1)
    metrics_data = json.loads(metrics_path.read_text(encoding="utf-8"))
    metric_candidates = build_metric_candidates(metrics_data.get("metrics", []))

    search_candidates = []
    if args.search:
        search_path = Path(args.search)
        if search_path.exists():
            search_data = json.loads(search_path.read_text(encoding="utf-8"))
            search_candidates = build_search_candidates(search_data)
        else:
            print(f"[경고] search.json 을 찾을 수 없어 외부 수치 대조를 건너뜁니다: {search_path}", file=sys.stderr)

    report = {"files": [], "passed": True, "unmatched_numbers": []}

    for text_path_str in args.text:
        text_path = Path(text_path_str)
        if not text_path.exists():
            print(f"[오류] 텍스트 파일을 찾을 수 없습니다: {text_path}", file=sys.stderr)
            sys.exit(1)
        text = text_path.read_text(encoding="utf-8")
        matched, unmatched = verify_text(text, metric_candidates, search_candidates)

        report["files"].append({
            "file": str(text_path),
            "total_numbers": len(matched) + len(unmatched),
            "matched_count": len(matched),
            "unmatched_count": len(unmatched),
            "matched": matched,
            "unmatched": unmatched,
        })
        if unmatched:
            report["passed"] = False
            report["unmatched_numbers"].extend(
                {"file": str(text_path), **u} for u in unmatched
            )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    total_unmatched = len(report["unmatched_numbers"])
    print(f"검증 리포트 생성 완료: {out_path}")
    print(f"  - 검사한 파일: {len(report['files'])}개")
    print(f"  - 미대응 수치: {total_unmatched}개")
    if total_unmatched:
        print("  - [확인 필요] 아래 수치는 metrics.json/search.json 에서 대응되는 값을 찾지 못했습니다:")
        for u in report["unmatched_numbers"]:
            print(f"      {u['raw_text']!r}  ...  \"{u['context']}\"")
        print("  - 이 목록에 있다고 반드시 오류인 것은 아니며(단위 표현 차이 등), "
              "실제 오류인지는 원문과 대조해 최종 확인해야 합니다.")
        sys.exit(1)


if __name__ == "__main__":
    main()


