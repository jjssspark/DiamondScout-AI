# 인쇄용 종이 (2단계) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 분석 탭에서 투구 기록을 A4 한 장짜리 표(상대 분석용 / 우리 투수 피드백용)로 뽑는 인쇄용 HTML 파일을 내려받게 한다.

**Architecture:** 계산(`services/scouting_agent/print_sheet.py`)은 표 데이터만 만들고, 그리기(`ui/print_sheet.py`)는 그 데이터를 인쇄용 HTML 한 장으로 바꾼다. 분석 탭(`ui/agent_report.py`)에 종류 선택, 날짜 선택, 받기 버튼을 붙인다. LLM은 부르지 않는다.

**Tech Stack:** Python 3.13, pandas, Gradio 6.19 (기존). 새 패키지 없음.

**Spec:** `docs/superpowers/specs/2026-12-18-print-sheet-design.md`

## Global Constraints

- 무료 범위 안에서만. `requirements-deploy.txt`에는 새 패키지를 넣지 않는다.
- 올린 기록은 저장하지 않는다. 인쇄 파일은 `tempfile` 임시 폴더에만 만든다.
- 선수 이름과 기록 안의 글자는 모두 `html.escape` 한다.
- 기존 투수 모드, 타자 모드, 예측 모델은 건드리지 않는다.
- 숫자 기준: 30구 미만은 흐리게(`MIN_N=30`), 차이 10%p 이상(`evidence._is_clear_gap`과 같은 정수 비교), 95% 신뢰구간이 0을 포함하지 않음(`evidence.compare_share`의 `ci_low`/`ci_high`).
- 진하게 칠하는 줄의 공 개수: 상대 분석용 100구(`SOLID_N`), 피드백용 30구(`MIN_N`).
- 구종 열은 최대 6개. 넘으면 비율이 낮은 것부터 "기타"(`OTHER`)로 합친다. "기타"는 칠하지 않는다.
- 진한 칸은 회색 배경과 굵은 글자를 같이 쓴다. 본문 글자 10pt 이상. `@page { size: A4 portrait }`.
- 문구(종이에 그대로 들어감): 제목 "상대 투수 분석" / "투구 돌아보기", 연한 칸 설명 "공이 적어 우연일 수 있음", 피드백 아래 설명 "한 경기 기준이라 검증되지 않은 차이", 진한 칸이 없을 때 "평소와 뚜렷하게 다른 점은 없음. 오늘 공이 N구라 작은 차이는 가려내기 어려움".
- Gradio API를 새로 쓰기 전에 Context7로 6.x 문서를 확인한다.

## Review Focus

- 앞선 경기가 없는 투수(날짜가 하루뿐)로 피드백용을 고르면, 오류 없이 이유를 알려주고 상대 분석용은 그대로 된다 → Task 1 `test_feedback_needs_earlier_games`, Task 3 `test_make_print_file_reports_reason`
- 구속 열이 없는 기록 → 구종 표에서 구속 칸 없이 만들어진다 → Task 1 `test_mix_without_speed`, Task 2 `test_no_speed_column_header`
- 평소엔 던졌지만 오늘은 안 던진 구종 → 오늘 칸이 0%로 나온다(빈칸, 에러 아님) → Task 1 `test_pitch_missing_today_is_zero`
- 오늘 좌타자를 한 명도 상대하지 않음 → 그 줄은 n=0, 흐림, "-" 표시, 0으로 나누기 없음 → Task 1 `test_empty_row_today`, Task 2 `test_empty_row_shows_dash`
- 투수 이름에 `<script>` 같은 글자 → 종이에서 글자로만 보인다 → Task 2 `test_names_are_escaped`

---

### Task 1: 표 데이터 계산

**Files:**
- Create: `services/scouting_agent/print_sheet.py`
- Test: `tests/test_print_sheet.py` (테스트용 기록은 `tests/test_agent_tools.py`의 `make_log(rows)` 방식으로 만든다)

**Interfaces:**
- Consumes: `PitchLog`(`df` 열: `game_date`, `pitcher`, `batter_stand`("L"/"R"), `balls`, `strikes`, `pitch_type`, 선택 `speed_kmh`), `pitch_log.count_group(balls, strikes)`, `evidence.compare_share`, `evidence._is_clear_gap`, `evidence.MIN_N`, `evidence.SOLID_N`
- Produces:
  - `OTHER = "OTHER"`, `MAX_COLUMNS = 6`
  - `class SheetError(ValueError)` — 종이를 못 만드는 이유(사용자에게 그대로 보여줄 한국어 문장)
  - `@dataclass(frozen=True) Cell(value: float | None, base: float | None, mark: str)` — `mark` ∈ {"strong", "weak", "none", "dim"}. `value`/`base`는 0~1 비율. 상대 분석용의 `base`는 줄 밖 비율, 피드백용은 평소 비율
  - `@dataclass(frozen=True) Row(label: str, n: int, base_n: int, cells: dict[str, Cell])`
  - `@dataclass(frozen=True) MixRow(pitch: str, share: float, base_share: float | None, speed: float | None, speed_n: int, base_speed: float | None)`
  - `@dataclass(frozen=True) Sheet(kind: str, pitcher: str, columns: list[str], count_rows: list[Row], stand_rows: list[Row], mix_rows: list[MixRow], has_speed: bool, total: int, base_total: int, period: str, base_games: int, summary: list[str])` — `kind` ∈ {"scout", "feedback"}
  - `mark_cell(hit: int, n: int, base_hit: int, base_n: int, solid_n: int) -> str`
  - `game_dates(log: PitchLog, pitcher: str) -> list[str]` — "YYYY-MM-DD", 오래된 순
  - `build_scout_sheet(log: PitchLog, pitcher: str) -> Sheet`
  - `build_feedback_sheet(log: PitchLog, pitcher: str, day: str) -> Sheet`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_mark_cell_rules():
    assert mark_cell(20, 29, 10, 200, 30) == "dim"            # 줄이 30구 미만
    assert mark_cell(60, 100, 50, 29, 30) == "dim"            # 비교 쪽이 30구 미만
    assert mark_cell(55, 100, 50, 100, 30) == "none"          # 5%p
    assert mark_cell(70, 100, 30, 100, 100) == "strong"       # 40%p, 100구, 구간이 0 밖
    assert mark_cell(21, 60, 15, 100, 100) == "weak"          # 20%p지만 60구 < 100
    assert mark_cell(21, 60, 15, 100, 30) == "strong"         # 같은 숫자, 피드백 기준 30구
    assert mark_cell(9, 30, 6, 30, 30) == "weak"              # 10%p, 구간이 0을 포함

def test_game_dates_sorted_unique():  # 같은 날 두 줄, 날짜 3개 → 오래된 순 3개
def test_scout_count_rows_compare_outside_row():
    # 초구 100구 중 FF 70, 나머지 100구 중 FF 30 → 초구 줄 FF: value 0.7, base 0.3, mark "strong", n 100, base_n 100
def test_scout_stand_rows_compare_other_side():  # 좌타 줄의 base = 우타 비율
def test_scout_60_pitch_row_is_weak_not_strong():  # 30~99구 줄은 차이가 커도 "weak"
def test_feedback_split_today_and_usual():
    # 날짜 3개, 마지막 날을 고르면 total=오늘 공 수, base_total=앞 두 날 공 수, base_games=2
def test_feedback_ignores_later_games():  # 가운데 날짜를 고르면 마지막 날 공은 어디에도 안 들어감
def test_feedback_needs_earlier_games():
    with pytest.raises(SheetError, match="앞선 경기"): build_feedback_sheet(one_day_log, "A", "2026-05-01")
def test_feedback_needs_30_usual_pitches():  # 평소 29구 → SheetError("평소 기록이 30구")
def test_pitch_missing_today_is_zero():  # 평소만 SL을 던짐 → 오늘 SL 칸 value == 0.0
def test_empty_row_today():  # 오늘 좌타 0명 → 좌타 Row.n == 0, 모든 칸 mark "dim", value None
def test_more_than_six_pitches_merge_into_other():
    # 구종 8개 → columns 길이 6, 마지막이 OTHER, OTHER 칸 mark는 "none" 또는 "dim"뿐
def test_columns_same_for_today_and_usual():  # 오늘 없는 구종도 열에 있다
def test_mix_rows_and_speed():  # 구속 일부만 있음 → speed는 있는 공 평균, speed_n은 그 개수
def test_mix_without_speed():  # speed_kmh 없음 → has_speed False, speed None
def test_summary_feedback_strong_cells():
    # 진한 칸 → "초구 슬라이더가 평소보다 많았음 (오늘 70%, 평소 30%)" 형식, 차이 큰 순 최대 3개
def test_summary_feedback_none():
    # 진한 칸 없음 → ["평소와 뚜렷하게 다른 점은 없음. 오늘 공이 75구라 작은 차이는 가려내기 어려움"]
def test_summary_scout():
    # 진한 칸 → "초구에는 포심 패스트볼이 다른 카운트보다 많음 (70%, 다른 카운트 30%)"; 없으면 ["뚜렷한 차이는 없음"]
```

줄 이름: 카운트 `first`→"초구", `ahead`→"유리할 때", `behind`→"불리할 때", `even`→"같은 카운트", `two_strikes`→"2스트라이크"; 좌우 `L`→"좌타", `R`→"우타". 구종 이름은 `PITCH_LABEL_KR`, `OTHER`→"기타". 좌우 줄의 상대 분석 문장은 "좌타에게는 … 우타보다 많음/적음", 카운트 줄의 비교 말은 "다른 카운트". 많음/적음은 차이의 부호로 고른다.

- [ ] **Step 2: 실행해서 실패 확인**

Run: `./venv/bin/python -m pytest tests/test_print_sheet.py -q`
Expected: FAIL (`ModuleNotFoundError: services.scouting_agent.print_sheet`)

- [ ] **Step 3: `print_sheet.py` 구현**

`mark_cell`: `n < MIN_N or base_n < MIN_N` → "dim"; `compare_share`로 구간을 받고, `_is_clear_gap`이 거짓이면 "none"; `n >= solid_n`이고 구간이 0을 포함하지 않으면 "strong"; 아니면 "weak". 피드백용 `day`가 기록에 없는 날짜면 `SheetError`. "기타" 합치기의 비율 기준은 종이에 쓰는 공 전체(피드백용은 `day`까지).

- [ ] **Step 4: 통과 확인**

Run: `./venv/bin/python -m pytest tests/test_print_sheet.py -q`
Expected: 모두 PASS

- [ ] **Step 5: 커밋**

```bash
git add services/scouting_agent/print_sheet.py tests/test_print_sheet.py
git commit -m "feat: 인쇄용 표 데이터 계산"
```

### Task 2: 인쇄용 HTML 그리기

**Files:**
- Create: `ui/print_sheet.py`
- Test: `tests/test_print_sheet_html.py`

**Interfaces:**
- Consumes: Task 1의 `Sheet`, `Row`, `Cell`, `MixRow`, `OTHER`
- Produces: `render_sheet_html(sheet: Sheet, made_on: str) -> str` (`<!DOCTYPE html>`로 시작하는 문서 전체, CSS 안에 포함, 외부 파일·스크립트 없음), `write_sheet_file(sheet: Sheet, made_on: str) -> str` (임시 폴더에 `인쇄_<상대분석|투구돌아보기>.html`로 쓰고 경로 반환. 파일 이름에 투수 이름을 넣지 않는다)

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_document_is_standalone_a4():  # "<!DOCTYPE html>", "@page", "A4" 포함, "<script" 없음, "http" 없음
def test_titles():  # scout → "상대 투수 분석", feedback → "투구 돌아보기"
def test_feedback_cell_shows_today_and_usual():  # value 0.35, base 0.18 → 칸 글자 "35 / 18"
def test_scout_cell_shows_value_only():  # value 0.7 → "70"
def test_strong_cell_bold_and_class():  # mark "strong" 칸에 class "strong"와 <b>
def test_weak_cell_has_marker_and_legend():  # "weak" 칸에 "*", 문서에 "공이 적어 우연일 수 있음"
def test_dim_row_class():  # "dim" 칸에 class "dim"
def test_row_count_column():  # 줄마다 공 개수(피드백은 "오늘 n / 평소 m")
def test_empty_row_shows_dash():  # value None → "-"
def test_feedback_footer():  # "한 경기 기준이라 검증되지 않은 차이" (scout에는 없음)
def test_no_speed_column_header():  # has_speed False → "구속" 헤더 없음
def test_names_are_escaped():  # pitcher "<script>x</script>" → "&lt;script&gt;" 포함, "<script>x" 없음
def test_memo_box():  # 메모 칸 class "memo"
def test_write_sheet_file(tmp_path, monkeypatch):  # 파일이 생기고 내용이 render 결과와 같고, 이름에 투수 이름 없음
```

- [ ] **Step 2: 실행해서 실패 확인**

Run: `./venv/bin/python -m pytest tests/test_print_sheet_html.py -q`
Expected: FAIL (`ModuleNotFoundError: ui.print_sheet`)

- [ ] **Step 3: `ui/print_sheet.py` 구현**

순서: 머리말(제목, 투수, 공 개수·기간, 만든 날짜, 피드백은 "오늘: 날짜, N구 / 평소: 이전 K경기, M구", 오늘 공이 100구 미만이면 "오늘 N구라 대부분 참고 수준") → 한 줄 정리 → 표 1 카운트 → 표 2 좌타/우타 → 표 3 구종 → 칠하기 설명 → 메모 칸. 숫자는 퍼센트 정수, 구속은 소수 첫째 자리. 회색은 흑백에서 구분되게 진함 `#bdbdbd`, 연함 `#ececec` 정도로 하고 진한 칸은 굵게.

- [ ] **Step 4: 통과 확인**

Run: `./venv/bin/python -m pytest tests/test_print_sheet_html.py -q`
Expected: 모두 PASS

- [ ] **Step 5: 커밋**

```bash
git add ui/print_sheet.py tests/test_print_sheet_html.py
git commit -m "feat: 인쇄용 HTML 그리기"
```

### Task 3: 분석 탭에 인쇄 묶음 붙이기

**Files:**
- Modify: `ui/agent_report.py` (`build_agent_report_tab`, `_loaded`)
- Test: `tests/test_agent_report_ui.py` (이미 있는 파일에 추가)

**Interfaces:**
- Consumes: Task 1 `game_dates`, `build_scout_sheet`, `build_feedback_sheet`, `SheetError`; Task 2 `write_sheet_file`
- Produces: `SCOUT_KIND = "상대 분석용"`, `FEEDBACK_KIND = "우리 투수 피드백용"`, `make_print_file(log: PitchLog | None, pitcher: str | None, kind: str, day: str | None, made_on: str) -> tuple[str | None, str]` (파일 경로, 안내 HTML. 실패면 경로 None)

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_make_print_file_scout(sample_log):  # 경로가 있고 파일 존재, 안내는 ""
def test_make_print_file_feedback_latest_day(sample_log):  # 예시 기록 마지막 날짜로 성공
def test_make_print_file_reports_reason(one_day_log):  # 경로 None, 안내에 "앞선 경기"
def test_make_print_file_without_log():  # log None → 경로 None, 안내에 "기록을 먼저"
```

`sample_log`는 `open_log(str(SAMPLE_PATH))`(예시 투수, 8경기 600구).

- [ ] **Step 2: 실행해서 실패 확인**

Run: `./venv/bin/python -m pytest tests/test_agent_report_ui.py -q`
Expected: FAIL (`ImportError: make_print_file`)

- [ ] **Step 3: 구현**

리포트 아래에 "인쇄" 묶음: `gr.Radio([SCOUT_KIND, FEEDBACK_KIND])`, 날짜 `gr.Dropdown`(피드백용일 때만 보임, 기본값 마지막 날짜), "인쇄용 파일 받기" 버튼, 결과 `gr.File`, 안내 `gr.HTML`. 투수가 바뀌거나 기록을 새로 올리면 날짜 목록을 다시 채운다. AI 리포트를 만들지 않아도 동작한다. 연결 방식은 Context7로 Gradio 6 문서를 확인하고 정한다. `make_print_file`의 `SheetError`만 잡아 안내로 보여주고, 다른 예외는 잡지 않는다.

- [ ] **Step 4: 통과 확인**

Run: `./venv/bin/python -m pytest tests -q`
Expected: 전체 PASS (기존 477개 포함)

- [ ] **Step 5: 커밋**

```bash
git add ui/agent_report.py tests/test_agent_report_ui.py
git commit -m "feat: 분석 탭에서 인쇄용 파일 받기"
```

### Task 4: 실제 인쇄 확인과 문서

**Files:**
- Create: `scripts/check_print_sheet.py`
- Create: `output/screenshots/print-sheet-scout.png`, `output/screenshots/print-sheet-feedback.png`
- Modify: `README.md`(전력분석 리포트 설명 아래 인쇄 한 단락), `docs/ADR.md`(ADR-0010: 인쇄를 HTML로, 칠하기 기준이 종이마다 다른 이유)

- [ ] **Step 1: `scripts/check_print_sheet.py` 작성**

예시 기록으로 두 종이를 `output/print_check/`에 만들고, 크롬 headless(`--headless --print-to-pdf=<경로> --no-pdf-header-footer`)로 PDF를 뽑아 쪽 수를 센다(PDF 안의 `/Type /Page` 개수, `/Pages` 제외). 쪽 수와 파일 경로를 찍는다. 크롬이 없으면 그렇다고 찍고 끝낸다.

- [ ] **Step 2: 실행**

Run: `./venv/bin/python scripts/check_print_sheet.py`
Expected: 두 종이 모두 `1쪽`

1쪽이 아니면 Task 2의 CSS(여백, 글자 크기 10pt 아래로는 내리지 않음)를 고치고 다시 돈다.

- [ ] **Step 3: 흑백 확인과 사진**

크롬 headless `--screenshot`(A4 비율 창 크기)으로 두 종이 사진을 찍고, 흑백으로 바꾼 사진에서 진한 칸·연한 칸·흐린 줄이 구분되는지 눈으로 본다. 컬러 사진을 `output/screenshots/`에 저장한다.

- [ ] **Step 4: 문서 갱신 후 커밋**

```bash
git add scripts/check_print_sheet.py output/screenshots/print-sheet-*.png README.md docs/ADR.md
git commit -m "docs: 인쇄용 종이 확인과 문서"
```
