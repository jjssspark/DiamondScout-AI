# 터치 기록 화면 (3단계) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 경기장에서 휴대폰으로 공마다 2~3번 눌러 투구를 기록하고, 분석 탭이 그대로 읽는 CSV로 내보내는 오프라인 웹페이지를 GitHub Pages에 올린다.

**Architecture:** `recorder/` 폴더 하나에 빌드 없는 HTML/JS를 둔다. 계산(`logic.js`)과 저장(`storage.js`)은 DOM을 모르는 ES 모듈이라 `node --test`로 검사하고, 화면(`app.js`)은 그 둘을 부르기만 한다. 경기는 "이벤트 목록"으로 저장하고, 화면 상태와 CSV 줄은 매번 처음부터 다시 계산한다.

**Tech Stack:** 순수 HTML/CSS/JS(ES 모듈), Node 22 `node:test`, 서비스 워커, GitHub Actions Pages 배포, 기존 pytest(계약 시험).

**Spec:** `docs/superpowers/specs/2026-12-20-touch-recorder-design.md`

## Global Constraints

- 무료만. 외부 스크립트, 폰트, CDN, 분석 도구를 불러오지 않는다. 기록은 기기 밖으로 보내지 않는다 (`fetch`는 서비스 워커의 자기 파일 캐시에만).
- 기존 투수 모드, 타자 모드, 예측 모델, Render 배포, `services/scouting_agent/pitch_log.py`는 바꾸지 않는다.
- CSV 열(순서 그대로): 날짜, 투수, 타자 좌우, 볼, 스트라이크, 구종, 타석 번호, 공 순서, 코스, 결과, 구속, 이닝, 주자. UTF-8 BOM. 줄바꿈 `\r\n`.
- 결과 8가지: 볼, 루킹, 헛스윙, 파울, 아웃, 안타, 장타, 사구. 주자: 있음/없음(기본 없음). 타자 좌우: 좌/우. 코스: 0~9 또는 빈칸.
- 구종 이름은 `PITCH_LABEL_KR`(services/scouting_service.py)과 같아야 한다. 먼저 보이는 6개: FF, SI, SL, CH, FC, CU.
- 파일 경로, 서비스 워커 범위, manifest `start_url`은 상대 경로(`./`). 주소 `https://jjssspark.github.io/DiamondScout-AI/`.
- 버튼 최소 48px, 세로 휴대폰 기준. 팔레트 남색 `#14203c`, 빨강 `#c8102e`, 베이지 `#f4f2ec`, 시스템 글꼴.
- 화면 문구(그대로): "경기가 끝나면 꼭 내보내기", "아이폰은 홈 화면에 추가해서 쓰기", 저장 실패 시 "저장하지 못했습니다. 지금 내보내기를 눌러 파일로 받아두세요".
- `alert`/`confirm`/`prompt`는 쓰지 않는다(지우기 확인은 화면 안에서). 사용자 글자는 `textContent`로만 넣는다.

## Review Focus

- 볼넷 뒤에 다음 타석 좌/우를 안 누르고 구종을 누름 → 공이 기록되지 않고 "타자 좌/우를 먼저 고르세요"가 보인다 → Task 1 `pitch before batter throws`
- 이닝 중간 투수 교체 → 아웃, 이닝, 타석 번호를 이어간다 → Task 1 `pitcher change keeps outs and at-bat numbers`
- 아웃 직접 고치기로 3아웃이 되면 이닝이 넘어가고, 되돌리면 원래 이닝으로 돌아간다 → Task 1 `manual out correction rolls inning and undoes`
- 투수 이름 `=SUM(A1)`, 쉼표, 따옴표 → CSV가 깨지지 않고 수식으로 실행되지 않으며 분석 탭이 읽는다 → Task 1 `csv escapes names`, Task 2 계약 시험
- 저장 공간이 꽉 참(`setItem`이 던짐) → 기록은 화면에 남고 저장 실패 문구가 보인다 → Task 3 `saveGame returns false when storage throws`

---

### Task 1: 계산 로직

**Files:**
- Create: `recorder/logic.js`
- Test: `recorder/tests/logic.test.mjs`

**Interfaces:**
- Produces (모두 `export`, 입력을 바꾸지 않고 새 객체를 돌려준다):
  - `PITCHES: Array<{code: string, label: string, main: boolean}>` — PITCH_LABEL_KR 순서 그대로, OTHER 포함. `main`은 FF, SI, SL, CH, FC, CU만 true
  - `RESULTS: string[]` — 위 8가지 순서
  - `newGame({id: string, date: string, pitcher: string, startInning?: number}) -> Game` — `Game = {id, date, startInning, events: Event[]}`, 첫 이벤트는 `{type: "pitcher", name}`
  - `Event` 종류: `{type: "pitcher", name}`, `{type: "batter", stand: "L"|"R"}`, `{type: "pitch", code, result, zone: number|null, speed: number|null}`, `{type: "outs", delta: number}`, `{type: "runners", value: "있음"|"없음"}`
  - `addEvent(game: Game, event: Event) -> Game` — 규칙 위반이면 `Error`(메시지는 화면에 그대로 보여줄 한국어)
  - `undo(game: Game) -> Game` — 마지막 이벤트 하나를 지운다. 첫 `pitcher` 이벤트는 지우지 않는다
  - `replay(game: Game) -> {rows: Row[], state: State}`
    - `State = {inning, outs, balls, strikes, atBat, pitchNo, inAtBat: boolean, stand: "L"|"R"|null, pitcher, runners, pitchCount}`
    - `Row = {date, pitcher, stand: "좌"|"우", balls, strikes, pitchLabel, atBat, pitchNo, zone, result, speed, inning, runners}` (balls/strikes는 던지기 전 값)
  - `toCsv(rows: Row[]) -> string` — BOM + 헤더 + 줄
  - `csvFileName(date: string) -> string` — `투구기록_${date}.csv`

- [ ] **Step 1: 실패하는 테스트 작성** (`node:test`, `node:assert/strict`)

```js
test("ball four ends at-bat and next at-bat starts 0-0")  // 볼 4개 → inAtBat false, atBat 1; batter R → atBat 2, balls 0
test("rows record count before the pitch")                 // 볼, 루킹, 파울 → rows의 (balls,strikes) = (0,0),(1,0),(1,1)
test("foul with two strikes keeps count")                  // 루킹,루킹,파울 → strikes 2, inAtBat true
test("strikeout adds out, third out rolls inning")         // 삼진 3번 → inning 2, outs 0
test("in-play out adds out; hit and HBP do not")
test("pitch before batter throws")                         // newGame 직후 pitch → throws /타자 좌\/우를 먼저/
test("batter during at-bat throws")
test("undo restores previous state exactly")               // 10개 이벤트 뒤 undo = 9개로 replay한 것과 deepEqual
test("undo never removes first pitcher event")
test("pitcher change keeps outs and at-bat numbers")       // 1아웃에서 pitcher B → 다음 타석 atBat 이어짐, rows의 pitcher B, outs 1
test("manual out correction rolls inning and undoes")      // 2아웃 + outs +1 → inning 2; undo → inning 1, outs 2
test("outs delta cannot make outs negative")               // outs 0에서 delta -1 → throws
test("speed and zone stay on their pitch only")            // zone 0은 0, null은 빈칸, 다음 공 speed null
test("runners value applies to following pitches")
test("csv has bom, header order and crlf")                 // startsWith("﻿날짜,투수,타자 좌우,볼,스트라이크,구종,타석 번호,공 순서,코스,결과,구속,이닝,주자\r\n")
test("csv escapes names")                                  // '=SUM(A1)' → "'=SUM(A1)"; 'Kim, "Ace"' → "\"Kim, \"\"Ace\"\"\""
test("inputs are not mutated")                             // deep freeze 한 game으로 addEvent, undo가 동작
test("main pitches are the six")                           // PITCHES.filter(p=>p.main).map(p=>p.code) 집합 == FF,SI,SL,CH,FC,CU
```

- [ ] **Step 2: 실패 확인** — Run: `node --test recorder/tests/` → FAIL (`Cannot find module`)
- [ ] **Step 3: `recorder/logic.js` 구현** — `replay`가 이벤트를 앞에서부터 한 번 훑으며 상태를 만든다. `addEvent`는 `replay`로 현재 상태를 보고 규칙(타석 중이 아닌데 pitch, 타석 중인데 batter, 음수 아웃, 모르는 결과/구종, zone 0~9 밖, speed가 양수 숫자가 아님)을 검사한 뒤 새 배열로 붙인다. 낫아웃은 따로 다루지 않는다(스펙 6장: 아웃 고치기로 맞춤).
- [ ] **Step 4: 통과 확인** — 같은 명령 → 모두 pass
- [ ] **Step 5: 커밋** — `feat: 터치 기록 계산 로직`

### Task 2: 분석 탭과의 계약 시험

**Files:**
- Create: `recorder/tests/make_sample_csv.mjs` — 예시 경기 하나를 이벤트로 만들어 CSV를 첫 인자 경로에 쓰고 공 수를 출력한다. 두 투수, 볼넷, 삼진, 아웃 고치기, 존 밖(0), 이름 `=Kim, "Ace"` 포함. `--labels`면 PITCHES를 `[[code,label],...]` JSON으로 출력
- Test: `tests/test_recorder_contract.py`

**Interfaces:**
- Consumes: Task 1의 `newGame`, `addEvent`, `replay`, `toCsv`, `PITCHES`; `load_pitch_log(path) -> PitchLog`, `PITCH_LABEL_KR`

- [ ] **Step 1: 실패하는 테스트** — node가 없으면 `pytest.skip`

```python
def test_recorder_csv_loads_in_analysis_tab(tmp_path):  # load_pitch_log 성공, unknown_pitches == [], len(df) == 스크립트가 낸 공 수
def test_recorder_csv_values(tmp_path):                   # 투수 두 명, 첫 줄 (balls,strikes)=(0,0), zone 0이 남음, 이름이 "'="로 시작
def test_pitch_labels_match_python():                    # --labels 출력 == [list(i) for i in PITCH_LABEL_KR.items()]
```

- [ ] **Step 2: 실패 확인** — `./venv/bin/python -m pytest tests/test_recorder_contract.py -q` → FAIL
- [ ] **Step 3: `make_sample_csv.mjs` 작성**
- [ ] **Step 4: 통과 확인** — 같은 명령 → 3 passed
- [ ] **Step 5: 커밋** — `test: 터치 기록 CSV가 분석 탭에서 읽히는지 확인`

### Task 3: 저장과 화면

**Files:**
- Create: `recorder/storage.js`, `recorder/index.html`, `recorder/app.js`, `recorder/style.css`
- Test: `recorder/tests/storage.test.mjs`

**Interfaces:**
- Consumes: Task 1 전부
- Produces (`storage.js`, 인자 `store`는 `getItem/setItem/removeItem`을 가진 객체):
  - `STORAGE_KEY = "ds-recorder-games-v1"`
  - `loadGames(store) -> Game[]` — 깨진 JSON이면 `[]`
  - `saveGame(store, game) -> boolean` — 같은 id는 바꿔 넣음, `setItem`이 던지면 `false`
  - `deleteGame(store, id) -> boolean`
  - `knownPitchers(games) -> string[]` — 최근 경기 먼저, 중복 없음

- [ ] **Step 1: 실패하는 테스트** — `round trip`, `replaces same id`, `broken json gives empty list`, `saveGame returns false when storage throws`, `deleteGame`, `knownPitchers recent first unique`
- [ ] **Step 2: 실패 확인** — `node --test recorder/tests/` → storage 테스트 FAIL
- [ ] **Step 3: `storage.js` 구현, 통과 확인**
- [ ] **Step 4: 화면 구현** — 한 페이지 안에서 세 화면을 바꿔 보인다
  - 경기 목록: 새 경기, 열기, 내보내기, 지우기(화면 안 확인)
  - 경기 시작: 날짜 기본 오늘, 투수 이름 입력 + `datalist`로 지난 이름
  - 기록: 상단 이닝·아웃·B-S·공 수 / 좌·우 → 구종 6개+더 보기 → 결과 8개 → 코스 3x3+존 밖+건너뛰기 / 되돌리기 / 접힌 칸(구속, 주자, 아웃 ±, 투수 바꾸기) / 내보내기
  - 이벤트마다 `saveGame`, 실패하면 위 문구를 빨간 띠로. `addEvent`의 오류는 안내 줄에. 내보내기는 `Blob` + `a[download]`
- [ ] **Step 5: 브라우저 확인** — `python3 -m http.server -d recorder 8765` + 크롬 390x844: 볼넷 타석, 삼진 타석, 되돌리기, 새로고침 뒤 기록 유지, 내보낸 CSV를 `load_pitch_log`로 읽기. 스크린샷 `output/screenshots/recorder-record.png`
- [ ] **Step 6: 커밋** — `feat: 터치 기록 화면과 저장`

### Task 4: 오프라인과 배포

**Files:**
- Create: `recorder/sw.js`, `recorder/manifest.webmanifest`, `recorder/icon.svg`, `.github/workflows/recorder-pages.yml`
- Modify: `recorder/index.html`(manifest 링크, 서비스 워커 등록)

- [ ] **Step 1: 서비스 워커** — 캐시 이름 `ds-recorder-v1`. install 때 `./`, `index.html`, `app.js`, `logic.js`, `storage.js`, `style.css`, `manifest.webmanifest`, `icon.svg`를 담고, fetch는 같은 출처 GET만 캐시 먼저, activate 때 이름이 다른 캐시를 지운다
- [ ] **Step 2: 오프라인 확인** — 로컬 서버로 한 번 연 뒤 오프라인으로 바꾸고 새로고침 → 화면과 기록 유지, 공 하나 더 기록 → 저장
- [ ] **Step 3: 워크플로** — `push`(main, paths `recorder/**`, 이 워크플로 파일) + `workflow_dispatch`. configure-pages, upload-pages-artifact(path는 `recorder/tests`를 뺀 복사본), deploy-pages. 권한 `pages: write`, `id-token: write`. 쓰기 전에 Context7로 액션 버전 확인
- [ ] **Step 4: 커밋** — `feat: 터치 기록 오프라인과 Pages 배포`

### Task 5: 연결과 문서

**Files:**
- Modify: `ui/agent_report.py`(안내 문구에 기록 화면 주소), `README.md`(기록 화면 소개, 스크린샷, 테스트 명령 `node --test recorder/tests/`), `docs/ADR.md`(ADR-0011: 기록 화면을 Gradio 밖 정적 페이지로, 이벤트 목록 저장)

- [ ] **Step 1: 문서와 문구 수정**
- [ ] **Step 2: 전체 확인** — `./venv/bin/python -m pytest tests -q`, `node --test recorder/tests/` 모두 통과
- [ ] **Step 3: 커밋** — `docs: 터치 기록 화면 문서`

main에 합친 뒤: `gh api -X POST repos/jjssspark/DiamondScout-AI/pages -f build_type=workflow`로 Pages를 켜고(사용자가 맡김), 워크플로가 끝나면 주소를 열어 확인한다.
