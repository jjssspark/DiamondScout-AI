# 전력분석 에이전트 1단계(분석 화면) 작업 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 투구 기록 파일을 올리면 에이전트가 조사해서 근거 숫자가 붙은 리포트를 써주는 탭을 만든다.

**Architecture:** 기록을 공통 형식으로 바꾸고, 정해진 도구 함수가 모든 숫자를 계산한다. LLM은 추가 조사 도구를 최대 5번 고르고 문장을 쓴다. 문장의 숫자는 근거와 비교해 검사하고, 실패하면 LLM 없이 만든 기본 리포트를 보여준다.

**Tech Stack:** Python 3.13, pandas 3.0.3, Gradio 6.19.0, requests 2.34.2, openpyxl(신규), Ollama / Groq, pytest 9.1.1

**Spec:** `docs/superpowers/specs/2026-12-16-scouting-agent-design.md`

## Global Constraints

- 작업 브랜치는 `feat/scouting-agent`. 커밋 전에 매번 사용자에게 확인받는다.
- 명령은 `./venv/bin/python`으로 실행한다. 기존 테스트 121개가 계속 통과해야 한다.
- 숫자는 코드가 계산한다. LLM은 도구 선택과 문장 작성만 한다.
- 추가 조사는 최대 5번. 숫자 검사에 실패하면 1번만 다시 쓴다.
- 30구 미만은 제외, 30~99구는 참고만, 100구 이상이면서 차이 10%p 이상이고 95% 신뢰구간에 0이 없으면 핵심 후보.
- 올린 파일은 저장하지 않는다. LLM에 원본 기록과 선수 이름을 보내지 않는다. DB 로그도 남기지 않는다.
- MLB 투구 기록은 로컬에서만 쓴다. 저장소와 배포판에 올리지 않는다.
- 배포판은 512MB다. `requirements-deploy.txt`에는 `openpyxl`만 추가한다.
- 기존 투수 모드, 타자 모드, 예측 모델은 건드리지 않는다.
- Ollama, Groq, Gradio 코드를 쓰기 전에 Context7로 현재 문서를 확인한다.

## Review Focus

1. 한글 엑셀에서 저장한 CSV(cp949)를 올려도 글자가 깨지지 않고 읽혀야 한다. (Task 2)
2. 전체가 30구 미만이면 오류 대신 "공이 부족하다"와 더 필요한 공 개수를 보여준다. (Task 5)
3. 구종을 하나만 던진 투수도 0으로 나누는 오류 없이 처리한다. (Task 4)
4. LLM이 없는 도구나 잘못된 값을 부르거나 응답이 늦어도 화면이 멈추지 않는다. (Task 6)
5. 파일 속 투수 이름에 HTML이 들어 있어도 화면에서 실행되지 않는다. (Task 7)

## 파일 구조

| 파일 | 하는 일 |
|---|---|
| `services/scouting_agent/tool_specs.py` | LLM에게 보여줄 도구 이름과 입력값 |
| `services/scouting_agent/llm_client.py` | Ollama, Groq 호출 |
| `services/scouting_agent/pitch_log.py` | 파일 읽기, 형식 검사, 구종 이름 맞추기 |
| `services/scouting_agent/evidence.py` | 근거 형식, 신뢰도 규칙 |
| `services/scouting_agent/tools.py` | 도구 8개 계산 |
| `services/scouting_agent/report.py` | 리포트 형식, 기본 리포트 |
| `services/scouting_agent/verifier.py` | 숫자 검사 |
| `services/scouting_agent/agent.py` | 조사 반복과 전체 흐름 |
| `ui/agent_report.py` | 새 탭 |
| `scripts/eval_tool_selection.py` | 도구 선택 시험 |
| `scripts/export_mlb_pitch_logs.py` | MLB 기록을 공통 형식으로 변환 |
| `scripts/eval_scouting_agent.py` | A, C 방식 평가 |

---

### Task 1: LLM이 도구를 제대로 고르는지 시험 (게이트)

**Files:**
- Create: `services/scouting_agent/__init__.py`, `tool_specs.py`, `llm_client.py`, `scripts/eval_tool_selection.py`, `data/eval/tool_selection_questions.xlsx`
- Modify: `requirements.txt`, `requirements-deploy.txt` (`openpyxl` 추가)
- Test: `tests/test_agent_llm_client.py`

**Interfaces:**
- Produces:
  - `DRILL_TOOL_SPECS: list[dict]` (OpenAI 함수 호출 형식)
  - `validate_tool_call(name: str, args: dict) -> dict`, 잘못되면 `ToolInputError`
  - `ToolCall(id: str, name: str, args: dict)`, `LLMReply(text: str, tool_calls: list[ToolCall])`
  - `LLMClient(backend, model, timeout=25).chat(messages: list[dict], tools: list[dict] | None = None) -> LLMReply`, 실패하면 `LLMError`

도구 입력값은 아래로 고정한다.

| 도구 | 입력 |
|---|---|
| `drill_down` | `batter_stand`: L, R / `count_group`: first, ahead, behind, even, two_strikes / `runners`: on, empty / `inning_group`: 1-3, 4-6, 7+. 1개 이상 2개 이하 |
| `pitch_result` | `pitch_type`: 구종 코드 |
| `sequence_tendency` | `previous_pitch`: 구종 코드 |
| `recent_change` | 없음 |

시험 질문 20개는 `drill_down` 8개(조건 1개 4문항, 2개 4문항), `pitch_result` 4개, `sequence_tendency` 4개, `recent_change` 2개, 도구가 필요 없는 질문 2개로 만든다. 엑셀 열은 `question, expected_tool, expected_args`이고, 실행 전에 사용자가 정답을 확인한다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_rejects_unknown_tool():
    with pytest.raises(ToolInputError):
        validate_tool_call("run_sql", {"q": "select 1"})

def test_rejects_three_conditions():
    with pytest.raises(ToolInputError):
        validate_tool_call("drill_down", {"batter_stand": "L", "count_group": "first", "runners": "on"})

@pytest.mark.parametrize("backend", ["ollama", "groq"])
def test_parses_tool_call(backend, fake_post):  # 두 응답 모두 recent_change 호출
    reply = LLMClient(backend, "m").chat([{"role": "user", "content": "x"}], DRILL_TOOL_SPECS)
    assert reply.tool_calls[0].name == "recent_change"
    assert reply.tool_calls[0].args == {}

def test_timeout_becomes_llm_error(timeout_post):
    with pytest.raises(LLMError):
        LLMClient("ollama", "m").chat([{"role": "user", "content": "x"}])
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_agent_llm_client.py -v` → import 오류로 FAIL
- [ ] **Step 3: 구현.** Ollama는 `/api/chat`, Groq는 기존 `coach_agent.py`와 같은 주소와 `GROQ_API_KEY`를 쓴다. `temperature`는 0. Groq의 문자열 인자는 JSON으로 풀고, 실패하면 `LLMError`.
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS
- [ ] **Step 5: 시험 실행** — `./venv/bin/python scripts/eval_tool_selection.py --backend ollama --model llama3.2:3b`. 설치된 `qwen2.5:1.5b`, `gemma4:e2b`도 재고, `GROQ_API_KEY`가 있으면 배포 모델도 잰다. 도구와 입력값이 모두 맞아야 정답이다. 결과는 `output/metrics/tool_selection.xlsx`에 저장한다.
- [ ] **Step 6: 게이트 판단.** 80% 이상인 모델을 쓴다. 없으면 여기서 멈추고 결과와 모델 후보를 사용자에게 보여준다.
- [ ] **Step 7: 커밋** — `feat: 에이전트 도구 호출과 모델 시험 추가`

### Task 2: 기록 파일 읽기

**Files:**
- Create: `services/scouting_agent/pitch_log.py`
- Test: `tests/test_pitch_log.py`

**Interfaces:**
- Produces:
  - `load_pitch_log(path: str, pitch_names: dict[str, str] | None = None) -> PitchLog`
  - `PitchLog(df: pd.DataFrame, unknown_pitches: list[str], available: set[str])`
  - `PitchLogError(problems: list[str])`
  - `write_template(path: str) -> None`
  - `count_group(balls: int, strikes: int) -> str`

| 엑셀 제목 | 내부 이름 | 값 |
|---|---|---|
| 날짜 | `game_date` | 연도가 있는 날짜 |
| 투수 | `pitcher` | 글자 |
| 타자 좌우 | `batter_stand` | 좌, 우, L, R → L, R |
| 볼 / 스트라이크 | `balls` / `strikes` | 0~3 / 0~2 |
| 구종 | `pitch_type` | 기존 구종 코드 11개 |
| 타석 번호 / 공 순서 | `at_bat_id` / `pitch_no` | 정수. 타석 번호는 같은 날짜와 투수 안에서 구분 |
| 코스 | `zone` | 1~9, 바깥은 0. 포수가 보는 방향으로 왼쪽 위가 1 |
| 결과 | `result` | 볼, 루킹, 헛스윙, 파울, 아웃, 안타, 장타, 사구 |
| 구속 | `speed_kmh` | 숫자 |
| 이닝 / 주자 | `inning` / `runners` | 정수 / 있음, 없음 |

구종 이름은 `coach_agent.PITCH_KR_ALIASES`와 `scouting_service.PITCH_LABEL_KR`을 함께 쓴다. `count_group` 순서는 `strikes == 2` → `two_strikes`, `0-0` → `first`, 스트라이크가 많으면 `ahead`, 볼이 많으면 `behind`, 같으면 `even`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_reads_cp949_csv(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("날짜,투수,타자 좌우,볼,스트라이크,구종\n2026-05-03,김투수,좌,1,2,직구\n".encode("cp949"))
    log = load_pitch_log(str(path))
    assert log.df.loc[0, "pitch_type"] == "FF"
    assert log.df.loc[0, "batter_stand"] == "L"
    assert "zone" not in log.available

def test_reports_row_number(csv_with):  # 3번째 줄의 볼이 5
    with pytest.raises(PitchLogError) as exc:
        load_pitch_log(csv_with(balls=[1, 5]))
    assert "3번째 줄" in exc.value.problems[0]

def test_unknown_pitch_is_returned_then_mapped(csv_with):
    path = csv_with(pitch=["마구"])
    assert load_pitch_log(path).unknown_pitches == ["마구"]
    assert load_pitch_log(path, {"마구": "OTHER"}).unknown_pitches == []

def test_date_without_year_is_rejected(csv_with):
    with pytest.raises(PitchLogError):
        load_pitch_log(csv_with(date=["5/3"]))

@pytest.mark.parametrize("b,s,g", [(0,0,"first"),(0,1,"ahead"),(2,1,"behind"),(1,1,"even"),(3,2,"two_strikes")])
def test_count_group(b, s, g):
    assert count_group(b, s) == g
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_pitch_log.py -v` → FAIL
- [ ] **Step 3: 구현.** CSV는 utf-8-sig로 읽고 안 되면 cp949로 읽는다. `.csv`, `.xlsx`만 받고 5MB, 50,000줄을 넘으면 거절한다. 제목의 앞뒤 공백은 무시한다. 문제는 최대 10개까지 모아서 알려준다. 선택 열은 빈칸을 허용하고, 값이 하나도 없으면 `available`에서 뺀다.
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS
- [ ] **Step 5: 커밋** — `feat: 투구 기록 파일 읽기와 검사 추가`

### Task 3: 근거 형식과 신뢰도

**Files:**
- Create: `services/scouting_agent/evidence.py`
- Test: `tests/test_agent_evidence.py`

**Interfaces:**
- Produces:
  - `Evidence(id, tool, condition, metric, pitch_type, value, n, baseline, diff, ci_low, ci_high, level)`. 변경할 수 없는 dataclass. 비율은 0~1
  - `compare_share(hit: int, n: int, base_hit: int, base_n: int) -> dict`
  - `level`: `excluded`, `reference`, `normal`, `key`

비교 기준은 전체가 아니라 그 조건을 뺀 나머지 공이다. 전체와 비교하면 같은 공이 양쪽에 들어간다. 신뢰구간은 `diff ± 1.96 * sqrt(p1(1-p1)/n1 + p2(1-p2)/n2)`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
@pytest.mark.parametrize("args,level", [
    ((20, 29, 100, 500), "excluded"),
    ((60, 99, 100, 500), "reference"),
    ((60, 100, 100, 500), "key"),       # 60% 대 20%
    ((25, 100, 100, 500), "normal"),    # 차이 5%p
    ((60, 100, 5, 29), "reference"),    # 비교할 공이 30구 미만
])
def test_level(args, level):
    assert compare_share(*args)["level"] == level

def test_empty_baseline():
    r = compare_share(60, 100, 0, 0)
    assert r["baseline"] is None and r["diff"] is None and r["level"] == "normal"
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_agent_evidence.py -v` → FAIL
- [ ] **Step 3: 구현.** 30, 100, 0.10은 이름 있는 상수로 둔다. 비교할 공이 0구면 비교값을 비우고, 1~29구면 `reference`로 낮춘다.
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 커밋** — `feat: 근거 형식과 신뢰도 규칙 추가`

### Task 4: 도구 8개

**Files:**
- Create: `services/scouting_agent/tools.py`
- Test: `tests/test_agent_tools.py`

**Interfaces:**
- Consumes: `PitchLog`, `Evidence`, `compare_share`, `validate_tool_call`, `DRILL_TOOL_SPECS`
- Produces:
  - `ScoutingTools(log: PitchLog, pitcher: str)`
  - `.run_base() -> list[Evidence]`, `.run(name: str, args: dict) -> list[Evidence]`
  - `.available_specs() -> list[dict]`
  - 근거 번호는 만든 순서대로 `E1`, `E2`

계산 기준

- `pitch_result`: 헛스윙 비율은 스윙(헛스윙, 파울, 아웃, 안타, 장타) 중 헛스윙. 안타 비율은 전체 공 중 안타와 장타. 장타 비율은 전체 공 중 장타. 같은 투수의 다른 구종과 비교한다.
- `sequence_tendency`: 같은 날짜, 같은 타석 번호 안에서만 앞뒤를 잇는다.
- `recent_change`: 파일의 마지막 날짜부터 30일을 최근으로 본다.
- `platoon_split`: 좌타자와 우타자를 서로 비교한다.
- 평균 구속은 비교 없이 값만 남긴다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_two_strike_slider_is_key(log_slider_on_two_strikes):  # 2S 120구 중 SL 96, 나머지 200구 중 SL 40
    ev = find(ScoutingTools(log_slider_on_two_strikes, "A").run_base(), "count_tendency", "two_strikes", "SL")
    assert (ev.value, ev.n, ev.baseline, ev.level) == (0.8, 120, 0.2, "key")

def test_single_pitch_type_does_not_crash(log_only_fastball):
    evidence = ScoutingTools(log_only_fastball, "A").run_base()
    assert evidence and all(e.level != "key" for e in evidence)

def test_hides_tools_without_columns(log_required_only):
    names = [s["function"]["name"] for s in ScoutingTools(log_required_only, "A").available_specs()]
    assert names == ["drill_down", "recent_change"]

def test_sequence_does_not_cross_at_bats(log_two_at_bats):  # 타석1 끝 FF, 타석2 첫 공 SL
    assert ScoutingTools(log_two_at_bats, "A").run("sequence_tendency", {"previous_pitch": "FF"}) == []

def test_other_pitchers_are_ignored(log_two_pitchers):  # A 100구, B 50구
    assert max(e.n for e in ScoutingTools(log_two_pitchers, "A").run_base()) == 100
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_agent_tools.py -v` → FAIL
- [ ] **Step 3: 구현.** 주자와 이닝 열이 없으면 `drill_down`의 해당 입력값도 목록에서 뺀다.
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 커밋** — `feat: 전력분석 도구 8개 추가`

### Task 5: 기본 리포트와 숫자 검사 (A 방식)

**Files:**
- Create: `services/scouting_agent/report.py`, `services/scouting_agent/verifier.py`
- Test: `tests/test_agent_report.py`

**Interfaces:**
- Consumes: `Evidence`
- Produces:
  - `Sentence(text: str, evidence_ids: tuple[str, ...])`
  - `Report(sections: dict[str, list[Sentence]], evidence: list[Evidence], source: str, notice: str)`. `source`는 `basic` 또는 `agent`
  - `build_basic_report(evidence: list[Evidence], total: int) -> Report`
  - `find_number_errors(report: Report) -> list[str]`, 문제가 없으면 빈 목록

섹션 이름은 `한눈에 보기`, `구종과 구속`, `카운트별 공략`, `좌타자 / 우타자`, `조심할 공`, `참고만 할 내용`. 핵심은 차이가 큰 순서로 최대 3개다. 근거 표는 `evidence`로 화면에서 만든다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_basic_report_passes_own_check(sample_evidence):
    assert find_number_errors(build_basic_report(sample_evidence, 320)) == []

def test_at_most_three_key_points(five_key_evidence):
    assert len(build_basic_report(five_key_evidence, 500).sections["한눈에 보기"]) == 3

def test_short_log_explains_shortage():
    r = build_basic_report([], 18)
    assert "18구" in r.notice and "12구" in r.notice

def test_wrong_number_is_caught(report_with):  # E1: 80.0%, 120구
    assert find_number_errors(report_with("2스트라이크에서 슬라이더가 85%입니다.", ["E1"]))

@pytest.mark.parametrize("text", ["2스트라이크에서 슬라이더가 80%입니다.", "120구 중 80.0%가 슬라이더입니다."])
def test_correct_number_passes(report_with, text):
    assert find_number_errors(report_with(text, ["E1"])) == []

def test_number_without_evidence_is_caught(report_with):
    assert find_number_errors(report_with("슬라이더가 80%입니다.", []))
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_agent_report.py -v` → FAIL
- [ ] **Step 3: 구현.** `N스트라이크`, `N볼`, `N-N 카운트`, `N~N회`는 검사에서 뺀다. 나머지 숫자는 그 문장에 붙은 근거의 `value`, `baseline`, `diff`, `n`, 구속 중 하나와 정수 또는 소수 첫째 자리 반올림으로 같아야 한다. 없는 근거 번호와 `excluded` 근거 인용도 오류다.
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 커밋** — `feat: 기본 리포트와 숫자 검사 추가`

### Task 6: 추가 조사와 리포트 작성 (C 방식)

**Files:**
- Create: `services/scouting_agent/agent.py`
- Test: `tests/test_scouting_agent.py`

**Interfaces:**
- Consumes: `LLMClient`, `ScoutingTools`, `build_basic_report`, `find_number_errors`
- Produces:
  - `Step(message: str, evidence: list[Evidence])`
  - `ScoutingAgent(llm: LLMClient | None).run(log: PitchLog, pitcher: str) -> Iterator[Step | Report]`. 마지막 값은 항상 `Report`

LLM은 리포트를 `{"sections": {"섹션 이름": [{"text": "...", "evidence_ids": ["E1"]}]}}` JSON으로 쓴다. 프롬프트에는 근거만 넣고 투수는 "이 투수"라고 부른다.

- [ ] **Step 1: 실패하는 테스트 작성** (`FakeLLM`은 정해둔 응답을 순서대로 돌려주고 받은 메시지를 기록한다)

```python
def test_stops_after_five_drills(log):
    llm = FakeLLM([tool_reply("recent_change")] * 5 + [GOOD_REPORT])
    list(ScoutingAgent(llm).run(log, "김투수"))
    assert llm.tool_rounds == 5

def test_bad_tool_call_uses_a_turn_and_continues(log):
    llm = FakeLLM([tool_reply("run_sql"), NO_MORE, GOOD_REPORT])
    assert last(ScoutingAgent(llm).run(log, "김투수")).source == "agent"

def test_rewrites_once_then_falls_back(log):
    llm = FakeLLM([NO_MORE, WRONG_NUMBER_REPORT, WRONG_NUMBER_REPORT])
    assert last(ScoutingAgent(llm).run(log, "김투수")).source == "basic"
    assert llm.calls == 3

@pytest.mark.parametrize("llm", [None, TimeoutLLM(), FakeLLM([NO_MORE, "JSON 아님", "JSON 아님"])])
def test_llm_failure_still_returns_report(log, llm):
    assert last(ScoutingAgent(llm).run(log, "김투수")).source == "basic"

def test_pitcher_name_is_not_sent(log):
    llm = FakeLLM([NO_MORE, GOOD_REPORT])
    list(ScoutingAgent(llm).run(log, "김투수"))
    assert "김투수" not in llm.all_text
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_scouting_agent.py -v` → FAIL
- [ ] **Step 3: 구현.** 한 응답에 도구가 여러 개면 하나씩 횟수로 센다. 같은 도구와 입력값을 다시 부르면 이전 결과를 돌려준다. 전체 60초가 지나면 새 LLM 호출을 하지 않는다. 다시 쓸 때는 틀린 숫자 목록을 함께 보낸다. 전체 30구 미만이면 LLM을 부르지 않는다.
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 커밋** — `feat: 추가 조사하는 전력분석 에이전트 추가`

### Task 7: 전력분석 리포트 탭

**Files:**
- Create: `ui/agent_report.py`, `data/samples/virtual_pitcher.csv`, `scripts/make_virtual_pitcher.py`
- Modify: `app.py` (`main_tabs` 안에 탭 호출만 추가), `ui/styles.py`
- Test: `tests/test_agent_report_ui.py`

**Interfaces:**
- Consumes: `load_pitch_log`, `write_template`, `ScoutingAgent`
- Produces: `build_agent_report_tab(agent: ScoutingAgent) -> None`, `render_report_html(report: Report, pitcher: str) -> str`, `render_steps_html(steps: list[Step]) -> str`

가상 투수 기록은 600구, seed 42로 만든다. 이름은 "가상 투수"이고 2스트라이크에서 슬라이더를 많이 던지도록 일부러 넣는다. 화면에도 가상 기록이라고 쓴다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_pitcher_name_is_escaped(report):
    html = render_report_html(report, "<script>alert(1)</script>")
    assert "<script>" not in html and "&lt;script&gt;" in html

def test_sample_finds_planted_habit():
    log = load_pitch_log("data/samples/virtual_pitcher.csv")
    report = last(ScoutingAgent(None).run(log, "가상 투수"))
    assert any("슬라이더" in s.text for s in report.sections["한눈에 보기"])

def test_basic_report_is_labelled(basic_report):
    assert "기본 분석" in render_report_html(basic_report, "A")
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_agent_report_ui.py -v` → FAIL
- [ ] **Step 3: 구현.** 화면 순서는 기획서 8장을 따른다. 모르는 구종은 "적은 이름 / 맞는 구종" 표로 확인받은 뒤 진행한다. 조사 과정은 `Step`이 나올 때마다 갱신한다. LLM이 만든 글도 전부 escape 한다. 리포트 아래에 "기록이 정확하다는 전제로 분석했습니다"를 넣는다.
- [ ] **Step 4: 전체 테스트** — `./venv/bin/python -m pytest tests/ -q` → 기존 121개와 새 테스트 모두 PASS
- [ ] **Step 5: 직접 확인.** `./venv/bin/python app.py`로 띄워 예시 실행, 빈 양식 받기, 잘못된 파일, LLM을 끈 상태를 확인한다. 1440px과 375px 화면을 캡처한다.
- [ ] **Step 6: 커밋** — `feat: 전력분석 리포트 탭 추가`

### Task 8: MLB 기록으로 평가

**Files:**
- Create: `scripts/export_mlb_pitch_logs.py`, `scripts/eval_scouting_agent.py`, `docs/AGENT_EVALUATION.md`
- Modify: `.gitignore` (`data/eval/mlb_logs/`)
- Test: `tests/test_export_mlb_pitch_logs.py`

**Interfaces:**
- Produces: `to_pitch_log(raw: pd.DataFrame) -> pd.DataFrame` (Task 2의 엑셀 제목 형식), `output/metrics/agent_eval.xlsx`

평가 투수는 8월 31일까지 1,500구 이상 10명, 500~999구 10명을 seed 42로 뽑는다. 모두 9월 이후 100구 이상이어야 한다. 명단을 먼저 저장하고 이후 바꾸지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_converts_statcast_row(raw_row):  # release_speed=100, zone=13, double, stand=L
    row = to_pitch_log(raw_row).iloc[0]
    assert row["구속"] == 160.9
    assert row["코스"] == 0
    assert row["결과"] == "장타"
    assert row["타자 좌우"] == "좌"
```

- [ ] **Step 2: 실패 확인 후 구현, 통과 확인** — `./venv/bin/python -m pytest tests/test_export_mlb_pitch_logs.py -v`. `data/raw/`는 읽기만 한다. 번트와 피치아웃은 뺀다.
- [ ] **Step 3: 평가 실행** — `./venv/bin/python scripts/eval_scouting_agent.py`

| 항목 | 재는 방법 |
|---|---|
| 숫자 정확도 | 최종 리포트 40개(A 20, C 20)의 오류 수. 0이어야 함 |
| 버릇 유지 | 8월까지 찾은 핵심이 9월 이후에도 같은 방향인 비율. 9월 이후 조건이 30구 미만이면 "판단 불가"로 따로 셈 |
| 간단한 기록 | 필수 6개 항목만 남기고 20명 실행. 오류 0건 |
| 적은 기록 | 8월 말 기준 최근 50, 100, 300구로 실행. 핵심 개수와 유지 비율 |
| 속도 | 중앙값과 가장 느린 값. 60초 이내 |
| 대체 비율 | C가 기본 리포트로 바뀐 비율 |

- [ ] **Step 4: 이름을 가린 비교.** A와 C 리포트 20쌍을 순서를 섞어 엑셀로 만든다. 사용자가 더 나은 쪽과 "많다/적다"가 반대로 쓰인 문장을 표시한다. 정답은 별도 파일에 둔다.
- [ ] **Step 5: 결과 기록.** `docs/AGENT_EVALUATION.md`에 좋은 결과와 나쁜 결과를 모두 쓴다. 평가자가 1명이라는 한계도 적는다.
- [ ] **Step 6: 커밋** — `test: 전력분석 에이전트 평가 추가`

### Task 9: 문서 정리

**Files:**
- Create: `scripts/eval_frequency_baseline.py`
- Modify: `README.md`, `docs/ADR.md`, `docs/PERFORMANCE.md`, `CLAUDE.md`(로컬 전용)

- [ ] **Step 1:** 빈도표 정확도를 `scripts/eval_frequency_baseline.py`로 다시 재고, `PERFORMANCE.md`와 `README.md`의 모델 비교표에 넣는다. 먼저 잰 값은 투수별 39.2% / 80.6%, 투수 x 좌우 x 카운트 42.2% / 84.6%다. 다르게 나오면 원인을 찾고 다시 잰 값을 쓴다.
- [ ] **Step 2:** `docs/ADR.md`에 ADR-0009를 쓴다. 기본 분석과 추가 조사를 합친 방식을 고른 이유, A와 B를 버린 이유, LangChain을 쓰지 않은 이유, Task 1과 8의 결과를 담는다.
- [ ] **Step 3:** README 소개를 전력분석 에이전트 중심으로 바꾸고 새 화면을 넣는다. 확인하지 않은 효과는 쓰지 않는다.
- [ ] **Step 4:** `CLAUDE.md`의 git 미연동, 테스트 없음 내용을 현재 상태로 고친다.
- [ ] **Step 5:** `./venv/bin/python -m pytest tests/ -q` → 모두 PASS. 커밋 — `docs: 전력분석 에이전트 문서 정리`

## 단계별 학습

각 Task가 끝나면 만든 것과 이유를 쉬운 말로 설명하고, 면접 질문 3개를 묻는다. 사용자가 답하면 부족한 부분을 보충한다.

| Task | 주제 |
|---|---|
| 1 | LLM의 도구 호출, 모델을 시험하는 법 |
| 2~3 | 데이터 검사, 표본 크기, 신뢰구간 |
| 4~5 | 비교 기준, LLM이 숫자를 지어내는 문제 |
| 6 | 에이전트 반복 구조, 실패 처리 |
| 7~8 | 서비스 화면, 평가 설계, 뒷날짜 확인 |
