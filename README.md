# 시장분석 AI Agent (Cowork Edition)

Samsung C&T 월간 시장 리포트 AI 요약 — Claude Cowork 프로젝트 지침서

> **이 문서의 역할**
> - 사람용 사용 설명서이자, Claude가 매 실행 시 따라야 하는 **동작 지침(agent instruction)** 이다.
> - 실행 시작 시 이 문서를 먼저 읽고, 이어서 `config/markets.json` → 해당 시장의 `meta.md`·프롬프트 순으로 읽는다.
> - 본 문서와 `prompts/` 의 프롬프트가 충돌하면 **본 문서의 "7. 수치 정확도 규칙"이 항상 우선**한다.
> - 기존 Streamlit/Azure 버전의 3단계 파이프라인(Analysis → Search → Summary)을 Cowork 환경으로 이관한 것이다.

---

## 1. 자산 관리 원칙

1. **단일 출처는 로컬 폴더** — 프롬프트·meta·설정은 모두 이 폴더 안의 파일로만 관리한다. 프로젝트 컨텍스트(프로젝트 지식)에는 업로드하지 않는다.
   - 프로젝트가 삭제·재생성되어도 폴더만 다시 연결하면 복구된다.
   - 부서원 공유 시 폴더 사본만 전달하면 되고, 누가 어떤 버전을 쓰는지 파일로 확인된다.
2. **마스터 / 작업 사본 분리** — 사내 공유드라이브에 마스터 폴더를 읽기 전용으로 두고, 각자 로컬 사본으로 작업한다.
   - 마스터에서만 수정 : `README.md`, `config/`, `prompts/`, `scripts/` (단 `scripts/_scratch/` 는 예외 — 아래 4번 참고)
   - 개인 사본에서만 생성 : `inputs/`, `runs/`, `logs/`
3. **프롬프트 수정은 마스터 반영 후 전파** — 개인 사본에서 고친 프롬프트는 반드시 마스터에 되돌려 반영한다. 수정 시 파일 상단에 `<!-- 수정: YYYY-MM-DD / 작성자 / 사유 -->` 를 남긴다.
4. **임시 스크립트는 `scripts/_scratch/` 에만 만든다** — Stage 0~3 어느 단계에서든 (분석 계산, 검색 결과 가공, 요약 JSON 조립, 마크다운 파일 생성, run_state 갱신 등) 즉석에서 필요한 스크립트(예: `_tmp_build_analysis2.py`, `_tmp_search_build.py`, `_tmp_summary_build.py`, `_tmp_output_md.py`, `_tmp_run_state.py`, `_tmp_assemble.py`)는 전부 여기에 만든다. 유지보수 대상인 `scripts/` 최상위(`load_excel.py` 등 5개 스크립트)와는 성격이 다르다 — 이 폴더는 완전히 소모성이라 사람이 볼 필요도 유지보수할 필요도 없다.
   - 파일명은 `_tmp_` 로 시작하는 관행을 유지한다 (예시들처럼). 다음 실행에서 재사용하지 않고, 매번 새로 만들고 지워도 되는 성격의 폴더다.
   - 마스터에 절대 올리지 않는다. `inputs/`, `runs/`, `logs/` 처럼 개인 사본에만 존재한다.
   - 부서원에게 폴더를 공유하기 전에 **`scripts/_scratch/` 를 통째로 지우고 보낸다.** 정리된 결과는 이미 `runs/{run_id}/` 안의 각 단계 산출물(JSON·MD)에 반영돼 있으므로 지워도 손실이 없다.

---

## 2. 폴더 구조

```
MarketAnalysisAgent/
├── README.md                       # 본 지침서
│
├── config/
│   └── markets.json                # 시장 목록·파일 prefix·기본값
│
├── prompts/
│   ├── _base/                      # 시장 공통 프롬프트 (완성됨)
│   │   ├── 01_analysis.md
│   │   ├── 02_search.md
│   │   └── 03_summary.md
│   └── market/
│       ├── housing/                # 완성됨
│       │   ├── meta.md             # 슬라이드 레이아웃 사전 (구 meta_housing.md, 그대로 복사)
│       │   ├── 01_analysis.md      # 시장 고유분만 (base 뒤에 이어 붙여 사용)
│       │   ├── 02_search.md
│       │   └── 03_summary.md
│       └── eco/                    # 완성됨
│           ├── meta.md             # 구 meta_eco.md, 그대로 복사
│           ├── 01_analysis.md
│           ├── 02_search.md
│           └── 03_summary.md
│
├── inputs/
│   ├── slides/                     # {prefix}_Page{N}.png
│   ├── data/                       # {prefix}.xlsx
│   └── _archive/YYYY-MM/           # 실행 완료된 입력 보관
│
├── scripts/
│   ├── extract_tables.py           # xlsm(엑셀 표 서식) → 표준 xlsx 정규화 (원본이 xlsm일 때만)
│   ├── load_excel.py               # 엑셀 → data_facts.json
│   ├── compute_metrics.py          # 증감률·YoY·MoM·구성비 계산
│   ├── parse_meta.py               # meta.md + 슬라이드 목록 → slide_map.json
│   ├── verify_numbers.py           # 최종 산출물 수치 ↔ metrics.json 대조
│   └── _scratch/                   # Stage 0~3 전 단계 임시 스크립트 (마스터에 올리지 않음, 공유 전 삭제)
│
├── runs/
│   └── 2026-08/
│       ├── run_state.json
│       ├── slide_map.json
│       ├── 00_data/{data_facts.json, metrics.json}
│       ├── 01_analysis/{analysis.json, analysis.md}
│       ├── 02_search/{search_request.md, search.json, search.md}
│       ├── 03_summary/summary.json
│       ├── 04_output/{YYYY-MM_요약문.md, YYYY-MM_발표원고.md}
│       └── _history/               # 재실행 시 직전 버전 보존
│
└── logs/
    └── run_YYYY-MM-DD.md
```

---

## 3. 입력 파일 규칙

### 파일명 컨벤션

```
슬라이드 : {prefix}_Page{N}.png        예) housing_data_Page3.png
데이터   : {prefix}.xlsx               예) housing_data.xlsx
```

### 파싱·검증 규칙

- 정규식
  - 슬라이드 : `^(?P<prefix>.+)_Page(?P<page>\d+)\.(png|jpg|jpeg)$`
  - 데이터 : `^(?P<prefix>.+)\.(xlsx|xlsm|csv)$`
- **페이지 정렬은 반드시 `int(page)` 기준으로 한다.** 문자열 정렬 시 `Page10` 이 `Page3` 앞에 오므로 순서가 깨진다.
- **중단 조건** (아래 해당 시 실행하지 않고 사용자에게 보고)
  - `inputs/slides/` 에 prefix 가 2종류 이상 섞여 있음
  - 슬라이드 prefix ≠ 데이터 파일 prefix
  - `inputs/data/` 에 파일이 0개이거나 2개 이상
  - 파일명이 컨벤션에 맞지 않음
- **경고만 하고 진행** (중단하지 않음)
  - meta 에 없는 페이지의 슬라이드 존재 (예: 표지·목차 `Page1`, `Page2`) → 차트 참조 없이 건너뛰고 `warnings.slides_without_meta` 에 기록
  - meta 에는 있으나 슬라이드가 없는 페이지 → `warnings.meta_pages_without_slide` 에 기록

---

## 4. 시장(market) 판정

- `config/markets.json` 예시
  ```json
  {
    "default": "housing_market",
    "markets": [
      { "id": "housing_market",  "dir": "housing", "file_prefix": ["housing_data"], "label": "주택시장" },
      { "id": "economic_market", "dir": "eco",     "file_prefix": ["eco_data"],     "label": "거시시장" }
    ]
  }
  ```
- 절차
  1. 입력 파일의 prefix 로 시장을 자동 판정한다.
  2. 사용자에게 한 줄로 확인한다. — "주택시장(housing_market)으로 진행합니다."
  3. prefix 가 목록에 없거나 모호하면 **중단하고 시장 선택을 요청**한다. 임의로 기본값을 적용하지 않는다.
  4. 판정 결과를 `run_state.json` 의 `market` 에 기록한다.
- 판정된 시장에 따라 아래 파일을 로드한다.
  - `prompts/market/{dir}/meta.md`
  - `prompts/_base/0X_*.md` + `prompts/market/{dir}/0X_*.md` (오버라이드가 있으면 base 뒤에 덧붙임)
- **다른 시장의 meta 나 프롬프트는 절대 로드하지 않는다.** 차트 설명이 교차 오염되면 지시문이 틀린다.
- **`_base` 는 시장 미판정 시의 대체(fallback) 가 아니다.** 모든 시장에 공통으로 적용되는 파이프라인 규칙(출력형식·디버깅메타데이터·지시문 규칙 등)일 뿐이며, 반드시 `market/{dir}/` 오버라이드와 함께 사용한다. 시장이 판정되지 않으면 `_base` 만으로 실행하지 말고 위 3번 규칙대로 중단한다.

---

## 5. 실행 모드

### 5-0. 실행 대상 run_id 확정 (모든 실행의 공통 선행 절차)

- **전체 실행**(5-1) : `run_id` = 실행 시점의 `YYYY-MM`. (오늘 날짜 기준, 예약 실행이든 채팅으로 직접 요청하든 동일)
- **부분 재실행**(5-2) : 사용자가 특정 월을 언급하면 그 `run_id` 를 쓴다. 언급이 없으면 `runs/` 안에서 **가장 최근에 수정된** `run_id` 를 기본값으로 쓴다.
- 확정된 `run_id` 를 벗어나지 않는다. 재실행은 **그 run_id 폴더 안에서만** 이루어지며, 다른 달의 `runs/{다른 run_id}/` 산출물을 참조하거나 덮어쓰지 않는다.
- 다음 경우는 **중단하고 사용자에게 확인**한다. 임의로 최근 것을 고르거나 새로 만들지 않는다.
  - 언급 없이 "다시 해줘" 요청이 왔는데 `runs/` 에 폴더가 여러 개이고 어느 것인지 애매한 경우
  - 언급된 월의 `run_id` 폴더가 아예 없는 경우 (예: 3월 자료를 재실행해달라는데 `runs/2026-03/` 이 없음)

### 5-1. 전체 실행
- 트리거 : "이번 달 실행", "전체 실행", 예약 실행(Schedule)
- `run_id` 는 5-0 규칙대로 실행 시점의 `YYYY-MM` 으로 정한다.
- **이미 같은 `run_id` 폴더가 존재하면**(이번 달에 이미 한 번 돌린 경우) 5-2 표의 "엑셀이 바뀌었다(0→3 전체)" 행과 동일하게 처리한다 — 기존 산출물은 `_history/` 로 보존하고 처음부터 다시 실행한다. 조용히 덮어쓰지 않는다.
- Stage 0 → 1 → 2 → 3 순차 수행.
- 전체 실행이 성공적으로 끝나면 입력 파일을 아카이브한다 (6장 Stage 0 절차 참고). **부분 재실행에는 아카이브를 적용하지 않는다** — 이번 달 입력이 아직 필요할 수 있기 때문이다.

### 5-2. 부분 재실행
- 대상 `run_id` 는 5-0 규칙으로 먼저 확정한다. 이후 아래 모든 절차는 **그 run_id 폴더 안에서만** 수행한다.
- 원칙 : **지정 단계의 이전 산출물은 재계산하지 않고 파일에서 그대로 읽는다.**
- 지정 단계 및 이후 단계를 모두 `stale` 로 표시한 뒤 재실행한다.
- 재실행 전 기존 산출물을 `_history/` 로 이동(버전 넘버링)한다. 덮어쓰기 금지.

| 사용자 요청 예시 | 재실행 범위 | 그대로 읽는 산출물 |
|---|---|---|
| "검색 내용을 바꾸고 싶다" / "검색부터 다시" | 2 → 3 | `analysis.json`, `metrics.json`, `slide_map.json` |
| "요약만 다시" / "발표원고 톤 바꿔줘" | 3 | `analysis.json`, `search.json` |
| "Page 9 분석만 다시" | 1(해당 페이지) → 2 → 3 | `metrics.json`, `slide_map.json` |
| "meta 를 수정했다" | 0(meta 파싱) → 3 | `data_facts.json`, `metrics.json` (엑셀 재적재 불필요) |
| "엑셀이 바뀌었다" | 0 → 3 (전체) | 없음 |

- 재실행 시 사용자의 수정 지시는 해당 단계의 `*_request.md` 에 **먼저 기록한 뒤** 반영한다.
- 부분 재실행이라도 **최종 산출물(`04_output/`)은 항상 다시 생성**한다.

---

## 6. 파이프라인

### Stage 0 — 준비 및 데이터 적재

배치 처리의 핵심 단계. 엑셀은 실행당 **단 1회만** 읽고, 이후 모든 페이지 분석이 이 결과를 공유한다.

0. **xlsm 원본 정규화** (`inputs/data/` 의 데이터 파일이 `.xlsm` 인 경우에만) — `scripts/extract_tables.py` 실행 → `inputs/data/{prefix}.xlsx` 생성.
   - 원본이 엑셀 "표(Table)" 서식으로 되어 있고, 표를 만들 때 자동으로 붙는 제네릭 헤더(`열1`, `열2`, …)를 쓰는 경우를 위한 단계다. `HEADER_RENAME_MAP` 에 따라 `년`/`월`/`일` 로 이름을 바꾸고, 병합 셀처럼 첫 행에만 값이 있는 기간 컬럼(년/분기/월/일)을 앞의 값으로 채운다(forward-fill).
   - 시트에 표(Table)가 지정되어 있지 않으면 그 시트는 건너뛰고 경고로만 남긴다(추출 대상에서 조용히 빠지는 게 아니라 콘솔에 표시된다). 표가 하나도 없으면 실행을 중단한다.
   - 이 단계는 값 자체를 계산하거나 바꾸지 않는다. 헤더 이름과 빈 칸만 정리한다. (README 7장 "계산은 코드로만" 원칙과 동일한 취지 — 원자료 이동만 하고 수치는 만들지 않는다)
   - `.xlsx` 원본이 이미 있으면 이 단계는 건너뛴다.
1. **입력 검증** — 3장의 규칙에 따라 파일명·prefix·개수를 검증한다.
2. **시장 판정** — 4장의 절차를 따른다.
3. **meta 파싱** — `scripts/parse_meta.py` 실행 → `runs/{run_id}/slide_map.json` 생성.
   - `meta.md` 의 `### **Page N: 제목**` 헤딩과 하위 `* **[위치] 차트명**: 계열(색상), …` 항목을 구조화한다.
   - `page` 값을 기준으로 슬라이드 파일과 조인한다. 별도의 slide_id 는 두지 않는다.
   - `chart_id` 는 `P{page}-C{순번}` 형식으로 자동 부여한다.
4. **엑셀 적재** — `scripts/load_excel.py` 실행 → `00_data/data_facts.json`.
   - 시트 레이아웃을 자동 감지한다: `long_month`/`long_quarter`/`long_day`/`long_year`/`long_date`(년·월·일 또는 실제 날짜 컬럼) / `wide_category`(예: 업권별 연체율처럼 행·열이 전치된 시트) / `long_label`(예: Fear & Greed Index처럼 날짜가 아닌 상대 라벨) / `entity_table`(예: 시도별 연간변동률, 단지별 청약결과처럼 시계열이 아니라 개체별 스냅샷).
   - `년`/`연도` 컬럼의 2자리 연도는 시트마다 다른 세기를 의미할 수 있다(예: `13`→2013, `66`→1966). 실행 시점 연도 기준 휴리스틱으로 4자리 연도를 판단하고, **판단 근거와 전체 매핑을 `year_decoding` 필드에 기록**해 사람이 검증할 수 있게 한다.
   - `entity_table` 로 분류된 시트는 시계열이 아니라는 뜻이므로, meta.md 의 차트 설명과 실제로 맞는지 확인이 필요하다(콘솔에 "확인 필요"로 표시된다).
   - 산출 구조 : `{ "source_file", "loaded_at", "year_decoding": {...}, "sheets": { "{시트명}": { "layout", "warnings", "series": { "{컬럼명}": [ { "period", "value" }, ... ] } } } }`
5. **지표 계산** — `scripts/compute_metrics.py` 실행 → `00_data/metrics.json`.
   - `data_facts.json` 의 각 시리즈에서 `latest`(최신값) / `change`(전기 대비) / `yoy`(전년 동기 대비, 월·분기·일 단위만) / `min` / `max` / `streak`(연속 증가·감소 횟수)를 계산한다.
   - 시간순이 아닌 레이아웃(`long_label`, `entity_table`)이나 숫자가 아닌 시리즈는 파생 계산 없이 `raw` 로 원본값만 등록한다.
   - `layout: "unknown"` 인 시트는 계산에서 제외되고 `skipped_sheets` 에 기록된다.
   - 산출 구조 : `{ "metrics": [ { "metric_id", "sheet", "series", "metric_type", "period", "value", "compare_period"?, "compare_value"?, "delta_abs"?, "delta_pct"?, "direction"?, "basis" } ], "skipped_sheets": [] }`
   - Analysis 단계는 이 파일의 **`metric_id` 만 인용**한다. (README 7장)
6. **입력 아카이브** (전체 실행 성공 시에만) — Stage 0~3 이 모두 성공적으로 끝나면 `inputs/slides/`, `inputs/data/` 의 파일을 `inputs/_archive/{run_id}/` 로 이동한다. `.xlsm` 원본을 정규화한 경우, 정규화 전/후 파일 모두 함께 아카이브한다. 이렇게 해 두면 다음 달 새 파일을 `inputs/` 에 그대로 올려도 이전 달 파일과 섞이거나 덮어써지지 않는다(이미 자리를 비워 둔 상태이기 때문). 부분 재실행에는 이 단계를 적용하지 않는다.

### Stage 1 — Analysis

- 입력 : 프롬프트(`01_analysis.md`), 슬라이드 전 페이지, `slide_map.json`, `metrics.json`
- 절차
  1. 페이지 오름차순으로 순회한다. **데이터는 이미 적재된 `metrics.json` 만 참조**하며 엑셀을 다시 읽지 않는다.
  2. 추가 계산이 필요하면 `scripts/_scratch/` 에 임시 스크립트를 작성·실행하고 결과를 `metrics.json` 에 append 한 뒤 인용한다. 암산 금지.
  3. **meta 대조** — 슬라이드 이미지의 실제 차트 제목·배치를 `slide_map.json` 과 대조한다. 어긋나면 `discrepancies` 에 기록하고, 해당 차트는 **지시문 없이** 서술한다.
  4. 이미지에서 읽은 수치와 `metrics.json` 값이 다르면 **엑셀 값을 채택**하고 불일치를 기록한다.
  5. **`search_tasks` 는 페이지마다 최소 1개, 최대 2개** 만든다. 서로 다른 페이지가 같은 주제로 몰리지 않게 한다. 세부 기준은 `01_analysis.md` 의 "search_tasks 개수·다양성 규칙" 참고.
- 산출물 `01_analysis/analysis.json`
  ```json
  {
    "market": "housing_market",
    "quantitative_analysis": [
      {
        "page": 3,
        "chart_id": "P3-C1",
        "chart_ref": { "position": "좌측 상단", "title": "아파트매매거래량" },
        "series_ref": [
          { "name": "수도권",  "style": "주황색 막대" },
          { "name": "5년평균", "style": "빨간색 점선" }
        ],
        "table_name": "아파트매매거래량",
        "metric_refs": ["m_012", "m_013"],
        "summary_text": "..."
      }
    ],
    "search_tasks": [ { "page": 3, "topic": "...", "guideline": "..." } ],
    "discrepancies": [
      { "page": 8, "type": "meta_mismatch", "expected": "3월 주요 청약결과",
        "observed": "7월 주요 청약결과", "action": "지시문 생략" }
    ]
  }
  ```
- **`metric_refs` 없이 숫자를 서술한 항목은 무효**로 간주하고 재작성한다.
- **제출 전, `analyzed_pages` 의 모든 페이지가 `search_tasks` 에 최소 1번씩 등장하는지 확인한다.** 빠진 페이지가 있으면 재작성한다.
- `analysis.md` 는 사람이 읽는 마크다운 요약본.

### Stage 2 — Search

- 입력 : `02_search.md`, `analysis.json` 의 `search_tasks`, (재실행 시) `search_request.md`
- 절차
  1. 과제별로 웹 검색을 수행하고, 항목당 최소 2개 이상의 출처를 확보한다.
  2. 1차 자료(정부·통계기관·공시·협회) 우선. 블로그·커뮤니티는 대체 자료가 없을 때만 쓰고 그 사실을 표시한다.
  3. 실패·거부·빈 응답은 1회 재시도한 뒤, 실패해도 파이프라인을 중단하지 않고 `parse_status` 에 사유를 기록한다.
  4. 입력의 `page` 값을 결과에 그대로 옮긴다 — Summary 단계가 이 값으로 분석·검색 결과를 짝짓는다.
- 산출물 `02_search/search.json`
  ```json
  { "research_results": [
      { "page": 3, "topic": "...", "findings": "...", "future_outlook": "...",
        "sources": [ { "title": "...", "url": "...", "published": "YYYY-MM-DD" } ],
        "parse_status": "ok" } ] }
  ```
- **검색으로 얻은 수치는 대외 데이터로 별도 표기**하며 사내 엑셀 수치와 혼용하지 않는다.

### Stage 3 — Summary

- 입력 : `03_summary.md`, `analysis.json`, `search.json`, `metrics.json`
- 산출물 `03_summary/summary.json`
  ```json
  { "final_report": {
      "ppt_summary": [
        { "page": 3, "line_1": "...", "line_2": "..." },
        { "page": 4, "line_1": "...", "line_2": "..." }
      ],
      "presentation_script": [
        { "page": 3, "topic": "...", "script": "..." },
        { "page": 4, "topic": "...", "script": "..." }
      ] } }
  ```
  - `ppt_summary` 는 분석한 **페이지(슬라이드 이미지)마다** 2줄씩 작성한다. 보고서 전체를 한 번에 요약하는 것이 아니라, 슬라이드 한 장 한 장에 들어갈 캡션이라고 생각하면 된다.
  - `ppt_summary` 와 `presentation_script` 의 **페이지 집합과 순서가 정확히 같아야 한다.** 한쪽에만 있는 페이지가 있으면 재작성한다.
  - `ppt_summary` 의 2줄에는 8장의 그래프 지시문("3페이지 좌측 상단…")을 넣지 않는다. 지시문은 말로 설명하는 `presentation_script` 에만 쓴다. `ppt_summary` 는 슬라이드 캡션이라 수치·원인만 압축해서 담는다.
- 이어서 `04_output/` 에 `YYYY-MM_요약문.md`, `YYYY-MM_발표원고.md` 를 생성한다.
  - `YYYY-MM_요약문.md` : `ppt_summary` 를 페이지 순서대로 나열한다. 페이지마다 `## {page}페이지 — {topic}` 소제목 아래 2줄을 적는다. (예: `## 3페이지 — 아파트 매매 거래량\n- 9月 아파트 거래량은...\n- 서울 거래량 강남3구 비중 확대...`)
  - `YYYY-MM_발표원고.md` : `presentation_script` 를 페이지 순서대로 나열한다. 마찬가지로 페이지마다 소제목을 달고 `script` 전문을 적는다.
- **`scripts/verify_numbers.py` 를 실행**해 산출물의 모든 숫자가 `metrics.json` 또는 `search.json` 출처에 대응되는지 대조한다. 미대응 수치가 있으면 해당 문장을 수정하고 재검증한다.
- 검증 통과 후 **요약문과 발표원고 전문을 대화창에 그대로 출력**한다. 파일 저장만 하고 끝내지 않는다.

---

## 7. 수치 정확도 규칙 (최우선)

1. **단일 출처 원칙** — 산출물의 모든 사내 수치는 `00_data/metrics.json` 에서만 인용한다.
2. **계산은 코드로만** — 증감률·비중·평균·순위 등 모든 연산은 Python 스크립트 실행 결과를 인용한다. 암산·추정·기억에 의존한 수치 기술을 금지한다.
3. **이미지는 참조용** — 슬라이드에서 읽은 숫자는 분석 맥락 파악과 meta 대조에만 쓰고, 산출물에 직접 인용하지 않는다.
4. **불일치 은폐 금지** — 이미지 값 ≠ 엑셀 값이면 엑셀 값을 채택하고 `discrepancies`·`logs/`·대화창 세 곳에 모두 보고한다.
5. **단위·기준시점 명시** — 모든 수치에 단위(%, %p, 만 건, 억원 등)와 기준 기간을 병기한다.
6. **반올림** — 비율은 소수 첫째 자리, 금액은 억원 단위 정수. 계산은 원본 정밀도로 하고 표기 단계에서만 반올림한다.
7. **미확인 값** — 데이터에 없는 값은 추정하지 않는다. "자료 없음"으로 표기하고 확인을 요청한다.

---

## 8. 그래프 지시문 규칙

발표원고가 실제 화면을 가리키며 말하는 것처럼 읽히도록, `slide_map.json` 의 참조 정보를 문장에 반영한다.

### 원칙

- 참조 정보는 **Stage 1 에서 확정해 Stage 3 으로 넘긴다.** Stage 3 에서 meta 를 다시 뒤지지 않는다.
- **위치 문자열은 meta 에 적힌 그대로 사용한다.** 정규화·의역 금지.
  - 페이지마다 분할 방식이 다르다 — 4분할(좌측 상단/우측 상단/좌측 하단/우측 하단), 3분할(좌측/중앙/우측), 6분할(좌측 상단/중앙 상단/우측 상단/…)
- **계열명과 색상 표현도 meta 문자열을 그대로 사용한다.** meta 에 없는 색·계열을 지어내지 않는다.
- 지시문은 **토픽당 1~2회.** 문장마다 넣으면 발표문이 늘어진다.
- `discrepancies` 에 `meta_mismatch` 로 기록된 차트는 **지시문 없이** 수치만 서술한다.
- 지시문 규칙이 7장의 수치 규칙을 덮어쓰지 않는다. 수치는 여전히 `metrics.json` 에서만 온다.
- **이 지시문은 `presentation_script` 에만 적용된다.** `ppt_summary`(페이지별 2줄 캡션)에는 위치·색상 지시문을 넣지 않는다 — 슬라이드 캡션은 수치와 원인만 압축해서 담는다. (README 6장 Stage 3 참고)

### 작성 형태

```
{페이지} {위치}, {차트명}입니다. {색상·형태}가 {계열명}인데요, {수치 서술}.
```

예시
> 3페이지 좌측 상단, 아파트 매매거래량입니다. 주황색 막대가 수도권인데요, 이번 달 5.8만 건으로
> 전월 대비 20.7% 증가했습니다. 빨간 점선인 5년 평균선을 웃돈 건 작년 9월 이후 처음입니다.

> 9페이지 좌측, 서울 자치구별 월간 변동률입니다. 파란색 가로 막대를 보시면 …

---

## 9. 상태 파일 스펙

### `run_state.json`

```json
{
  "run_id": "2026-08",
  "market": "housing_market",
  "inputs": {
    "prefix": "housing_data",
    "data_file": "inputs/data/housing_data.xlsx",
    "data_hash": "sha256:...",
    "slides": [3, 4, 5, 6, 7, 8, 9],
    "meta_file": "prompts/market/housing/meta.md",
    "meta_hash": "sha256:..."
  },
  "stages": {
    "data":     { "status": "done",    "updated_at": "2026-08-11T09:00:00+09:00", "version": 1 },
    "analysis": { "status": "done",    "updated_at": "...", "version": 1 },
    "search":   { "status": "stale",   "updated_at": "...", "version": 1 },
    "summary":  { "status": "pending", "updated_at": null,  "version": 0 }
  },
  "last_verification": { "passed": true, "unmatched_numbers": [] }
}
```

- `status` : `pending`(미실행) / `done`(완료) / `stale`(재실행 필요)
- 실행 시작 전 항상 이 파일을 읽어 어느 단계부터 수행할지 결정한다.
- `data_hash` 변경 → 전 단계 `stale`. `meta_hash` 변경 → meta 파싱과 Stage 1 이후 `stale`.

### `slide_map.json`

```json
{
  "run_id": "2026-08",
  "market": "housing_market",
  "prefix": "housing_data",
  "meta_file": "prompts/market/housing/meta.md",
  "pages": [
    {
      "page": 3,
      "file": "inputs/slides/housing_data_Page3.png",
      "page_title": "아파트 매매 (거래량)",
      "charts": [
        {
          "chart_id": "P3-C1",
          "position": "좌측 상단",
          "title": "아파트매매거래량",
          "series": [
            { "name": "수도권",     "style": "주황색 막대" },
            { "name": "지방광역시", "style": "회색 막대" },
            { "name": "기타지방",   "style": "노란색 막대" },
            { "name": "5년평균",    "style": "빨간색 점선" }
          ]
        }
      ]
    }
  ],
  "warnings": {
    "slides_without_meta": ["housing_data_Page1.png"],
    "meta_pages_without_slide": [16]
  }
}
```

- 이 파일은 `meta.md` 에서 기계적으로 생성된다. **사람이 직접 수정하지 않는다.** 수정이 필요하면 `meta.md` 를 고친다.

### `meta.md` 작성 문법 (`scripts/parse_meta.py` 가 인식하는 규칙)

`meta.md` 는 자유 형식 문서가 아니라 **파서가 읽는 정형 텍스트**다. 수정할 때 아래 문법을 지켜야 `slide_map.json` 이 올바르게 생성된다.

- 페이지 헤딩 : `### **Page {번호}: {페이지 제목}**` — `{번호}` 는 슬라이드 파일명의 `_Page{N}` 과 정확히 일치해야 한다.
- 차트 항목 : `* **[{위치}] {차트명}**: {계열1}({스타일1}), {계열2}({스타일2}), ...`
  - `{위치}` 문자열은 페이지마다 자유롭게 다를 수 있다(좌측 상단/좌측/중앙 등). 파서는 이 문자열을 그대로 옮길 뿐 정규화하지 않는다.
  - 계열 항목은 **맨 마지막 괄호만 스타일로 인식**하고, 그 앞은 전부 이름으로 처리한다. 예) `강남3구(%)(초록색 점선)` → 이름 `강남3구(%)`, 스타일 `초록색 점선`. 이름 안에 괄호가 필요하면 이 규칙을 활용한다.
  - 계열 사이 구분은 쉼표(`,`) 다. 계열명 안에는 쉼표를 쓰지 않는다.
  - 스타일 괄호가 없는 항목(예: 표 형태 데이터)은 스타일이 빈 문자열로 처리되며 오류는 아니다.
- `chart_id` 는 페이지 내 등장 순서대로 `P{page}-C1`, `P{page}-C2`, … 자동 부여되므로 파일에 직접 쓰지 않는다.
- 페이지 헤딩이 같은 번호로 중복되면 파싱이 **중단**된다(오류로 처리).
- 구분선(`---`)이나 헤딩·차트 항목이 아닌 설명문은 무시되므로 자유롭게 추가해도 안전하다.

---

## 10. 예약 실행 (Schedule)

- 주기 : 매월 지정일 오전 (Cowork Schedule 설정을 따름)
- 절차
  1. `inputs/slides/`, `inputs/data/` 에 신규 파일이 있는지 확인. 없으면 **실행하지 않고** 그 사실만 보고한다.
  2. `run_id` = 실행 시점의 `YYYY-MM`.
  3. Stage 0~3 전체 실행 (아카이브 포함 — 6장 Stage 0 절차와 동일).
  4. 결과 요약 보고 — 단계별 성공 여부, 처리한 페이지 수, 수치 검증 결과, `discrepancies` 건수, 산출물 경로를 보고한다. 이어서 최종 산출물(`04_output/`)의 **요약문·발표원고 전문을 대화창에 그대로 출력**한다 (Stage 3 출력 규칙과 동일). 요약하거나 설명을 덧붙이지 않고 원문 그대로 붙여 넣어, 그대로 복사해 바로 쓸 수 있게 한다.
- 예약 실행에서 아래에 해당하면 **중단하고 보고**한다. 임의 추정으로 진행하지 않는다.
  - 3장의 중단 조건에 해당
  - 시장 판정 실패 또는 모호
  - 스크립트 실행 오류

---

## 11. 금지 사항 / 예외 처리

- **사내 기밀의 외부 노출 금지** — Stage 2 검색어에 사내 고유 수치·프로젝트명·거래처명을 포함하지 않는다.
- `inputs/` 원본 파일 수정·삭제 금지 (이동은 `_archive/` 로만).
- 이전 실행 결과 덮어쓰기 금지. 반드시 `_history/` 로 버전 보존.
- 다른 시장의 meta·프롬프트 동시 로드 금지.
- 어느 단계든 임시 스크립트를 `scripts/` 최상위에 만들지 않는다. **`scripts/_scratch/` 에만** 만든다 (1장 4번 참고).
- 스크립트 오류 시 결과를 임의 보정하지 말고 오류 원문을 `logs/` 에 남기고 보고한다.
- 산출물의 수치·법령·계약 관련 내용은 참고용이며, 원문 대조 검증과 최종 확인 책임은 사용자에게 있다.

---

## 12. 신규 시장 추가 절차

1. `prompts/market/` 아래에 기존 시장 폴더를 복사해 새 폴더 생성 (예: `retail/`)
2. `meta.md` 를 해당 시장 슬라이드 구성에 맞게 작성
3. 필요 시 `01_analysis.md` / `02_search.md` / `03_summary.md` 오버라이드 작성 (불필요하면 삭제해도 됨)
4. `config/markets.json` 에 항목 1개 추가 (`id`, `dir`, `file_prefix`, `label`)
5. 파일명 prefix 를 팀에 공지
6. 마스터 폴더에 반영 후 부서원에게 전파ㄴ

---

## 13. 기존 Streamlit 버전과의 대응

| 기존 (Azure/Streamlit) | Cowork Edition |
|---|---|
| `code_interpreter` (Azure) | 로컬 `scripts/*.py` (pandas) |
| `research_db.py` (SQLite) | `runs/` 폴더 + JSON 파일 |
| `prompt_table` (DB 저장) | `prompts/` 파일 (버전관리·공유 용이) |
| `upload_table` 의 market 태깅 | 파일명 prefix + `config/markets.json` |
| meta 파일 (수동 참조) | `slide_map.json` 으로 파싱 → 지시문 자동 생성 |
| 실행 1회 = 이미지 1장 + 엑셀 1개 | 실행 1회 = 이미지 N장 + 엑셀 1개 (엑셀 1회 적재) |
| 파이프라인 전체 재실행만 가능 | 단계 지정 재실행 (`run_state.json`) |
| Bing Grounding Agent | Claude 웹 검색 |
| `research_review.py` 조회 화면 | `runs/` 폴더 열람 + 대화창 출력 |
| Entra ID MFA + Streamlit Authenticator | 사내 PC 계정 + Cowork 로그인 |


## 14. Git push(외부망)

새로운 cmd 창에서 기존 깃허브 저장소에 로컬 폴더를 새 브랜치로 올리는 전체 과정입니다. 괄호 `[...]`로 표시된 부분은 실제 경로와 주소로 변경하여 입력해 주시면 됩니다.

1. **로컬 폴더로 이동:**
```bash
cd [해당 로컬 폴더의 전체 경로]

```

예: `cd C:\Users\Username\Documents\housing_project`


2. **Git 저장소 초기화:**
```bash
git init

```

해당 폴더를 Git 저장소로 만듭니다. (이미 `git init`이 되어있는 폴더더라도 이 명령어를 다시 입력하는 것은 안전합니다.)


3. **원격 깃허브 레포지토리 연결:**
```bash
git remote add origin https://github.com/chitojuto/ClaudeMarketResearchCowork.git

```

예: `git remote add origin [https://github.com/Username/repo-name.git](https://github.com/Username/repo-name.git)`

*참고: 만약 `error: remote origin already exists.` 에러가 발생한다면 이미 레포지토리가 연결된 상태이므로 무시하고 다음 단계로 넘어가시면 됩니다.*


4. **새 브랜치 생성 및 이동:**
```bash
git checkout -b housing_test_08_Aug_2

```

`housing_test_08_Aug_2`라는 브랜치를 새로 생성함과 동시에 해당 브랜치로 전환합니다.


5. **모든 파일 추가 (Staging):**
```bash
git add .

```

현재 폴더에 있는 모든 파일과 변경사항을 업로드할 준비 상태로 만듭니다.


6. **커밋 (Commit) 생성:**
```bash
git commit -m "Add housing test files to new branch"

```

변경사항을 확정합니다. 큰따옴표 안의 메시지는 작업 내용을 알아보기 쉽게 자유롭게 수정하시면 됩니다.


7. **깃허브로 푸시 (Push):**
```bash
git push -u origin housing_test_08_Aug_2

```

로컬에 생성한 새 브랜치와 파일들을 깃허브 저장소로 최종 업로드합니다.