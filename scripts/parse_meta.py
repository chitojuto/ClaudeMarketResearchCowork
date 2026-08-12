"""
scripts/parse_meta.py

시장별 meta.md (예: prompts/market/housing/meta.md) 를 파싱해
runs/{run_id}/slide_map.json 을 생성한다.

이 스크립트는 사람이 직접 수정하지 않는 산출물을 만든다. slide_map.json 을
고치고 싶으면 meta.md 를 고친 뒤 이 스크립트를 재실행한다. (README 9장)

사용법:
    python parse_meta.py \
        --meta prompts/market/housing/meta.md \
        --slides-dir inputs/slides \
        --prefix housing_data \
        --market housing_market \
        --run-id 2026-08 \
        --out runs/2026-08/slide_map.json

규칙 (README 3·6·9장 참고):
- meta.md 의 "### **Page N: 제목**" 헤딩과 "* **[위치] 차트명**: 계열(스타일), ..." 항목을 파싱한다.
- chart_id 는 P{page}-C{순번} 으로 자동 부여한다.
- 슬라이드 파일({prefix}_Page{N}.png)과 페이지 번호로 조인한다. 정렬은 반드시 int(page) 기준.
- meta 에 없는 페이지의 슬라이드는 slides_without_meta 에, 슬라이드가 없는 meta 페이지는
  meta_pages_without_slide 에 경고로 기록한다 (실행은 중단하지 않음).
- prefix 가 다른 파일이 슬라이드 폴더에 섞여 있으면 실행을 중단한다 (README 3장 중단 조건).
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PAGE_HEADING_RE = re.compile(r'^#{2,3}\s*\*\*Page\s+(\d+)\s*:\s*(.+?)\*\*\s*$')
CHART_LINE_RE = re.compile(r'^\*\s*\*\*\[(.+?)\]\s*(.+?)\*\*\s*:\s*(.*)$')
SLIDE_FILE_RE = re.compile(r'^(?P<prefix>.+)_Page(?P<page>\d+)\.(png|jpg|jpeg)$', re.IGNORECASE)
SERIES_ITEM_RE = re.compile(r'^(?P<name>.+)\((?P<style>[^()]+)\)$')


def split_series(series_str: str):
    """콤마로 시리즈 항목을 분리한다. 괄호 안의 콤마는 보존한다 (안전 장치)."""
    parts, buf, depth = [], [], 0
    for ch in series_str:
        if ch == '(':
            depth += 1
            buf.append(ch)
        elif ch == ')':
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == ',' and depth == 0:
            parts.append(''.join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append(''.join(buf).strip())
    return [p for p in parts if p]


def parse_series_item(item: str):
    """'수도권(주황색 막대)' -> {"name": "수도권", "style": "주황색 막대"}
    '강남3구(%)(초록색 점선)' -> {"name": "강남3구(%)", "style": "초록색 점선"}
    (마지막 괄호만 style 로, 그 앞은 전부 name 으로 처리)
    스타일 괄호가 없으면 style 은 빈 문자열."""
    m = SERIES_ITEM_RE.match(item)
    if m:
        return {"name": m.group("name").strip(), "style": m.group("style").strip()}
    return {"name": item.strip(), "style": ""}


def parse_meta(meta_text: str) -> dict:
    """meta.md 텍스트 -> {page_num: {"page_title": str, "charts": [...]}}"""
    pages = {}
    current_page = None

    for raw_line in meta_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        m_page = PAGE_HEADING_RE.match(line)
        if m_page:
            page_num = int(m_page.group(1))
            page_title = m_page.group(2).strip()
            current_page = page_num
            if current_page in pages:
                raise ValueError(f"meta.md 에 Page {current_page} 헤딩이 중복됩니다.")
            pages[current_page] = {"page_title": page_title, "charts": []}
            continue

        m_chart = CHART_LINE_RE.match(line)
        if m_chart:
            if current_page is None:
                # Page 헤딩보다 앞서 나온 차트 라인은 무시(설명/구분선 등)
                continue
            position = m_chart.group(1).strip()
            title = m_chart.group(2).strip()
            series_raw = m_chart.group(3).strip()
            series = [parse_series_item(s) for s in split_series(series_raw)]

            chart_index = len(pages[current_page]["charts"]) + 1
            chart_id = f"P{current_page}-C{chart_index}"

            pages[current_page]["charts"].append({
                "chart_id": chart_id,
                "position": position,
                "title": title,
                "series": series,
            })
            continue

        # 그 외 줄(구분선 "---", 일반 설명문 등)은 무시한다.

    return pages


def scan_slides(slides_dir: Path, prefix: str) -> dict:
    """slides_dir 안에서 {prefix}_Page{N}.ext 패턴 파일을 찾아 {page: filepath} 로 반환.
    prefix 가 다른 파일이 섞여 있으면 ValueError. (README 3장 중단 조건)"""
    found, mismatched = {}, []

    for f in sorted(slides_dir.iterdir()):
        if not f.is_file():
            continue
        m = SLIDE_FILE_RE.match(f.name)
        if not m:
            continue
        if m.group("prefix") != prefix:
            mismatched.append(f.name)
            continue
        page = int(m.group("page"))
        if page in found:
            raise ValueError(f"페이지 {page} 슬라이드가 중복됩니다: {found[page]} / {f}")
        found[page] = str(f)

    if mismatched:
        raise ValueError(
            f"prefix 불일치 슬라이드 발견 (기대 prefix='{prefix}'): {mismatched}"
        )
    return found


def build_slide_map(meta_pages: dict, slide_files: dict, market: str, prefix: str,
                     meta_path: str, run_id: str) -> dict:
    pages_out, slides_without_meta, meta_pages_without_slide = [], [], []

    all_pages = sorted(set(meta_pages.keys()) | set(slide_files.keys()))

    for page in all_pages:
        has_meta = page in meta_pages
        has_slide = page in slide_files

        if has_slide and not has_meta:
            slides_without_meta.append(Path(slide_files[page]).name)
            continue  # 차트 참조 없이 건너뜀

        if has_meta and not has_slide:
            meta_pages_without_slide.append(page)
            continue  # 이번 실행 슬라이드에 없으므로 제외

        pages_out.append({
            "page": page,
            "file": slide_files[page],
            "page_title": meta_pages[page]["page_title"],
            "charts": meta_pages[page]["charts"],
        })

    return {
        "run_id": run_id,
        "market": market,
        "prefix": prefix,
        "meta_file": meta_path,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pages": pages_out,
        "warnings": {
            "slides_without_meta": slides_without_meta,
            "meta_pages_without_slide": meta_pages_without_slide,
        },
    }


def main():
    ap = argparse.ArgumentParser(description="meta.md 를 파싱해 slide_map.json 을 생성한다.")
    ap.add_argument("--meta", required=True, help="meta.md 파일 경로")
    ap.add_argument("--slides-dir", required=True, help="슬라이드 이미지 폴더")
    ap.add_argument("--prefix", required=True, help="파일명 prefix (예: housing_data)")
    ap.add_argument("--market", required=True, help="market id (예: housing_market)")
    ap.add_argument("--run-id", required=True, help="run id (예: 2026-08)")
    ap.add_argument("--out", required=True, help="출력 slide_map.json 경로")
    args = ap.parse_args()

    meta_path = Path(args.meta)
    slides_dir = Path(args.slides_dir)
    out_path = Path(args.out)

    if not meta_path.exists():
        print(f"[오류] meta 파일을 찾을 수 없습니다: {meta_path}", file=sys.stderr)
        sys.exit(1)
    if not slides_dir.exists():
        print(f"[오류] 슬라이드 폴더를 찾을 수 없습니다: {slides_dir}", file=sys.stderr)
        sys.exit(1)

    try:
        meta_pages = parse_meta(meta_path.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"[오류] meta 파싱 실패: {e}", file=sys.stderr)
        sys.exit(1)

    if not meta_pages:
        print(f"[오류] meta 파일에서 Page 항목을 하나도 찾지 못했습니다: {meta_path}", file=sys.stderr)
        sys.exit(1)

    try:
        slide_files = scan_slides(slides_dir, args.prefix)
    except ValueError as e:
        print(f"[중단] {e}", file=sys.stderr)
        sys.exit(1)

    if not slide_files:
        print(f"[오류] '{args.prefix}' prefix 슬라이드를 찾지 못했습니다: {slides_dir}", file=sys.stderr)
        sys.exit(1)

    slide_map = build_slide_map(
        meta_pages, slide_files, args.market, args.prefix, str(meta_path), args.run_id
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(slide_map, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"슬라이드 맵 생성 완료: {out_path}")
    print(f"  - 처리된 페이지: {len(slide_map['pages'])}")
    if slide_map["warnings"]["slides_without_meta"]:
        print(f"  - meta 없는 슬라이드(건너뜀): {slide_map['warnings']['slides_without_meta']}")
    if slide_map["warnings"]["meta_pages_without_slide"]:
        print(f"  - 슬라이드 없는 meta 페이지: {slide_map['warnings']['meta_pages_without_slide']}")


if __name__ == "__main__":
    main()


