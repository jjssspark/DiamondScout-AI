"""최종 검토에서 나온 문제를 다시 겪지 않게 막는 테스트."""

import pandas as pd
import pytest
import requests

from scripts import eval_scouting_agent as evaluation
from services.scouting_agent import llm_client
from services.scouting_agent.agent import ScoutingAgent
from services.scouting_agent.evidence import Evidence
from services.scouting_agent.llm_client import LLMClient, LLMError, LLMRateLimitError
from services.scouting_agent.pitch_log import PitchLog
from services.scouting_agent.report import SECTIONS, Report, Sentence, build_basic_report
from services.scouting_agent.tools import ScoutingTools
from services.scouting_agent.verifier import find_number_errors

GLANCE, MIX, COUNT, SIDE, CAREFUL, REF = SECTIONS


def ev(id="E1", tool="count_tendency", condition="count_group=two_strikes", pitch="SL", value=0.62, baseline=0.17,
       diff=0.447, level="key", metric="pitch_share"):
    return Evidence(id, tool, condition, metric, pitch, value, 169, baseline, diff, None, None, level)


def errors(text, *evidence, section=GLANCE):
    evidence = evidence or (ev(),)
    return find_number_errors(Report({section: [Sentence(text, tuple(e.id for e in evidence))]}, list(evidence),
                                     "agent", ""))


@pytest.mark.parametrize("text", [
    "2스트라이크에서 슬라이더 비율이 45%입니다.",            # 차이(44.7%p)를 비율로 씀
    "2스트라이크에서 커브 비율이 62%로 높습니다.",           # 다른 구종
    "2스트라이크에서 너클커브와 슬라이더 비율이 62%입니다.",  # 근거에 없는 구종이 끼어 있음
    "초구에는 슬라이더 비율이 62%입니다.",                   # 다른 상황
    "초구와 2스트라이크에서 슬라이더 비율이 62%입니다.",      # 근거에 없는 상황이 끼어 있음
    "슬라이더 비율이 62%입니다.",                            # 상황을 빼먹음
    "2스트라이크에서는 슬라이더 비율이 17%로, 다른 카운트(62%)보다 낮습니다.",  # 값과 기준이 뒤바뀜
    "", "  ",
])
def test_wrong_subject_or_number_is_rejected(text):
    assert errors(text)


@pytest.mark.parametrize("text", [
    "2스트라이크에서는 슬라이더 비율이 62%로, 다른 카운트(17%)보다 높습니다.",
    "2 스트라이크에서 슬라이더를 62% 던져 다른 카운트보다 44.7%p 많습니다.",
])
def test_right_sentence_is_accepted(text):
    assert errors(text) == []


def test_platoon_sentence_may_name_both_sides():
    e = ev(tool="platoon_split", condition="batter_stand=L", pitch="CH", value=0.26, baseline=0.09, diff=0.17)
    assert errors("좌타자 상대에는 체인지업 비율이 26%로, 우타자 상대(9%)보다 높습니다.", e) == []
    assert errors("우타자 상대에는 체인지업 비율이 26%입니다.", e)


def small_log(n):
    rows = [{"game_date": pd.Timestamp("2026-05-01"), "pitcher": "A", "batter_stand": "LR"[i // 2 % 2], "balls": i % 3,
             "strikes": i % 3, "pitch_type": ("FF", "SL", "FF", "CH")[i % 4], "speed_kmh": 140.0 + i % 4,
             "zone": i % 10} for i in range(n)]
    return PitchLog(pd.DataFrame(rows), [], {"speed_kmh", "zone"})


def test_one_start_still_shows_pitch_mix_speed_and_missing_count():
    report = build_basic_report(ScoutingTools(small_log(90), "A").run_base(), 90)
    texts = [s.text for s in report.sections[REF]]
    for name in ("포심 패스트볼", "슬라이더", "체인지업"):
        assert any(t.startswith(f"{name}: 전체의") for t in texts[:3])
    assert any("평균 구속" in t for t in texts[:3])
    assert "10구" in report.notice
    assert find_number_errors(report) == []


def test_reference_does_not_repeat_mirrored_sides():
    report = build_basic_report(ScoutingTools(small_log(90), "A").run_base(), 90)
    levels = {e.id: e for e in report.evidence}
    pitches = [levels[s.evidence_ids[0]].pitch_type for s in report.sections[REF]
               if levels[s.evidence_ids[0]].tool == "platoon_split"]
    assert len(pitches) == len(set(pitches))


def test_call_timeout_never_passes_the_deadline():
    clock = [0.0]
    seen = []

    class Slow:
        def chat(self, messages, tools=None, timeout=None):
            seen.append(timeout)
            clock[0] += timeout
            raise LLMRateLimitError("한도", 1) if len(seen) < 9 else LLMError("끝")

    def sleep(s):
        clock[0] += s

    list(ScoutingAgent(Slow(), clock=lambda: clock[0], sleep=sleep).run(small_log(200), "A"))
    assert clock[0] <= 60 and all(t > 0 for t in seen)


class Resp:
    def __init__(self, status, headers=None):
        self.status_code, self.headers = status, headers or {}


@pytest.mark.parametrize("header", ["-1", "nan", "inf"])
def test_odd_retry_after_is_a_plain_failure(monkeypatch, header):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: Resp(429, {"retry-after": header}))
    with pytest.raises(LLMError) as exc:
        LLMClient("groq", "m").chat([])
    assert not isinstance(exc.value, LLMRateLimitError)


def test_zero_retry_after_still_pauses():
    sleeps = []

    class Busy:
        def chat(self, messages, tools=None, timeout=None):
            raise LLMRateLimitError("한도", 0) if len(sleeps) < 3 else LLMError("끝")

    list(ScoutingAgent(Busy(), clock=lambda: 0.0, sleep=sleeps.append).run(small_log(200), "A"))
    assert sleeps and min(sleeps) >= 1


def test_api_key_never_reaches_the_error_text(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_dummy\n")

    def post(url, headers=None, **kwargs):
        assert headers["Authorization"] == "Bearer gsk_dummy"
        raise requests.exceptions.InvalidHeader(f"bad header {headers['Authorization']}")

    monkeypatch.setattr(llm_client.requests, "post", post)
    with pytest.raises(LLMError) as exc:
        LLMClient("groq", "m").chat([])
    assert "gsk_" not in str(exc.value)


def test_mirrored_platoon_findings_count_once(monkeypatch):
    monkeypatch.setattr(evaluation, "persistence", lambda *a: "KEPT")
    left = ev("E1", "platoon_split", "batter_stand=L", diff=0.2)
    right = ev("E2", "platoon_split", "batter_stand=R", diff=-0.2)
    recent = ev("E3", "recent_change", "period=recent")
    counts = evaluation.count_kept([left, right, recent], None, None)
    assert counts["KEPT"] == 1 and counts["NOT_CHECKED"] == 1


def test_sheet_header_covers_every_row():
    wb = evaluation.Workbook()
    evaluation.write_sheet(wb, "t", [{"a": 1}, {"a": 2, "calls": 7}])
    assert [c.value for c in wb["t"][1]] == ["a", "calls"] and wb["t"]["B3"].value == 7
