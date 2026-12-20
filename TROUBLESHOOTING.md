# 트러블슈팅 기록 (DiamondScout_AI)

> 이 프로젝트 전용 트러블슈팅 로그. 다른 프로젝트 기록은 `~/Project/TROUBLESHOOTING.md`(전역 공용 파일)에 있다.
> 포트폴리오·면접 자료로 그대로 쓸 수 있게, 문제 → 원인 → 해결 → 추후 관리를 항상 채운다.

## 작성 규칙

1. 문제를 해결한 직후에 쓴다.
2. 재현되지 않은 추측은 원인에 쓰지 않는다. 확인한 것과 추정한 것을 구분한다.
3. 실패한 시도도 남긴다.
4. 새 항목은 인덱스 표 맨 위에 추가하고(최신순), 본문은 아래에 이어 붙인다.
5. ID는 `TS-001`부터 순번.
6. 로그·에러 메시지는 원문 그대로 코드블록에 넣는다.
7. 비밀값은 `<REDACTED>`로 치환한다.

---

## 인덱스

| ID | 날짜 | 영역 | 문제 | 심각도 | 상태 |
|---|---|---|---|---|---|
| TS-014 | 2026-12-20 | FE | 터치 기록 화면에서 구속을 적고 바로 구종을 누르면 첫 탭이 안 먹힘 — JS로 누르는 시험에서는 재현이 안 됐고, 실제 마우스 이벤트로 눌러야 보였던 "누르는 사이에 버튼이 바뀌는" 문제였음 | Medium | 해결됨 |
| TS-013 | 2026-12-20 | FE / 스타일 | 인쇄 묶음의 종류 버튼과 받은 파일 줄이 검은 배경에 남색 글자로 안 읽힘 — 테스트와 리뷰는 다 통과했고, 브라우저가 다크 모드일 때만 생기는 Gradio 색 변수 충돌이었음 | Medium | 해결됨 |
| TS-012 | 2026-12-17 | BE / 외부 API | 전력분석 에이전트가 연결은 되는데 매번 기본 리포트로 바뀜 — 키나 코드가 아니라 Groq 무료 한도(분당 8K 토큰, 하루 100회)에 걸린 것이었고, 화면과 로그에 이유가 안 남아 한 번 더 헤맴 | High | 우회 적용 |
| TS-011 | 2026-08-19 | Build / 문서 | README mermaid 다이어그램이 GitHub에서 `Syntax error in text`만 띄우고 안 그려짐 — 원인은 노드도 스타일도 아니고 점선 화살표 라벨 안의 마침표였음 | Medium | 해결됨 |
| TS-010 | 2026-08-17 ~ 2026-08-18 | ML / Infra | GRU 학습이 `model.fit()` 진입 직후 CPU 0%·RSS 3.8MB로 65분간 정지 — 느린 게 아니라 교착. 원인은 데이터도 스레드 수도 아니고 pyarrow와 TensorFlow의 dylib 로드 순서였음 | High | 해결됨 |
| TS-009 | 2026-08-17 | Build / Test | 전처리 CLI가 `ModuleNotFoundError: No module named 'data'`로 죽음 — repo 루트의 `data/` 폴더 안에서 나는 에러라 원인이 직관과 반대였고, 테스트 53개·브라우저 검증·잔존 참조 grep이 전부 통과한 채 커밋됨 | High | 해결됨 |
| TS-008 | 2026-08-17 | FE / 데이터 해석 | 스트라이크 존 보드가 처음부터 좌우로 뒤집혀 그려지고 있었음 — 추천 문구는 계속 맞았고 그림만 거울상이라 아무도 눈치채지 못했음 | High | 해결됨 |
| TS-007 | 2026-08-16 | FE | "순수 이동" 리팩터링 후 `분석 실행`이 `NameError`로 전부 실패 — 바이트 동일성 검증·코드 리뷰·테스트 23개를 모두 통과했는데도 커밋 시점부터 앱의 주기능이 죽어 있었음 | Critical | 해결됨 |
| TS-006 | 2026-08-05 | Infra | 공개 데모 배포처로 고른 Hugging Face Spaces가 생성 시점에 402 반환 — Gradio Space 무료 티어가 PRO 전용으로 바뀌어 있었음 | High | 해결됨 |
| TS-005 | 2026-08-05 | Build | PDF 리포트에서 해외 선수 이름의 라틴 악센트 문자(í/ó/ñ 등)가 통째로 빠짐 — AppleGothic 단독 지정의 글리프 커버리지 부족 | Medium | 해결됨 |
| TS-004 | 2026-08-05 | FE | Instant Scout Q&A 채팅 버블 배경색 CSS가 안 먹힘 — 정적 CSS 파일 기준 클래스 가정이 실제 렌더링 DOM과 다름 | Low | 해결됨 |
| TS-003 | 2026-08-05 | FE | STEP4 "분석 실행" 버튼이 새로고침 직후 첫 방문에서 100% 사라짐 — Gradio 컴포넌트의 "첫 visible= 전환" 렌더링 누락 | High | 해결됨 |
| TS-002 | 2026-08-04 | FE | 마운드 장식용 `position:relative`가 절대배치 베이스 3개의 기준 조상을 바꿔 한 점에 뭉쳐 보임 | Medium | 해결됨 |
| TS-001 | 2026-08-04 | FE | 절대배치 자식만 있는 Gradio `.form` wrapper의 auto-height 붕괴로 베이스 마커 하단이 잘림 | Medium | 해결됨 |

영역: `FE` / `BE` / `DB` / `Infra` / `ML` / `Build` / `Test`
심각도: `Critical` / `High` / `Medium` / `Low`
상태: `해결됨` / `우회 적용` / `미해결` / `재발`

---

## 기록

## TS-010 · GRU 학습이 `model.fit()` 진입 직후 CPU 0%로 65분간 정지 — 데이터도 스레드 수도 아니고 pyarrow와 TensorFlow의 dylib 로드 순서 문제였음

| | |
|---|---|
| 날짜 | 2026-08-17 발견 / 2026-08-18 해결 |
| 영역 | ML / Infra |
| 심각도 | High |
| 상태 | 해결됨 |
| 소요 시간 | 1일차 65분 이상 소진 후 이월. 2일차 실험 4회로 확정 |

### 증상

`./venv/bin/python scripts/train_seq.py`가 parquet 로딩 직후 `model.fit()`에서 멈춘다.
예외 없음, 로그 없음, CPU 0%. 65분간 아무 변화가 없었다.

느려서가 아니다. 같은 41만 행을 합성 numpy 배열로 만들어 넣으면 1에폭이 4.9초에 끝난다.

`faulthandler.dump_traceback_later()`로 멈춘 지점을 떠서 얻은 스택:

```
Timeout (0:00:45)!
Thread 0x00000001f859a240 (most recent call first):
  File ".../tensorflow/python/eager/execute.py", line 53 in quick_execute
  File ".../tensorflow/python/eager/context.py", line 1688 in call_function
  File ".../polymorphic_function.py", line 1110 in _initialize_uninitialized_variables
  ...
  File ".../keras/src/backend/tensorflow/trainer.py", line 399 in fit
```

학습 연산이 아니라 변수 초기화 단계의 첫 eager op에서 블록된다. 파이썬 스레드는
메인 하나뿐이고 CPU가 0%다 — 스핀이 아니라 C++ 런타임 안에서 락을 기다리는 상태다.

### 재현 조건

100% 재현. 데이터 크기와 무관하다 — 5,000행 1에폭에서도 똑같이 멈춘다.

격리 실험 4종(각각 합성 데이터로 GRU 1에폭, 40초 타임아웃):

| 조건 | 결과 |
|---|---|
| pyarrow 전혀 안 씀 | OK 1.3초 |
| `import pyarrow`만 (parquet은 안 읽음) | 교착 |
| pyarrow로 parquet 읽음 | 교착 |
| `import keras`를 먼저 한 뒤 pyarrow import | OK 2.3초 |

parquet를 읽는 행위가 아니라 pyarrow를 TensorFlow보다 먼저 import 하는 것이 조건이다.

### 원인

표면: parquet를 읽고 나면 Keras 학습이 멈춘다.

근본: `import pandas`가 pyarrow를 끌고 들어오면서 pyarrow의 dylib가 TensorFlow보다
먼저 로드된다. 둘 다 absl 심볼을 weak definition으로 export 하는데, macOS dyld는
weak 정의를 이미지 간에 하나로 합치고(coalescing) 먼저 로드된 쪽 정의가 이긴다.
two-level namespace는 weak 정의 합치기를 막지 못한다.

```
pyarrow/libarrow.2400.dylib          : absl 심볼 1,438개 export, WEAK_DEFINES
tensorflow/libtensorflow_cc.2.dylib  : absl 심볼 34,862개 export, 540개 undefined
```

그 결과 TF가 자기 버전이 아닌 Arrow판 `absl::Mutex`/동기화 구현을 쓰게 되고, 첫 eager
연산에서 깨어나지 않는 락을 기다린다. 예외가 없는 것도, CPU가 0%인 것도 전부
"락 대기"이기 때문이다.

버전: tensorflow 2.21.0 / keras 3.15.0 / pyarrow 24.0.0 / pandas 3.0.3 / macOS arm64.

### 시도했지만 안 된 것 · 헛다리

- "데이터가 커서 느린 것" — 1일차 초기 가설. 합성 41만 행이 4.9초에 끝나는 걸 확인하고 폐기.
- "pyarrow와 TF의 스레드풀(OpenMP) 충돌" — 1일차 종료 시점의 가설이자 인계 문서에
  적어둔 방향. 절반만 맞았다. 충돌 주체가 스레드풀이 아니라 링커 심볼이었다.
  이 가설에서 파생된 검증안 두 개는 원인을 못 짚는다:
  - parquet를 별도 프로세스에서 `.npy`로 변환해 학습 프로세스에서 pyarrow를 분리 →
    증상은 사라지지만 원인을 모른 채 파이프라인만 복잡해진다. 우회지 해결이 아니다.
  - `OMP_NUM_THREADS=1`, `KMP_DUPLICATE_LIB_OK=TRUE` → OpenMP 문제가 아니므로 무효.
- `tensorflow-metal` GPU 자원 경합 의심 — 설치돼 있지 않아 즉시 폐기(CPU 전용 실행).
- 1일차 관찰 "멈춘 프로세스가 사는 동안 다른 Keras 작업도 같이 멈춘다" — 2일차에
  재현·검증하지 않았다. 새로 띄운 프로세스도 pandas를 import 하므로 각자 같은 이유로
  멈춘 것을 "전염"으로 오독했을 가능성이 크다. 확인된 사실이 아니다.

### 해결

`scripts/train_seq.py`에서 keras를 pandas/pyarrow보다 먼저 import 한다. 한 줄이다.

```python
# TS-010: keras(TensorFlow)를 pandas/pyarrow보다 먼저 import 해야 한다. 순서를 바꾸지 말 것.
import keras  # noqa: F401  (부작용을 위한 import: TF를 pyarrow보다 먼저 로드시킨다)

import numpy as np
import pandas as pd
```

#### 재발 사례 — 같은 원인이 pytest에서도 잠복해 있었다

수정 후 전체 스위트를 돌리자 10분을 넘겨도 끝나지 않았다(이전 기록 34초). 프로세스는
CPU 0%. 같은 교착이다.

파일을 하나씩 돌리면 12개 파일 106건이 전부 통과한다. 붙여서 돌릴 때만 멈춘다:

| 실행 순서 | 결과 |
|---|---|
| `pytest tests/test_feature_builders.py tests/test_seq_infer.py` | 교착 |
| `pytest tests/test_seq_infer.py tests/test_feature_builders.py` | 26 passed in 4.36s |

pytest는 알파벳순으로 수집하므로 `test_feature_builders`(→ pandas → pyarrow)가
`test_seq_infer`(→ keras)보다 먼저 import 된다. 그 뒤 `model.predict()`에서 멈춘다.

이건 이번 수정으로 생긴 게 아니라 전날부터 잠복해 있던 것이다. 두 파일 모두 전날
존재했고, 파일 단위로 돌리면 통과하기 때문에 드러나지 않았다.

`tests/conftest.py`를 신설해 막았다. pytest는 테스트 모듈보다 conftest를 먼저 import
하므로, 여기서 keras를 잡아 두면 수집 순서와 무관하게 TF가 앞선다. TensorFlow가 없는
배포 환경을 위해 `ImportError`는 통과시킨다.

```python
try:
    import keras  # noqa: F401
except ImportError:
    pass
```

### 검증

- 전체 41만 행 학습이 완주한다. 에폭당 12~15초, CPU 296%. 65분 무변화 → 정상 동작.
- 전체 테스트 106건이 3.55초에 통과한다. (수정 전: 10분 초과 교착)
- `tests/test_import_order.py` 신설. 소스의 import 순서를 AST로 정적 검사한다.
  실제로 import 해서 확인하면 테스트 프로세스 자체가 교착하므로 정적 검사여야 한다.
  일부러 순서를 뒤집은 파일로 테스트가 실패하는 것까지 확인했다.

### 추후 관리

- TF와 parquet를 같이 쓰는 스크립트를 추가하면 `tests/test_import_order.py`의
  `TF_SCRIPTS` 목록에 넣는다. 지금은 `scripts/train_seq.py` 하나뿐이다.
- `tests/conftest.py`의 keras import를 지우지 말 것. 쓸모없어 보이지만 전체
  스위트를 살려두는 유일한 장치다.
- 이 계열은 pyarrow·TF 버전이 바뀌면 조용히 재발할 수 있다. 학습이 예외 없이 멈추면
  가장 먼저 import 순서를 의심한다.
- 서빙 경로는 numpy 추론기(`models/seq_infer.py`)라 TF를 쓰지 않는다. 영향 없다.

### 배운 점

- 예외 없이 CPU 0%로 멈추면 그건 락 대기다. 성능 문제로 접근하면 시간을 버린다.
  `faulthandler.dump_traceback_later()`는 설치가 필요 없고 한 줄이면 되는데, 1일차에
  이걸 안 떠서 65분을 추측으로 썼다. 추측 세 개를 순서대로 검증하기 전에 스택부터 뜬다.
- 격리 실험은 2×2로 짜야 원인이 갈린다. "pyarrow를 쓰면 멈춘다"까지는 1일차에도
  알았지만, `import`만 하는 조건과 `read`까지 하는 조건을 나누지 않아서
  "데이터를 읽는 게 문제"라는 틀린 방향으로 갔다.
- 파일 단위로 통과하는 테스트 스위트는 통과한 게 아니다. 106건이 개별로는 전부
  녹색인데 붙이면 멈췄다. import 부작용이 있는 코드에서는 실행 단위가 곧 조건이다.
- 가설이 절반만 맞으면 거기서 나온 해결책도 절반만 맞는다. "스레드풀 충돌"이라는
  방향은 맞았지만 그 가설로 세운 검증안 두 개는 원인을 못 짚는 우회로였다.

---

## TS-009 · 전처리 CLI가 `ModuleNotFoundError: No module named 'data'`로 죽음 — repo 루트의 `data/` 폴더 안에서 나는 에러라 원인이 직관과 반대였고, 테스트 53개·브라우저 검증·잔존 참조 grep이 전부 통과한 채 커밋됨

| | |
|---|---|
| 날짜 | 2026-08-17 |
| 영역 | Build / Test |
| 심각도 | High |
| 상태 | 해결됨 |
| 소요 시간 | 발견 즉시 원인 특정. 다만 커밋(c200826) 후 3개 태스크가 지난 뒤에야 드러남 |

### 증상

트랙 A Task 4에서 전처리를 재실행하려 하자 즉시 죽었다.

```
Traceback (most recent call last):
  File "/Users/tina/Project/DiamondScout_AI/data/preprocess_statcast.py", line 14, in <module>
    from data.player_names import attach_player_names
ModuleNotFoundError: No module named 'data'
```

`data/` 폴더는 명백히 존재하고, `data/player_names.py`도 존재하고, 같은 import를
쓰는 테스트 53개는 전부 통과한다.

### 재현 조건

- `python data/preprocess_statcast.py --year 2025` — 100% 재현.
- `pytest` — 재현되지 않음(통과).
- `python -c "from data.player_names import attach_player_names"` (루트에서) — 재현되지 않음.

즉 실행 방식에만 의존한다.

### 원인

표면: `data/preprocess_statcast.py:14`의 `from data.player_names import attach_player_names`.

근본: 파이썬은 스크립트를 직접 실행하면 `sys.path[0]`을 그 스크립트가 있는 디렉터리로
잡는다. `python data/preprocess_statcast.py`는 `sys.path[0] = <repo>/data`가 되므로,
`data`라는 이름의 패키지를 찾을 위치에 repo 루트가 없다. 반대로 pytest는 rootdir를
`sys.path`에 넣고, `python -c`는 CWD를 넣기 때문에 둘 다 정상 동작한다.

`data/` 폴더가 눈앞에 있는데 "No module named 'data'"가 나오는 게 직관과 반대라
에러 메시지만 봐서는 원인이 안 잡힌다.

혼입 시점은 `c200826`(트랙 A Task 1). 그 이전 이 파일의 import는 argparse/json/os/numpy/pandas
뿐이라 패키지 경로 import가 하나도 없었고, 따라서 스크립트 실행이 문제없이 됐다.

### 시도했지만 안 된 것 — 정확히는, 커밋 전에 통과해버린 것들

세 겹의 안전망이 전부 이 사고를 놓쳤다. 실패한 디버깅이 아니라 실패한 검증이다.

| 안전망 | 결과 | 왜 못 잡았나 |
|---|---|---|
| pytest 53건 | 전부 통과 | 테스트는 repo 루트를 `sys.path`에 넣고 돈다. 깨진 실행 경로를 안 지난다 |
| 브라우저 실기동 검증 | 정상 | 앱은 이미 만들어진 CSV를 읽는다. 전처리를 호출하지 않는다 |
| TS-007 이후 도입한 "잔존 참조 grep" | 통과 | 참조는 멀쩡하다. 심볼도 파일도 다 존재한다. 깨진 건 *실행 경로*지 참조가 아니다 |

TS-007과 같은 계열(커밋은 초록불, 실제 실행은 사망)이지만 탐지 수단이 다르다.
TS-007은 grep으로 잡혔을 사고고, TS-009는 grep으로는 원리적으로 못 잡는다.

### 해결

1. `data/preprocess_statcast.py`에 실행 방식과 무관한 부트스트랩 추가
   (`data/build_enriched_dataset.py`가 이미 쓰던 패턴과 동일):

```python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```

2. 더 중요한 조치 — 진입점을 실제로 실행하는 회귀 테스트 신설
   (`tests/test_cli_entrypoints.py`). `--help`만 호출하므로 데이터를 읽지도 쓰지도 않고
   2.4초에 끝난다.

```python
@pytest.mark.parametrize("script", ["data/preprocess_statcast.py",
                                    "data/build_enriched_dataset.py"])
def test_cli_script_starts(script):
    result = subprocess.run([sys.executable, script, "--help"],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, f"{script} 실행 실패:\n{result.stderr}"
```

### 검증

- 수정을 `git stash`로 잠시 걷어낸 상태에서 새 테스트 실행 →
  `1 failed, 1 passed` (`preprocess_statcast.py`만 실패). 테스트가 실제로 이 버그를 잡는다는 확인.
- 수정 복원 후 → `2 passed`.
- 전처리 재실행 성공: `next_pitch_dataset_2025.csv` 593,797행 × 64열.
- 재생성 결정성 확인: 추적 중인 프로파일 CSV 4개 중 3개가 바이트 동일,
  `batter_matchup_profile_2025.csv`만 의도한 `player_name` 컬럼이 추가돼 변경.

### 추후 관리

- `__main__`이 있는 스크립트를 새로 만들면 `tests/test_cli_entrypoints.py`의
  `CLI_SCRIPTS`에 추가한다. 지금 미등록 상태인 것: `data/collect_statcast.py`,
  `data/build_multi_year_profiles.py`, `data/player_names.py`
  (앞의 둘은 argparse 확인 필요, 마지막은 `--help`가 없고 실행 시 네트워크를 탄다).
- 완료 조건 갱신: 이동·정리 리팩터링에는 "잔존 참조 grep"에 더해
  "영향받는 진입점을 실제로 한 번 실행"을 넣는다.

### 배운 점

- import가 성립하는지와 실행이 되는지는 다른 질문이다. `sys.path[0]`이 실행 방식마다
  달라지므로, pytest에서 되는 import가 스크립트 실행에서 된다는 보장이 전혀 없다.
- 검증 수단이 실제 사용 경로를 지나지 않으면 몇 개를 겹쳐도 소용없다. 53개 테스트가
  통과한 사실은 이 버그에 대해 아무 정보도 주지 않았다.
- 사고가 재발했을 때 같은 처방(grep)을 반복하지 말고 탐지 수단이 그 계열을 커버하는지
  따져야 한다. TS-007의 처방은 TS-009에 원리적으로 무력했다.

---

## TS-008 · 스트라이크 존 보드가 처음부터 좌우로 뒤집혀 그려지고 있었음 — 추천 문구는 계속 맞았고 그림만 거울상이라 아무도 눈치채지 못했음

| | |
|---|---|
| 날짜 | 2026-08-17 |
| 영역 | FE / 데이터 해석 |
| 심각도 | High |
| 상태 | 해결됨 (교체로 자연 해소) |
| 소요 시간 | 발견 후 판정까지 약 1시간. 사용자 확인 1회 + 실데이터 검증 1회 |

### 증상
SVG 존 보드를 캔버스 씬으로 교체하던 중, 두 화면이 같은 칸에 서로 반대되는 좌우 라벨을
붙이는 것을 발견했다. 상대가 좌타자일 때 투수 시점 기준으로:

- 기존 SVG 보드: 화면 왼쪽 열 = `바깥쪽`
- 새 캔버스 씬:  화면 왼쪽 열 = `몸쪽`

둘 다 타자 인물은 화면 왼쪽에 그리고 있었다. 즉 기존 보드는 타자를 왼쪽에 세워 놓고
그 타자의 몸쪽을 반대편(오른쪽)에 표시하고 있었다.

### 재현 조건
- 상시. 좌타·우타 양쪽 모두. 특정 선수·카운트와 무관하다.
- 화면만 봐서는 드러나지 않는다. 숫자도 정상 범위로 나오고 에러도 없다.
- 두 개의 독립적인 존 렌더러를 나란히 놓고 라벨을 대조해야만 보인다.

### 원인

표면: `ui/zone_heatmap.py`의 `cell_xy()`가 투수 시점에서 `col 0`을 화면 왼쪽
(`GRID_LEFT + 0*CELL`)에 배치한다.

근본: `col 0`은 화면 왼쪽이 아니라 `plate_x`가 가장 음수인 쪽이다.

```
data/preprocess_statcast.py:97
col = ((x_clamped + PLATE_HALF_WIDTH) / (2 * PLATE_HALF_WIDTH) * 3).clip(0, 2.999).astype(int)
```

`plate_x` 음수가 물리적으로 어느 쪽인지를 실데이터로 확인했다. 사구는 반드시 타자 몸에
맞으므로 결정적인 판별자다 (`data/raw/statcast_2025-08.csv`, 전체 123,887구 중 사구 349구):

| 타석 | 사구 수 | `plate_x` 평균 | 음수 비율 |
|---|---|---|---|
| 좌타 | 133 | +2.005 | 0.0% |
| 우타 | 216 | −1.911 | 100.0% |

→ 좌타자 몸 = `plate_x` 양수. 좌타자는 투수 기준 왼쪽(1루 쪽) 타석에 서므로
`plate_x` 양수 = 1루 쪽 = 투수 시점 화면 왼쪽, 따라서 음수(`col 0`) = 화면 오른쪽이다.

기존 보드는 이 `col 0`을 화면 왼쪽에 그렸다. 좌우가 통째로 뒤집혀 있었다.

한편 라벨 함수 `_zone_hand_label`은 `plate_x` 부호를 직접 근거로 삼아 처음부터 맞았다
(우타 `col 0` → 몸쪽 = `plate_x` 음수 = 우타자 몸 ✓). 그래서 추천 문구는 계속 정확했고,
그림 위 좌우 배치만 어긋나 있었다.

### 시도했지만 안 된 것
- 코드만 읽고 판정하려 함. `_zone_hand_label`의 docstring("우타 기준 plate_x 음수쪽=몸쪽")과
  `cell_xy`의 화면 배치가 서로 모순인데, 둘 중 어느 쪽이 진실인지 코드 안에는 근거가 없었다.
  `plate_x`의 좌우 기준이 포수 시점인지 투수 시점인지에 따라 결론이 정반대로 갈린다.
- `_zone_hand_label`과 새 매핑을 9칸 × 좌/우타 18가지로 대조. 18/18 일치가 나왔지만
  이건 순환 논증이었다. 새 매핑을 `_zone_hand_label`에 맞춰 만들었으니 당연히 일치한다.
  라벨 함수 자체가 맞는지는 전혀 검증하지 못했다.
- 일반 투구의 `plate_x` 평균 비교를 먼저 떠올림. 투수가 바깥쪽으로 많이 던지므로 분포가
  타자 반대쪽으로 밀린다. 부호는 나오지만 "몸 쪽"을 직접 가리키지 않아 근거가 약하다.
  사구로 바꾸니 0% / 100%로 갈려 해석 여지가 사라졌다.

### 해결
1. 사용자에게 야구 사실을 확인받았다 — 좌타자는 투수 기준 왼쪽(1루 쪽), 우타자는 오른쪽(3루 쪽).
2. 사구 데이터로 `plate_x` 부호 규약을 실증했다(위 표).
3. 새 캔버스 씬(`ui/scene.py` + `ui/static/scene.js`)이 이미 물리적으로 맞게 그리고 있음을
   확인하고 그대로 채택했다. `to_scene_index()`는 수정하지 않았다.

기존 SVG 보드는 Task 5Z에서 캔버스로 교체되며 화면에서 빠졌다. 코드는
`ui/zone_heatmap.py`에 남아 있으나 호출되지 않는다(`_zone_hand_label`만 계속 쓰인다).

### 검증
- 사구 349구: 좌타 `plate_x` 음수 비율 0.0%, 우타 100.0%. 해석 여지 없음.
- 브라우저 실측: 투수 모드에서 몸쪽 칸(scene idx 2) x=687, 바깥쪽 칸(idx 0) x=834.
  좌타자 인물이 화면 왼쪽에 그려지므로 몸쪽이 타자 쪽에 온다.
- 타자 모드에서 좌우가 정확히 반전(idx 0이 x=687). 엔진 셀프체크 `mirror.ok` 통과.
- `pytest` 36개 통과.

### 추후 관리
- `ui/zone_heatmap.py`의 미사용 렌더러 5개(`_render_strike_zone_board`,
  `render_pitcher_zone_board`, `render_batter_zone_board`, `_svg_batter_silhouette`,
  `_zone_color`)는 좌우가 뒤집힌 채로 남아 있다. 되살리려면 `cell_xy()`의 열 배치를
  먼저 고쳐야 한다. 제거 여부는 Task 7에서 판정한다.
- PDF 리포트 경로의 matplotlib 존 함수(`render_pitcher_hotcold_zone` 등)도 같은 좌우 규약을
  쓰는지 확인하지 않았다. 현재 호출되지 않지만 되살릴 때 점검할 것.

### 배운 점
- 파생값의 물리적 의미는 파생식이 아니라 원본 데이터로 확인한다. `col`이 `plate_x`에서
  나온다는 것까지는 코드로 알 수 있지만, `plate_x` 음수가 1루 쪽인지 3루 쪽인지는 코드
  어디에도 없다. 데이터를 봐야 한다.
- 한쪽에 맞춰 만든 것을 그 한쪽과 대조하는 건 검증이 아니다. 18/18 일치는 아무것도
  증명하지 못했다. 외부의 독립적인 근거(사구 분포)가 들어와서야 판정이 됐다.
- 좌우 반전 버그는 화면으로 안 잡힌다. 숫자가 정상 범위이고 에러도 없어서, 두 개의 독립
  구현을 나란히 놓기 전까지 아무도 몰랐다. 교체 작업이 아니었다면 계속 남아 있었을 것이다.
- 도메인 사실 한 줄(타석 위치)을 사람에게 물은 것이 가장 빠른 진전이었다. 코드만으로는
  아무리 봐도 두 가설이 대등했다.

---

## TS-007 · "순수 이동" 리팩터링 후 `분석 실행`이 `NameError`로 전부 실패 — 바이트 동일성 검증·코드 리뷰·테스트 23개를 모두 통과했는데도 커밋 시점부터 앱의 주기능이 죽어 있었음

| | |
|---|---|
| 날짜 | 2026-08-16 |
| 영역 | FE |
| 심각도 | Critical |
| 상태 | 해결됨 |
| 소요 시간 | 발견까지 커밋 2개 분량(약 6시간), 수정 자체는 1줄 |

### 증상
UI 개편 중 3열 레이아웃 작업자가 앱을 실제로 띄워 `분석 실행`을 누르자 즉시 실패했다.

```
NameError: name '_risk_summary_line' is not defined
```

앱 기동은 정상이고, 화면도 정상적으로 그려지고, 테스트 23개도 전부 통과한다. 버튼을 눌러야만 드러난다.

### 재현 조건
- 환경: 커밋 `7f80684` 이후 어느 시점이든
- 재현 절차: `./venv/bin/python app.py` → 브라우저에서 `분석 실행` 클릭
- 재현율: 항상 (100%)

### 원인
- 표면: `app.py`에 `_risk_summary_line` import가 없다.
- 근본(확인됨): 커밋 `7f80684`("렌더링 함수 분리 — 순수 이동")에서 `_risk_summary_line`을 `app.py`에서 `ui/result_panel.py`로 옮기면서, 함수 본문은 옮겼지만 `app.py`에 남아 있던 호출부 4곳(당시 364~367행)에 대한 import를 추가하지 않았다. 파이썬은 모듈 로드 시점에 이름 해석을 하지 않으므로 import가 없어도 기동은 성공하고, 그 함수를 실제로 부르는 순간에만 터진다.

  ```
  git show 7f80684:app.py | grep _risk_summary_line
  → 364~367행 호출부 4건만 나오고 import 라인은 없음
  ```

- 왜 검증을 다 통과했는가 (이게 진짜 교훈이다):
  1. 바이트 동일성 검증의 사각지대. 이동 검증은 "옮겨간 코드가 원본과 같은가"를 본다. 이건 통과했다. 하지만 남겨진 호출부가 옮겨간 이름에 여전히 닿는가는 검증 범위 밖이었다. 이동 리팩터링의 실제 위험은 옮긴 쪽이 아니라 남은 쪽에 있다.
  2. 코드 리뷰가 diff만 봤다. diff에는 "app.py에서 함수 삭제 / result_panel.py에 함수 추가"가 정합하게 보인다. 삭제된 함수의 잔존 호출부는 diff의 컨텍스트 밖이라 눈에 띄지 않았다.
  3. 테스트가 그 경로를 안 지난다. 23개 테스트 전부 서비스·모델 계층 단위 테스트였고, `app.py`의 이벤트 핸들러를 타는 테스트가 하나도 없었다. 커버리지 숫자만 보면 아무 문제가 없다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| 이동 전후 소스 바이트/AST 동일성 비교 | 통과 | 옮긴 코드만 검증한다. 남은 호출부는 대상이 아니다 |
| 코드 리뷰(diff 기반) | 통과 | 삭제된 심볼의 잔존 참조는 diff 컨텍스트에 안 나온다 |
| `pytest` 전체 실행 | 23 passed | `app.py` 이벤트 핸들러를 지나는 테스트가 없다 |
| 앱 기동 확인 | HTTP 200 | 파이썬은 호출 시점에 이름을 해석한다. 기동만으로는 안 드러난다 |

### 해결
`app.py`의 `ui.result_panel` import 목록에 `_risk_summary_line` 한 줄 추가. 로직은 건드리지 않았다.

### 검증
- `./venv/bin/pytest` → 23 passed, 회귀 0건
- `./venv/bin/python app.py` → 7862에서 HTTP 200
- 브라우저에서 `분석 실행` 클릭 → 존 보드·추천 구종·Top-3·위험도 배지까지 전부 정상 렌더
- 브라우저 콘솔 에러: 앱 코드 기인 0건 (Gradio 자체 CDN 번들의 CSS preload 실패 1건은 이번 변경과 무관)

### 추후 관리
- 이동 리팩터링의 완료 조건에 "잔존 참조 확인"을 넣는다. 심볼을 옮겼으면 `grep -rn "<심볼>" .` 로 남은 호출부를 전부 찾아 import가 닿는지 확인한다. 바이트 동일성만으로는 부족하다.
- `app.py` 이벤트 핸들러를 지나는 스모크 테스트가 없다. 최소한 `분석 실행` 경로를 한 번 호출하는 테스트를 만들면 이 부류가 CI에서 잡힌다. (미착수 — 다음 작업 후보)
- `import`만 없어도 기동은 성공한다는 점 때문에, "앱이 뜬다"를 리팩터링 검증으로 쓰면 안 된다. 주기능을 실제로 한 번 눌러봐야 한다.

### 배운 점
- "순수 이동"이라는 말이 안전을 보장하지 않는다. 옮기는 행위 자체는 안전해도, 이동은 항상 호출부와의 연결을 끊을 기회를 만든다. 검증은 옮긴 코드가 아니라 연결이 유지되는지를 봐야 한다.
- 정적 검증 3종(동일성·리뷰·테스트)을 다 통과해도 실행 한 번을 못 이긴다. 이 버그는 사람이 버튼을 누른 첫 순간에 즉시 드러났다. 리팩터링 뒤에는 주기능을 손으로 눌러보는 절차가 비용 대비 효과가 가장 크다.
- 파이썬의 지연 이름 해석이 위험을 뒤로 미룬다. 컴파일 언어였다면 커밋 전에 빌드가 깨졌을 문제다. 이 언어에서는 그 안전망이 없다는 걸 전제로 검증을 설계해야 한다.


## TS-006 · 공개 데모 배포처로 고른 Hugging Face Spaces가 생성 시점에 402 반환 — Gradio Space 무료 티어가 PRO 전용으로 바뀌어 있었음

| | |
|---|---|
| 날짜 | 2026-08-05 |
| 영역 | Infra |
| 심각도 | High |
| 상태 | 해결됨 |
| 소요 시간 | 약 1시간 (플랫폼 조사·재선정·모델 축소 포함) |

### 증상
포트폴리오용 공개 데모 링크를 만들기 위해 Hugging Face Spaces에 Gradio Space를 생성하는 시점에서 실패했다. 배포 번들(207MB)을 준비하고 CLI 로그인까지 끝낸 뒤였다:
```
402 Client Error: Payment Required
Static Spaces are free for everyone, but hosting Gradio and Docker Spaces on free cpu-basic requires a PRO subscription.
```

### 재현 조건
- 환경: 무료(비PRO) Hugging Face 계정, `hf` CLI 로그인 완료 상태
- 재현 절차: `create_repo(repo_type="space", space_sdk="gradio")` 호출
- 재현율: 항상

### 원인
- 표면: 무료 계정으로 Gradio Space를 만들 권한이 없음
- 근본(확인됨): Hugging Face가 무료 cpu-basic 하드웨어에서 Gradio·Docker Space 호스팅을 PRO 구독 전용으로 전환했고, 무료로 남은 건 Static Space뿐이다. 이 프로젝트는 서버 사이드 파이썬 추론이 필수라 Static Space로는 대체가 불가능하다.
- 잘못 세웠던 전제: "Gradio 앱이면 HF Spaces 무료 티어가 표준 선택지"라는 전제로 배포처를 먼저 정하고 번들부터 만들었다. 배포처의 현재 무료 조건을 확인하기 전에 준비 작업을 시작한 것이 실제 손실 원인이었다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| `huggingface-cli login` (시스템 파이썬) | `TypeError: type 'Choice' is not subscriptable` | 시스템 파이썬의 click/typer 버전 조합이 맞지 않음. 프로젝트 venv(click 8.4.2 / typer 0.25.1)에서는 정상 |
| `huggingface-cli` 사용 | 폐기 경고 후 동작 안 함 | `hf`로 대체됨. `hf auth login`은 토큰 붙여넣기가 아니라 OAuth 디바이스 플로우 |
| Gradio Space 생성 | 402 Payment Required | 위 근본 원인 |

### 해결
배포처를 Render 무료 티어(512MB RAM / 0.1 CPU, 카드 불필요, Python 자동 감지)로 교체하고, 그 메모리 한도에 맞게 배포판을 줄였다.

1. 의존성 축소 — `requirements-deploy.txt`에서 tensorflow·pybaseball 외에 faiss-cpu·sentence-transformers도 제외. RAG 검색 결과(`context_chunks`)가 `db_save_qa_log()`에만 전달되고 `coach_agent.answer()`에는 들어가지 않는 것을 코드에서 확인했기 때문이다. 없으면 `app.py`의 기존 try/except가 `rag_service=None`으로 정상 degrade 한다.
2. 모델 축소 — 후보 4개를 추측 없이 실제로 학습해 측정(`scripts/compare_model_sizes.py`):

   | 설정 | 트리/깊이/리프 | 크기 | top-1 | top-3 |
   |---|---|---|---|---|
   | 현재값 | 150 / 16 / 30 | 188.0MB | 39.54% | 78.75% |
   | 채택 | 80 / 14 / 80 | 38.3MB | 38.99% | 77.42% |
   | 공격적 | 60 / 12 / 150 | 13.5MB | 38.65% | 76.14% |
   | 최대 | 40 / 10 / 300 | 3.8MB | 38.08% | 74.40% |

   원본 모델은 그대로 두고 배포 전용 아티팩트만 따로 만들어(`scripts/train_deploy_model.py`), 문서에 기재된 대표 성능 수치는 원본 기준으로 유지했다. `PITCH_MODEL_FILE` 환경변수로 로드 대상을 선택했다.

   (2026-08-18 후속) 서빙이 LightGBM으로 넘어가면서 이 2티어 구조는 없앴다. 모델이 9.9MB라 축소판을 따로 둘 이유가 사라졌다. `scripts/train_deploy_model.py`, `models/next_pitch_model_deploy.joblib`, `PITCH_MODEL_FILE` 환경변수를 전부 지웠다.
3. 포트 바인딩 — `app.py`가 `PORT` 환경변수를 읽도록 변경(Render가 주입).

### 검증
배포판과 동일한 의존성만 설치한 깨끗한 venv에서 앱을 임포트해 실측했다:
```
[경고] RAGService 초기화 실패, 도메인 문서 검색 없이 진행합니다: No module named 'faiss'
[경고] .env에 DB_HOST/DB_PORT/DB_USER/DB_NAME이 설정되지 않아 DB 로깅을 사용하지 않습니다.

[측정] 임포트+UI 구성 12.1s
[측정] 최대 RSS 359 MB
```
- 최대 RSS 350~360MB로 512MB 한도 대비 약 150MB 여유 확인
- faiss 부재·DB 부재 모두 앱을 죽이지 않고 degrade 하는 것 확인
- 번들 총 57MB(앱 + 데이터 19MB + 모델 38MB), 테스트 14건 통과

### 추후 관리
- 재발 방지: 배포처를 정하기 전에 그 시점의 무료 티어 조건을 먼저 확인한다. 플랫폼 무료 정책은 자주 바뀐다.
- 모니터링: Render 무료 인스턴스는 15분 무활동 시 슬립 → 첫 요청 콜드 스타트가 발생한다. 데모 링크 옆에 안내 문구가 필요하다.
- 남은 리스크: 실측 RSS는 앱 기동 직후 기준이다. 분석 실행 시 matplotlib figure·PDF 생성으로 추가 점유가 생기므로, 실제 배포 후 OOM이 나면 더 작은 모델(13.5MB, top-3 76.1%)로 한 단계 더 내릴 수 있다.
- 후속 작업: Groq API 키 발급(로그인 이슈로 미해결). 키가 없으면 Q&A는 규칙 기반으로만 답한다.

### 배운 점
번들 준비·CLI 로그인·의존성 정리까지 다 끝낸 뒤에야 "그 플랫폼에 무료로 올릴 수 있는가"라는 가장 앞단 제약에 막혔다. 배포 작업의 순서는 *번들 준비 → 배포처 선정*이 아니라 배포처의 현재 제약 확인 → 그 제약에 맞춘 번들 준비여야 한다. 다만 이 실패 덕분에 메모리 한도라는 강제 제약이 생겼고, 그 과정에서 RAG가 답변 생성에 실제로는 쓰이지 않는다는 사실과 모델을 4.9배 줄여도 정확도 손실이 0.55%p뿐이라는 사실을 측정으로 확인했다.

### 참고
- Render 무료 티어(2026-08 확인): 512MB RAM / 0.1 CPU, 월 750시간, 카드 불필요, 15분 무활동 시 슬립

---

## TS-005 · PDF 리포트에서 해외 선수 이름의 라틴 악센트 문자(í/ó/ñ 등)가 통째로 빠짐 — AppleGothic 단독 지정의 글리프 커버리지 부족

| | |
|---|---|
| 날짜 | 2026-08-05 |
| 영역 | Build |
| 심각도 | Medium |
| 상태 | 해결됨 |
| 소요 시간 | 약 15분 |

### 증상
로컬 실행 로그(`/private/tmp/diamondscout.log`)에 PDF 리포트 생성 시점마다 다음 경고가 반복됐다:
```
findfont: Failed to find font weight bold, now using 400.
/Users/tina/Project/DiamondScout_AI/app.py:1020: UserWarning: Glyph 243 (\N{LATIN SMALL LETTER O WITH ACUTE}) missing from font(s) AppleGothic.
  pdf.savefig(fig)
```
경고 수준이라 앱이 죽지는 않지만, 실제로는 `ó` 같은 글자가 PDF에서 빈 칸으로 통째로 사라진다 — 스페인어권 등 해외 선수 이름이 섞인 매치업에서 리포트 정확성 문제로 이어진다.

### 재현 조건
- 환경: matplotlib 3.11.0, `plt.rcParams["font.family"] = "AppleGothic"` (`app.py:39`, PDF·히트맵 공용 한글 폰트 설정)
- 재현 절차: PDF 리포트에 `í/ó/ñ/á` 등 라틴 악센트 문자가 포함된 텍스트를 그리면 항상 발생
- 재현율: 항상 (해당 글리프가 포함된 텍스트가 있을 때)

### 원인
- 표면: `AppleGothic` 폰트에 라틴 악센트 글리프가 없어 matplotlib이 해당 문자를 그리지 못하고 건너뜀
- 근본(확인됨): 처음엔 "AppleGothic이 오래된 폰트라 그렇다"고 가정하고 macOS 최신 한글 폰트인 `Apple SD Gothic Neo`로 교체를 시도했으나, 직접 스크립트로 두 폰트 모두 `Glyph 225/243/244 missing` 경고가 동일하게 발생하는 것을 확인 — 한글 전용으로 구성된 CJK 폰트는 애초에 라틴 악센트 글리프 자체를 포함하지 않는다는 게 근본 원인이었다. 단일 폰트를 아무리 바꿔도 해결되지 않는 문제였다.
- 확인 방법: matplotlib으로 `한글 González 테스트 óôö` 문자열을 각 폰트 설정으로 실제 렌더링해보고 `warnings.catch_warnings()`로 `missing from font` 경고 유무를 직접 캡처해 비교했다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| `font.family`를 `AppleGothic` → `Apple SD Gothic Neo`로 교체 | 동일한 `Glyph 225/243/244 missing` 경고 발생 | 두 폰트 다 한글 전용 글리프셋이라 라틴 악센트 문자를 애초에 포함하지 않음 — 폰트를 바꾸는 방향 자체가 틀린 가설이었음 |

### 해결
matplotlib 3.6+의 폰트 폴백 리스트 기능을 사용해 `font.family`를 단일 문자열이 아니라 리스트로 지정, 글리프가 없을 때 다음 폰트로 자동 대체하도록 했다:
```python
# 수정 전
plt.rcParams["font.family"] = "AppleGothic"
# 수정 후
plt.rcParams["font.family"] = ["AppleGothic", "Arial Unicode MS"]
```
한글은 `AppleGothic`이 그대로 담당하고, 라틴 악센트 문자만 `Arial Unicode MS`로 자동 폴백된다.

### 검증
동일한 `한글 González 테스트 óôö` 문자열로 재테스트 — 수정 전엔 `missing from font` 경고 3건(á/ó/ô), 수정 후엔 0건. `warnings.catch_warnings()`로 캡처한 경고 리스트가 빈 배열임을 확인.

### 추후 관리
- 재발 방지: 없음(근본 원인 제거)
- 모니터링: 없음
- 남은 리스크: `findfont: Failed to find font weight bold` 경고는 이번 수정 범위 밖 — 폴백 리스트의 폰트들이 bold 웨이트가 없어 굵게 표시돼야 할 텍스트가 일반 굵기로 렌더링된다(가독성엔 영향 적어 후순위로 남김).
- 후속 작업: bold 웨이트 폴백까지 해결하려면 굵은 글꼴을 가진 폰트를 폴백 리스트에 추가로 넣는 방안을 검토

### 배운 점
경고 메시지가 "폰트가 오래돼서 그렇다"는 첫 인상을 줘도, 실제로는 "그 카테고리의 폰트 전체가 해당 글리프를 포함하지 않는다"는 더 근본적인 문제일 수 있다. 폰트 A→B 교체로 안 풀리면 "같은 종류의 폰트끼리 비교"가 아니라 "폰트 폴백 체인"으로 접근을 바꿔야 한다는 걸 실제 검증(경고 캡처 스크립트)으로 확인하고 나서야 방향을 틀었다.

### 참고
- matplotlib 폰트 폴백(font fallback) — 3.6부터 `font.family`에 리스트를 지정하면 글리프 단위로 자동 대체

---

## TS-004 · Instant Scout Q&A 채팅 버블 배경색 CSS가 안 먹힘 — 정적 CSS 파일 기준 클래스 가정이 실제 렌더링 DOM과 다름

| | |
|---|---|
| 날짜 | 2026-08-05 |
| 영역 | FE |
| 심각도 | Low |
| 상태 | 해결됨 |
| 소요 시간 | 대화 내 재조사 1회 (수 차례 도구 호출) |

### 증상
Instant Scout Q&A 채팅을 메신저 스타일 버블 UI로 재디자인하면서, 사용자 말풍선에 네이비 배경색을 주는 CSS를 넣었는데 브라우저에서 전혀 반영되지 않았다 — 스크린샷 상 작은 복숭아색(기본 Gradio 색상)의, 잘린 것처럼 보이는 알약 모양만 나왔다.

### 재현 조건
- 환경: Gradio 6.19.0 `gr.Chatbot`, `elem_classes=["ds-chatbot"]`
- 재현 절차: `.ds-chatbot .bubble.user-row { background: navy; }` 형태의 CSS를 `CUSTOM_CSS`에 추가 후 STEP4 Q&A 화면에서 질문 전송
- 재현율: 항상 (해당 셀렉터 기준)

### 원인
- 표면: `.bubble.user-row`에 건 배경색 규칙이 실제 화면에 아무 효과가 없음
- 근본: 셀렉터를 `venv/lib/python3.13/site-packages/gradio/templates/frontend/assets/*.css`를 `grep`한 결과만으로 추정해 `.bubble.user-row`/`.bubble.bot-row`로 잡았는데, 실제 라이브 DOM에서는 배경색이 칠해지는 요소가 그 두 클래스의 조합이 아니라 중첩된 하위 `<div class="user message">` / `<div class="bot message">` 였다. 정적 CSS 파일 검색만으로는 컴파일된 프론트엔드가 런타임에 실제로 어떤 클래스 조합을 DOM에 그리는지까지는 확정할 수 없었다.
- 확인 방법: `mcp__claude-in-chrome__javascript_tool`로 채팅 영역 하위 요소들을 순회하며 각 노드의 `className`과 `getComputedStyle().backgroundColor`를 dump해, 실제로 배경이 칠해지는 노드가 `.message.user`/`.message.bot`임을 특정했다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| `.ds-chatbot .bubble.user-row` / `.bubble.bot-row`에 배경·radius 지정 | 스타일 미적용 | 실제 배경이 칠해지는 요소가 이 클래스 조합이 아니었음 (정적 CSS grep으로 추정한 클래스와 런타임 DOM 클래스가 달랐음) |

### 해결
셀렉터를 실제 DOM에서 확인된 `.message.user` / `.message.bot`로 교체하고, 봇 버블이 컨테이너 거의 전체 폭(1058px)에 4px/10px 정도의 최소 패딩으로 렌더링되어 말풍선이 아니라 그냥 텍스트처럼 보이는 문제도 같이 발견해 `max-width: 82%`, `padding: 10px 14px`를 추가했다.
```css
.ds-chatbot .message.user { background: #1b2a4a; color: #fff; border-radius: 16px; max-width: 82%; padding: 10px 14px; }
.ds-chatbot .message.bot  { background: #fff; border: 1px solid #e2e2e2; border-radius: 16px; max-width: 82%; padding: 10px 14px; }
```

### 검증
브라우저에서 STEP4 Q&A로 질문을 보내고 스크린샷 확인 — 사용자 메시지는 우측 정렬 네이비 버블, 봇 응답은 좌측 정렬 흰색 테두리 버블로 정상 렌더링됨을 확인.

### 추후 관리
- 재발 방지: Gradio 내부 컴포넌트를 CSS로 커스터마이징할 때는 정적 CSS 파일 `grep` 결과를 최종 근거로 삼지 말고, 반드시 라이브 DOM(`getComputedStyle`/`className` dump)으로 실제 렌더링된 클래스를 먼저 확인하기로 함
- 모니터링: 없음
- 남은 리스크: Gradio 버전이 올라가면 `.message.user`/`.message.bot` 클래스명이 다시 바뀔 수 있음 — 비공개 구현 세부사항이라 버전 간 안정성 보장 없음
- 후속 작업: 없음

### 배운 점
컴파일된 프론트엔드 프레임워크(Gradio/Svelte)를 CSS로 커스터마이징할 때, 소스 CSS 파일을 정적으로 검색해서 얻은 클래스 이름은 "그 프레임워크가 쓰는 클래스 후보"일 뿐 "지금 이 컴포넌트가 실제로 그리는 DOM 구조"라는 보장이 없다. 확신이 안 서면 라이브 DOM 검사가 항상 더 빠르고 정확하다.

### 참고
- 없음

---

## TS-003 · STEP4 "분석 실행" 버튼이 새로고침 직후 첫 방문에서 100% 사라짐 — Gradio 컴포넌트의 "첫 visible= 전환" 렌더링 누락

| | |
|---|---|
| 날짜 | 2026-08-05 |
| 영역 | FE |
| 심각도 | High |
| 상태 | 해결됨 |
| 소요 시간 | 정확히 측정 안 함 — 같은 대화 안에서 두 차례 재조사(1차 수정 후 오판, 사용자 재보고로 재조사) |

### 증상
STEP1→STEP4로 마법사를 진행하면 STEP4에서 "분석 실행" 버튼이 안 보이고, 근처의 "다시 분석"(리셋) 버튼만 보였다. 사용자가 "분석 버튼 어디갔니 STEP4에서 분석버튼 없어지고 다시분석 이런게 뜨는데"라고 보고.

### 재현 조건
- 환경: Gradio 6.19.0, `p_analyze_btn`/`b_analyze_btn`은 Python에서 `visible=False`로 선언되고, STEP4 진입 시 `_analyze_btn_update()`가 `gr.Button(visible=True)`를 반환하는 구조
- 재현 절차: 페이지를 새로고침한 직후, STEP1 → "다음" ×3 → STEP4 도달
- 재현율: 새로고침 후 첫 진입 시 100%. 같은 세션에서 STEP4를 두 번째 이후로 재방문하면 항상 정상

### 원인
- 표면: "분석 실행" 버튼의 `visible` 값이 STEP4 진입 이벤트에서 `True`로 바뀌었는데도 화면(`display`)이 갱신되지 않음
- 근본(확인된 범위): 컴포넌트가 Python 쪽 정적 초기값(`visible=False`)에서 한 번도 실제 이벤트를 거치지 않은 상태로 있다가, 그 값이 처음으로 바뀌는 "첫 번째 live 전환"에서만 렌더링이 누락된다. 같은 컴포넌트의 두 번째 이후 전환은 예외 없이 정상이었다. Gradio/Svelte 내부의 정확한 메커니즘(왜 첫 전환만 실패하는지)까지는 소스 레벨로 파고들지 않았으므로 "확인된 것"은 재현 패턴이고, 내부 동작 원리 자체는 추정으로 남긴다.
- 확인 방법: `mcp__claude-in-chrome__javascript_tool`로 매번 새 페이지 로드부터 시작해 "시작하기" → "다음" ×3을 프로그래밍적으로 클릭한 뒤 `getComputedStyle(button).display`를 측정하는 결정론적 스크립트를 작성. 700ms~2s 등 지연 시간을 바꿔가며(레이스 컨디션 가설 배제), 총 여러 차례 반복해 "새로고침 후 첫 전환은 항상 실패, 두 번째 전환부터는 항상 성공"이라는 패턴을 확정했다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| "다음"/"분석 실행" 두 버튼을 같은 이벤트 출력에서 동시에 `visible=` 토글 (`_next_btn_update` 추가) | 브라우저 수동 테스트 일부에서는 동작하는 것처럼 보였으나 실제로는 여전히 실패 | 한 이벤트에서 여러 컴포넌트의 `visible=`을 동시에 토글하면 두 번째 전환부터 간헐적으로 갱신이 누락되는 기존에 알려진 Gradio 문제(카드 전환에 `gr.Tabs(selected=)`를 쓰게 된 이전 세션의 원인과 동일 계열)와 겹쳐, 증상을 오히려 더 불안정하게 만듦 |
| 위 수정 후 "완료"로 보고 | 사용자가 실사용에서 동일 증상 재보고 | 브라우저 자동화에서 발생한 실패를 "stale element reference(참조가 오래돼 갱신 안 됨)" 탓으로 성급히 결론짓고, 실제 앱 버그 가능성을 배제한 채 검증을 끝냄 — 재현 스크립트를 결정론적으로 다시 만들고 나서야 오판이었음을 확인 |

### 해결
두 부분으로 나눠 해결:
1. "다음" 버튼: Python 쪽 `visible=` 토글을 완전히 제거. 대신 "분석 실행" 버튼이 보일 때 CSS 형제 선택자로 "다음" 버튼을 숨긴다 — 애초에 한 이벤트에서 두 컴포넌트를 동시에 토글하는 상황 자체를 없앰.
   ```css
   .ds-btn-analyze:not(.hidden) ~ .ds-btn-next { display: none !important; }
   ```
2. "분석 실행" 버튼(priming 패턴): 초기값을 `visible=False` 대신 `visible=True`로 선언(이 버튼은 `main_tabs`라는 이미 `visible=False`인 조상 안에 있어 사용자에게 깜빡임 없음). 그 대신 `demo.load()`에서 실제 이벤트로 한 번 `visible=False`로 되돌린다. 이렇게 하면 사용자가 실제로 STEP4에 도달해 마주치는 `False→True` 전환은 항상 "두 번째 live 전환"이 되어 안정적으로 렌더링된다.
   ```python
   p_analyze_btn = gr.Button("분석 실행", variant="primary", elem_classes=["ds-btn-analyze"], visible=True)
   ...
   demo.load(
       fn=lambda: (gr.Button(visible=False), gr.Button(visible=False)),
       outputs=[p_analyze_btn, b_analyze_btn],
   )
   ```

### 검증
새로고침마다 새 페이지 로드부터 시작하는 결정론적 JS 테스트를 반복 실행(지연 시간을 700ms/300ms 등으로 바꿔가며, 투수 모드 3회 + 타자 모드 1회 총 4회). 매번 STEP4에서 `getComputedStyle()`로 `analyzeDisplay: "flex"`, `nextDisplay: "none"` 확인 — 수정 전엔 100% 재현되던 실패가 수정 후 4/4 전부 통과. 이후 대화(PDF 다운로드 버튼 UI 개선)에서도 같은 패턴을 신규 컴포넌트(`p_pdf_file_output`)에 선제 적용해 추가 검증했다.

### 추후 관리
- 재발 방지: 페이지 로드 시점엔 숨겨져 있다가 나중에 사용자 액션으로 나타나야 하는 컴포넌트를 새로 추가할 때는, 기본값으로 이 priming 패턴(초기값 `visible=True` + `demo.load()`에서 실제 이벤트로 `False` 전환)을 먼저 검토하기로 함.
- 모니터링: 없음
- 남은 리스크: Gradio 버전을 올릴 때 이 버그(및 회피용 priming 패턴)가 여전히 필요한지 재검증 필요 — 프레임워크가 고치면 이 우회 코드는 불필요한 복잡도로 남는다.
- 후속 작업: 없음

### 배운 점
자동화 테스트의 실패를 "테스트 도구 자체의 아티팩트"로 성급히 결론짓지 않는다 — 사용자가 실사용에서 같은 증상을 다시 보고하면 그 가설은 즉시 폐기하고 처음부터 재조사해야 한다. 이번에는 좌표/참조(ref) 기반 클릭 대신 텍스트 매칭 클릭 + `getComputedStyle()` 검증으로 만든 결정론적 재현 스크립트가, 겉보기엔 "간헐적"으로 보이던 버그를 "새로고침 후 첫 전환은 항상 실패"라는 명확한 패턴으로 확정하는 데 결정적이었다.

### 참고
- 없음 (Gradio/Svelte 내부 렌더링 문제, 공식 이슈 트래커까지는 확인하지 않음)

---

## TS-002 · 마운드 장식용 `position:relative`가 절대배치 베이스 3개의 기준 조상을 바꿔 한 점에 뭉쳐 보임

| | |
|---|---|
| 날짜 | 2026-08-04 |
| 영역 | FE |
| 심각도 | Medium |
| 상태 | 해결됨 |
| 소요 시간 | 약 15분 |

### 증상
TS-001을 고친 직후, 다이아몬드 중앙에 마운드(투수판) 장식 원을 추가하자 2루·3루·1루 베이스 마커 3개가 전부 화면 위쪽 한 지점에 겹쳐 보였다. 각 마커는 `top: 12.1% / 50% / 87.9%`로 서로 다른 위치를 지정했는데도 시각적으로 완전히 같은 자리에 있었다.

### 재현 조건
- 환경: Gradio 6.19.0, `.ds-diamond`(position:relative, 320×320px) > `.form`(Gradio 자동 생성 wrapper) > `.ds-base-card`(체크박스 3개, position:absolute) 구조
- 재현 절차:
  1. 마운드 pseudo-element를 다이아몬드 정중앙에 그리려고 `.ds-diamond .form::before`를 추가
  2. `::before`가 올바르게 위치잡도록 `.ds-diamond .form { position: relative !important; }`를 같이 추가
  3. STEP 3 · 베이스 & 스코어 화면 진입
- 재현율: 항상

### 원인
- 표면: `top` 값이 서로 다른 세 베이스 마커가 브라우저에서 동일한 좌표에 렌더링됨
- 근본: `position:absolute` 요소의 `top/left` 퍼센트는 가장 가까운 positioned 조상(`position`이 static이 아닌 조상)을 기준으로 계산된다. 원래는 `.ds-base-card`의 positioned 조상이 `.ds-diamond`(320px)였는데, 마운드를 위해 `.form`에 `position: relative`를 추가하면서 `.ds-base-card`의 positioned 조상이 `.ds-diamond`에서 `.form` 자신으로 바뀌어버렸다. `.form`은 TS-001과 같은 이유(자식이 전부 absolute라 콘텐츠가 일반 흐름 높이에 기여하지 않음)로 auto-height가 거의 0에 가까워, `top: 50%` 같은 퍼센트 값이 사실상 0에 수렴해 세 마커가 한 점에 뭉쳤다.
- 확인 방법: `mcp__claude-in-chrome__javascript_tool`로 `.ds-diamond`와 세 베이스 카드에 `getBoundingClientRect()`를 호출해 실측. `b2/b3/b1`의 `top`이 245.44px로 셋 다 정확히 동일하고, `.ds-diamond`의 실제 top(278.24px)과도 안 맞는 것을 확인해 "positioned 조상이 바뀌었다"는 가설을 세우고 검증했다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| (없음) | — | `getBoundingClientRect()` 실측값 하나로 원인이 바로 드러나 다른 가설을 시도할 필요가 없었다 |

### 해결
`app.py`의 CUSTOM_CSS에서 `.ds-diamond .form { position: relative !important; }` 한 줄만 제거(overflow/height visible 처리는 유지). `.form`이 다시 `position:static`으로 돌아가면, 마운드 pseudo-element의 절대배치는 자동으로 그 다음 positioned 조상인 `.ds-diamond`를 기준으로 잡히므로 마운드 위치는 별도 조치 없이 그대로 유지된다.

```css
/* 수정 전 */
.ds-diamond .form { overflow: visible !important; height: auto !important; position: relative !important; }
/* 수정 후 */
.ds-diamond .form { overflow: visible !important; height: auto !important; }
```

### 검증
`getBoundingClientRect()`로 재측정 → `.ds-diamond`(top 538px, height 320px) 기준으로 `b3`/`b1`의 top이 664px로 서로 일치하고, 다이아몬드 수직 중앙(538+160=698)과 카드 중심(664+34=698)이 정확히 맞아떨어짐을 확인. `b2`는 489px로 다이아몬드 위쪽에 분리되어 있음도 함께 확인. 브라우저 스크린샷으로 시각 확인 병행.

### 추후 관리
- 재발 방지: 없음(일회성 CSS 수정). 같은 컨테이너 안에 이미 절대배치로 좌표를 맞춘 요소가 있을 때, 장식용 pseudo-element 하나를 위해 중간 wrapper의 `position`을 바꾸는 CSS는 항상 "이 변경이 기존 절대배치 요소들의 기준점도 함께 바꾸는가"를 먼저 점검하기로 함.
- 모니터링: 없음
- 남은 리스크: 없음(근본 원인 제거로 해결, 우회 아님)
- 후속 작업: 없음

### 배운 점
절대배치 요소의 `top/left` %는 "가장 가까운 positioned 조상"을 기준으로 계산된다는 CSS 기본 규칙을, 장식 요소 하나를 추가하며 무심코 잊었던 게 회귀의 원인이었다. 같은 컨테이너를 공유하는 다른 절대배치 요소가 있다면, `position` 값을 바꾸는 CSS 한 줄이 그 요소들의 기준 좌표계 전체를 바꿀 수 있다는 걸 항상 의심해야 한다.

### 참고
- MDN, Containing block (positioned 조상이 % 기준이 되는 규칙) — <https://developer.mozilla.org/en-US/docs/Web/CSS/Containing_block>

---

## TS-001 · 절대배치 자식만 있는 Gradio `.form` wrapper의 auto-height 붕괴로 베이스 마커 하단이 잘림

| | |
|---|---|
| 날짜 | 2026-08-04 |
| 영역 | FE |
| 심각도 | Medium |
| 상태 | 해결됨 |
| 소요 시간 | 약 20분 |

### 증상
야구 다이아몬드 모양으로 재배치한 주자 상황 UI(1루/2루/3루 체크박스를 `position:absolute`로 각 루 위치에 배치)에서, 세 베이스 아이콘 전부 아래쪽이 잘려 오각형처럼 보였다. 사용자가 스크린샷으로 "베이스 하단 다 잘려있잖아"라고 보고.

```
(사용자 제공 스크린샷 — 다이아몬드 모양 베이스의 하단 절반이 잘려 오각형처럼 보임)
```

### 재현 조건
- 환경: Gradio 6.19.0, 체크박스 3개(`elem_classes=["ds-base-card", ...]`)를 `gr.Column(elem_classes=["ds-diamond"])` 안에 넣고 CSS로 `position:absolute` 배치
- 재현 절차: STEP 3 · 베이스 & 스코어 화면 진입 → 베이스 마커 렌더링
- 재현율: 항상

### 원인
- 표면: 흰색 다이아몬드 모양 베이스 아이콘의 아래쪽 절반가량이 잘려서 보임
- 근본: Gradio가 체크박스 그룹을 감싸려고 자동 생성하는 `.form` div가 `.ds-diamond`와 `.ds-base-card` 사이에 끼어 있는데, 그 자식(`.ds-base-card`)이 전부 `position:absolute`라 일반 흐름(normal flow) 높이에 기여하지 않는다. 그 결과 `.form`의 auto-height가 거의 0(`height: 2px`)으로 붕괴하고, `.form`의 기본 `overflow: auto hidden` 때문에 2px를 넘는 모든 내용이 잘렸다.
- 확인 방법: `mcp__claude-in-chrome__javascript_tool`로 `.ds-base-2b`부터 부모 체인을 타고 올라가며 `getComputedStyle()`을 dump. `.form.svelte-d5xbca` 요소가 `overflow: "auto hidden", height: "2px"`로 나오는 것을 확인해 클리핑 지점을 특정했다.

### 시도했지만 안 된 것
| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| `.ds-diamond`/`.ds-diamond-wrap`에 `overflow: visible !important` 적용 | 여전히 잘림 | 실제 클리핑 지점이 이 두 요소가 아니라 그 사이에 낀, 내가 만들지 않은 Gradio 자동 생성 `.form` wrapper였음 (DOM 체인을 끝까지 dump한 뒤에야 발견) |

### 해결
`app.py`의 CUSTOM_CSS에 다음 규칙 추가:

```css
.ds-diamond .form { overflow: visible !important; height: auto !important; }
```

### 검증
서버 재시작 후 브라우저에서 STEP 3 화면을 재확인. 베이스 3개의 다이아몬드 모양이 잘리지 않고 온전히 렌더링되는 것을 스크린샷으로 확인.

### 추후 관리
- 재발 방지: 없음(일회성 CSS 수정). 이후 절대배치 자식을 쓰는 새 컴포넌트를 추가할 때는 같은 `.form` 붕괴 패턴을 먼저 의심하기로 함.
- 모니터링: 없음
- 남은 리스크: Gradio 버전이 올라가 `.form` wrapper의 내부 클래스/구조가 바뀌면 이 선택자가 무력화될 수 있음(`.gradio-container` 하위 내부 클래스는 버전 간 안정성이 보장되지 않는 비공개 구현 세부사항).
- 후속 작업: 없음

### 배운 점
체크박스를 자유 배치(`position:absolute`)하는 순간, 그 체크박스들을 감싸는 프레임워크의 자동 wrapper div가 콘텐츠 높이를 정상적으로 계산하지 못하고 붕괴할 수 있다. 최종적으로 스타일링한 자식 요소 자체가 아니라 "내가 만들지 않은 중간 wrapper"를 의심하고 DOM 체인 전체를 훑는 것이 핵심이었다 — 눈에 보이는 증상(베이스가 잘림)과 실제 원인(안 보이는 중간 wrapper의 auto-height 붕괴)이 전혀 직관적으로 이어지지 않았다.

### 참고
- 없음 (Gradio 공식 문서에 `.form` wrapper 내부 구조 명세가 없어, 런타임 DOM 조사로 직접 확인)

---

## TS-011 · README mermaid 다이어그램이 `Syntax error in text`로 안 그려짐 — 점선 화살표 라벨 안의 마침표가 원인

| | |
|---|---|
| 날짜 | 2026-08-19 |
| 영역 | Build / 문서 |
| 심각도 | Medium |
| 상태 | 해결됨 |
| 소요 시간 | 브라우저 검증 4회 (약 20분) |

### 증상

README를 새로 쓰면서 mermaid 다이어그램 3개를 넣었다. 그중 첫 번째 아키텍처
다이어그램만 렌더링에 실패하고 폭탄 아이콘과 함께 아래 메시지만 나온다.

```
Syntax error in text
mermaid version 11.16.1
```

어느 줄이 문제인지, 무엇이 잘못됐는지는 알려주지 않는다. 나머지 두 개
(`flowchart TB`, `xychart-beta`)는 같은 페이지에서 정상 렌더링된다.

문제가 된 코드는 이랬다.

```
    OUT -.로그. 실패해도 무시.-> DB[("MariaDB")]
```

### 재현 조건

- mermaid 11.x (GitHub README, mermaid.live, CDN 로컬 렌더 전부 동일)
- `flowchart` 안에서 점선 화살표 `-.텍스트.->` 를 쓰고, 그 텍스트 안에 마침표(`.`)를 포함시킬 때
- 100% 재현

### 원인

- 표면: 다이어그램 전체가 문법 오류로 판정되어 아무것도 안 그려짐
- 근본: 점선 화살표의 문법이 `-.라벨.->` 라서 라벨의 시작과 끝을 마침표로 구분한다.
  라벨 안에 마침표를 또 넣으면 파서가 그 지점을 화살표 종료로 읽고, 남은
  ` 실패해도 무시.->` 를 해석하지 못해 전체를 오류로 처리한다.
- 확인 방법: 라벨의 마침표만 지우고 나머지는 그대로 둔 채 다시 렌더링해서
  통과하는 것을 확인했다. 이모지·`<br/>`·한글·`style` 지시문은 전부 그대로 뒀는데
  통과했으므로 그것들은 원인이 아니다.

### 시도했지만 안 된 것

| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| mermaid.live 에디터에 pako URL로 올려 확인 | 검증 자체가 실패 | mermaid.live는 해시(`#pako:...`)로 코드를 받는데, 같은 탭에서 해시만 바꾸면 브라우저가 새 요청으로 보지 않아 이전 다이어그램이 그대로 남는다. 오류 없이 "정상"으로 보여서 한동안 문제를 못 찾았다 |
| 첫 시도에서 `subgraph` + `direction TB`로 4단 구성 | 문법은 통과하지만 가로로 심하게 퍼짐 | subgraph끼리 연결선(`IN --> PRED`)이 있으면 subgraph 내부의 `direction` 지시가 무시된다. README 폭 안에 안 들어가서 세로형으로 다시 짬 |

### 해결

라벨에서 마침표를 빼고 괄호로 바꿨다.

```
    OUT -. 로그 (실패해도 무시) .-> DB[("MariaDB")]
```

검증 방법도 바꿨다. mermaid.live 대신 CDN에서 mermaid를 불러오는 로컬 HTML을
만들고 `python3 -m http.server`로 띄워서 확인했다. 다이어그램 세 개를 한 페이지에
나란히 렌더링하므로 어느 것이 깨졌는지 한눈에 보이고, 해시 캐싱 문제도 없다.

```python
# 검증용 페이지 생성 (요지)
parts = [f'<pre class="mermaid">{html.escape(code)}</pre>' for code in blocks]
# <script type="module">에서 mermaid@11 import 후 initialize({startOnLoad:true})
```

### 검증

- 로컬 렌더 페이지에서 다이어그램 3개 모두 정상 렌더링 확인 (스크린샷)
- README 전체를 `github-markdown-css` + `marked`로 프리뷰해서 이미지 10개,
  표, 배지, 접이식 블록까지 깨진 곳이 없음을 확인

### 추후 관리

- 재발 방지: mermaid 블록을 새로 넣거나 고칠 때는 커밋 전에 로컬 렌더 페이지로
  한 번 그려본다. GitHub에 푸시한 뒤에야 깨진 걸 발견하면 되돌리기가 번거롭다.
- 모니터링: 없음
- 남은 리스크: `xychart-beta`는 이름 그대로 베타라 mermaid 버전이 오르면 문법이
  바뀔 수 있다. GitHub가 쓰는 mermaid 버전은 고지 없이 올라간다.
- 후속 작업: 없음

### 배운 점

에러 메시지가 `Syntax error in text` 한 줄뿐이고 줄 번호도 안 주는 도구에서는,
"뭐가 틀렸을까"를 추측하는 것보다 "정상인 것과 뭐가 다른가"를 좁히는 게 빠르다.
같은 페이지에서 다른 다이어그램 두 개가 멀쩡했던 게 결정적인 단서였다.

검증 도구 자체가 거짓말을 할 수 있다는 것도 배웠다. mermaid.live가 이전 결과를
계속 보여주는 바람에, 이미 고친 코드를 두고 "아직도 안 고쳐졌다"고 잘못 판단할
뻔했다. 검증 환경이 진짜로 새 입력을 받았는지부터 확인해야 한다.

### 참고

- mermaid 점선 링크 문법: `A -.text.-> B` (라벨 구분자가 마침표)

---

## TS-012 · 전력분석 에이전트가 매번 기본 리포트로 바뀜 — Groq 무료 한도가 두 종류였음

| | |
|---|---|
| 날짜 | 2026-12-17 |
| 영역 | BE / 외부 API |
| 심각도 | High |
| 상태 | 우회 적용 |
| 소요 시간 | 기록 안 함 |

### 증상

도구 고르기 시험에서는 잘 되던 모델이, 실제 투수 기록으로 리포트를 만들면 매번 AI 없는 기본 리포트로 바뀌었다.
오류 화면은 없고 리포트도 나와서 겉으로는 정상처럼 보였다.

이걸 고친 뒤 같은 날 다시 기본 리포트로 바뀌기 시작했다. 그때 받은 응답이다.

```
429 retry 864 rate_limit_exceeded requests ... in organization `<REDACTED>` service tier `on_demand`
on requests per day (RPD): Limit 100, Used 100, Requested 1. Please try again in 14m24s.
```

### 재현 조건

- 분당 한도: 근거가 많은 실제 투수로 리포트를 만들면 거의 항상 걸림. 짧은 질문만 보내는 시험에서는 드물게 걸림
- 하루 한도: 같은 모델을 하루 100번 부르고 나면 항상 걸림

### 원인

- 표면: LLM 호출이 HTTP 429로 실패하면 바로 기본 리포트로 바꾸게 되어 있었음
- 근본: 무료 한도가 두 가지였다. 1분에 8,000토큰, 하루에 100회다. 리포트 하나는 여러 번 호출하고 매번 계산 결과를
  같이 보내서 1분 한도를 넘긴다. 개발하면서 반복 실행한 호출이 쌓여 하루 한도도 다 썼다
- 확인 방법: 응답의 상태 코드, `retry-after` 값, 오류 문구를 그대로 찍어서 확인함

### 시도했지만 안 된 것

| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| 429가 나면 기다리지 않고 바로 기본 리포트로 전환 | AI 리포트가 한 번도 안 나옴 | 몇 초만 기다리면 풀리는 한도인데 포기했음 |
| `retry-after`만큼 기다렸다가 다시 호출 | 나오기는 하는데 49초 걸림 | 모델이 답하기 전에 생각하는 데 토큰을 많이 써서 자주 기다림 |

### 해결

- 60초 안에 풀리는 한도면 `retry-after`만큼 기다렸다 다시 부르고, 더 길면 기본 리포트를 보여준다
- 모델의 생각하는 정도를 낮음(`reasoning_effort: low`)으로 바꿨다. 도구 고르기 시험은 그대로 20문제 중 20개였다
- 기본 리포트로 바뀐 이유를 화면에 보여주고 로그에 남긴다

### 검증

- 실제 투수 2명에서 28.3초와 6.0초에 AI 리포트가 나옴
- 하루 한도가 찬 상태에서는 "무료 AI 사용 한도에 걸려 기본 리포트로 보여드립니다"가 나오는지 테스트로 확인. 실제 화면에서는 문구를 바꾼 뒤 다시 보지 않음

### 추후 관리

- 남은 리스크: 하루 100회는 그대로다. 리포트 14개쯤 만들면 그날은 기본 리포트만 나온다. 유료로 바꾸지 않기로 했으므로 받아들인다
- 평가 스크립트는 한도가 차면 멈추고, 다시 실행하면 이어서 하게 만들었다
- 같은 모델을 Q&A와 나눠 쓰지 않는다. 한도가 모델별이라 Q&A는 `openai/gpt-oss-20b`를 쓴다

### 배운 점

실패했을 때 대신 보여줄 화면을 만들어두면 서비스는 안 멈추지만, 이유를 같이 남기지 않으면 고장을 못 알아챈다.
이번에도 리포트가 잘 나와서 문제가 없는 줄 알았다. 무료 한도는 짧은 시험이 아니라 실제 크기의 요청으로 확인해야 한다.

### 참고

- `services/scouting_agent/llm_client.py`, `services/scouting_agent/agent.py`

---

## TS-014 · 구속을 적고 바로 구종을 누르면 첫 탭이 안 먹힘 — 누르는 사이에 화면이 다시 그려져 버튼이 바뀜

| | |
|---|---|
| 날짜 | 2026-12-20 |
| 영역 | FE |
| 심각도 | Medium |
| 상태 | 해결됨 |
| 소요 시간 | 도구 호출 약 8번 |

### 증상

터치 기록 화면에서 접어 둔 칸에 구속(예: 147)을 적고 바로 "슬라이더"를 누르면 결과 버튼으로 넘어가지 않았다.
한 번 더 눌러야 했다. 공 사이 시간이 15~25초라 경기 중에는 꽤 거슬리는 문제다. 마지막 검토자가 코드를 읽고 찾았다.

### 재현 조건

- 구속 칸에 값을 적은 채로 다른 버튼을 처음 누를 때 항상
- 크롬 휴대폰 크기(390x844)에서 DevTools의 실제 클릭으로 확인. 실제 휴대폰은 확인 안 함

### 원인

- 표면: 누른 버튼에 연결된 동작(구종 고르기)이 실행되지 않았다
- 근본: 구속 칸은 `change` 때 화면 전체를 다시 그렸다. 다른 버튼을 누르면 순서가 이렇다.
  누름(mousedown) → 입력 칸에서 포커스가 빠짐 → `change` → 화면을 다시 그려 버튼이 전부 새 것으로 바뀜 → 뗌(mouseup)
  누른 버튼과 뗀 버튼이 서로 달라서 브라우저가 그 버튼에 click을 보내지 않는다
- 확인 방법: DevTools의 실제 입력(fill 후 click)으로 눌렀더니 결과 버튼이 안 나옴(`resultShown: false`), 고친 뒤 같은 순서에서 `true`

### 시도했지만 안 된 것

| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| 페이지 안 스크립트로 `change`를 보낸 뒤 미리 잡아 둔 버튼에 `.click()` | 첫 탭이 잘 먹힘, 재현 안 됨 | 화면에서 빠진 옛 버튼에도 클릭 처리기가 그대로 붙어 있어서, `.click()`을 직접 부르면 동작이 실행됨. 실제 손가락은 누른 버튼과 뗀 버튼이 같아야 click이 생김 |

### 해결

- 구속 칸은 `input` 때 값만 상태에 넣고 화면을 다시 그리지 않는다. 숫자가 잘못됐을 때만 `change`에서 오류 문구를 그린다
- 같이 고침: 다른 경기를 열거나 나갈 때 앞 경기의 구속, "더 보기" 상태를 지운다(`FRESH_RECORD`)

### 검증

- DevTools 실제 입력으로 147 입력 → 슬라이더 한 번 → 결과 버튼 나옴 → 헛스윙, 저장된 공의 구속 147
- 0을 넣으면 "구속은 0보다 큰 숫자여야 합니다"가 나옴
- 새 경기에서 "더 보기"가 접힌 채로 시작함

### 추후 관리

- 남은 리스크: 실제 휴대폰(특히 아이폰 Safari)의 터치 순서는 확인하지 않았다
- 같은 모양: 투수 바꾸기 칸은 아직 다른 버튼을 누르면 적던 이름이 지워진다(리뷰 Minor M-3)

### 배운 점

화면 시험을 스크립트의 `.click()`으로 하면 "누르는 동안 화면이 바뀌는" 문제를 못 잡는다. 입력 칸 바로 다음에 누르는 버튼은
실제 입력 이벤트(DevTools click)로 눌러 봐야 한다. 그리고 입력 중에는 화면 전체를 다시 그리지 않는 게 안전하다.

### 참고

- `recorder/app.js` (`moreOptions`의 구속 칸, `FRESH_RECORD`)

---

## TS-013 · 인쇄 묶음 글자가 안 읽힘 — 다크 모드에서 Gradio 색 변수와 앱 글자색이 충돌

| | |
|---|---|
| 날짜 | 2026-12-20 |
| 영역 | FE / 스타일 |
| 심각도 | Medium |
| 상태 | 해결됨 (인쇄 묶음 안에서만) |
| 소요 시간 | 도구 호출 약 10번 |

### 증상

분석 탭에 붙인 인쇄 묶음에서 "상대 분석용 / 우리 투수 피드백용" 선택 버튼과 받은 파일 이름 줄이
검은 배경에 남색 글자로 나와 거의 안 보였다. 테스트 520개와 코드 리뷰는 모두 통과한 상태였다.
앱을 띄워 직접 눌러 보고서야 알았다.

계산된 스타일을 찍어 보니 이랬다.

```
label: bg rgb(39, 39, 42), color rgb(20, 32, 60)
file row: bg rgb(24, 24, 27), color rgb(20, 32, 60)
<html class="dark">
```

### 재현 조건

- 브라우저(운영체제)가 다크 모드일 때 항상
- 라이트 모드에서는 확인 안 함

### 원인

- 표면: 라디오 라벨과 파일 줄의 배경이 어두운 색이었다
- 근본: Gradio는 다크 모드면 `<html class="dark">`를 붙이고 어두운 색 변수를 쓴다. 앱 스타일(`ui/styles.py`)은
  몇몇 변수와 모든 label 글자색을 밝은 테마 기준(남색 `#14203c`)으로 고정해 두었지만, 라디오 라벨 배경
  (`--checkbox-label-background-fill`)과 파일 표 배경은 고정하지 않았다. 그래서 어두운 배경 위에 남색 글자가 올라갔다
- 확인 방법: `getComputedStyle`로 배경과 글자색을 찍고, `ui/styles.py`에서 고정한 변수 목록과 비교함

### 시도했지만 안 된 것

| 시도 | 결과 | 왜 안 됐는가 |
|---|---|---|
| 받은 파일 칸에 기존 PDF 다운로드 스타일(`ds-pdf-file`)을 그대로 씀 | 파일 이름 줄은 여전히 검정, 용량 표시만 상자로 바뀌어 어색함 | 그 스타일은 링크 모양만 바꾸고 표 줄 배경은 건드리지 않음 |

### 해결

- 인쇄 묶음(`.ar-print`) 안에서만 라디오 라벨 색 변수와 배경, 글자색을 밝게 고정했다
- 받은 파일 칸에 `.ar-print-file` 클래스를 주고 표 줄 배경과 글자색을 고정했다
- 앱 전체 변수는 건드리지 않았다. 기존 투수, 타자 모드 화면을 바꾸지 않기로 했기 때문이다

### 검증

- 다크 모드 크롬에서 앱을 다시 띄워 확인: 파일 줄 배경 `rgb(247, 245, 239)`, 글자 `rgb(20, 32, 60)`
- 선택 버튼은 밝은 칸에 남색 글자로 보이고, 고른 쪽은 빨간 테두리로 구분됨 (스크린샷으로 확인)
- 테스트 520개 통과

### 추후 관리

- 남은 리스크: 투수, 타자 모드의 "이닝 초/말" 라디오도 같은 문제가 있을 수 있다. 탭이 닫혀 있어 확인하지 못했다
- Gradio를 올리면 변수 이름이 바뀔 수 있다 (6.19 기준)

### 배운 점

테스트는 HTML이 맞게 나오는지만 본다. 색이 읽히는지는 화면을 띄워야 안다. 특히 앱이 밝은 테마를 억지로
고정해 둔 경우, 새 Gradio 부품을 붙일 때마다 다크 모드에서 한 번 봐야 한다.

### 참고

- `ui/styles.py` (`.ar-print`, `.ar-print-file`), `ui/agent_report.py`

