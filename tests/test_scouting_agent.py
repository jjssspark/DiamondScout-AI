import json

import pandas as pd
import pytest

from services.scouting_agent.agent import ScoutingAgent, Step
from services.scouting_agent.llm_client import LLMError, LLMRateLimitError, LLMReply, LLMToolCallError, ToolCall
from services.scouting_agent.pitch_log import PitchLog
from services.scouting_agent.report import SECTIONS
from services.scouting_agent.verifier import find_number_errors

NAME = "김투수"
NO_MORE = LLMReply("더 볼 것이 없음")


def report_json(text="2스트라이크에서 슬라이더를 80% 던집니다.", ids=("E6",), section="한눈에 보기"):
    return json.dumps({"sections": {section: [{"text": text, "evidence_ids": list(ids)}]}}, ensure_ascii=False)


GOOD_REPORT = report_json()
WRONG_NUMBER_REPORT = report_json("2스트라이크에서 슬라이더를 95% 던집니다.")


def tool_reply(*names, **args):
    return LLMReply("", [ToolCall(f"c{i}", n, args) for i, n in enumerate(names)])


class FakeLLM:
    """정해둔 응답을 순서대로 돌려주고 받은 메시지를 기록한다."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0
        self.tool_rounds = 0
        self.prompts = []
        self.tools = []

    def chat(self, messages, tools=None, timeout=None):
        self.calls += 1
        self.tool_rounds += bool(tools)
        self.tools.append(tools)
        self.prompts.append("\n".join(m["content"] for m in messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LLMReply(reply) if isinstance(reply, str) else reply

    @property
    def all_text(self):
        return "\n".join(self.prompts)


def make_log(n=200):
    """초구는 포심 80%, 2스트라이크는 슬라이더 80%. E6 = 2스트라이크 슬라이더 비율."""
    rows = []
    for i in range(n):
        for strikes, main, other in ((0, "FF", "SL"), (2, "SL", "FF")):
            rows.append({"game_date": pd.Timestamp("2026-03-01") + pd.Timedelta(days=i % 90), "pitcher": NAME,
                         "batter_stand": "LR"[i % 2], "balls": 0, "strikes": strikes,
                         "pitch_type": other if i % 5 == 0 else main})
    return PitchLog(pd.DataFrame(rows), [], set())


@pytest.fixture
def log():
    return make_log()


def run(llm, log, **kwargs):
    return list(ScoutingAgent(llm, **kwargs).run(log, NAME))


def test_agent_report_uses_llm_sentences(log):
    out = run(FakeLLM([NO_MORE, GOOD_REPORT]), log)
    assert all(isinstance(s, Step) for s in out[:-1])
    assert out[-1].source == "agent"
    assert out[-1].sections["한눈에 보기"][0].text == "2스트라이크에서 슬라이더를 80% 던집니다."
    assert tuple(out[-1].sections) == SECTIONS


def test_stops_after_five_drills(log):
    llm = FakeLLM([tool_reply("recent_change")] * 5 + [GOOD_REPORT])
    run(llm, log)
    assert llm.tool_rounds == 5


def test_several_tools_in_one_reply_count_one_by_one(log):
    llm = FakeLLM([tool_reply(*["recent_change"] * 7), GOOD_REPORT])
    out = run(llm, log)
    assert llm.tool_rounds == 1
    assert len([s for s in out if isinstance(s, Step) and s.message.startswith("추가 조사")]) == 5


def test_same_call_reuses_previous_evidence(log):
    out = run(FakeLLM([tool_reply("recent_change")] * 2 + [NO_MORE, GOOD_REPORT]), log)
    first, second = [s for s in out if isinstance(s, Step) and s.message.startswith("추가 조사")]
    assert first.evidence == second.evidence != []
    ids = [e.id for e in out[-1].evidence]
    assert len(ids) == len(set(ids))


def test_drill_result_reaches_next_prompt_and_report(log):
    llm = FakeLLM([tool_reply("drill_down", batter_stand="L", count_group="two_strikes"), NO_MORE, GOOD_REPORT])
    out = run(llm, log)
    assert "좌타자 상대, 2스트라이크에서는" in llm.prompts[1]
    assert any(e.tool == "drill_down" for e in out[-1].evidence)


@pytest.mark.parametrize("bad", [tool_reply("run_sql"), tool_reply("drill_down", batter_stand="X"),
                                 tool_reply("pitch_result", pitch_type="FF"), tool_reply("drill_down", batter_stand=["L"])])
def test_bad_tool_call_uses_a_turn_and_continues(log, bad):
    assert run(FakeLLM([bad, NO_MORE, GOOD_REPORT]), log)[-1].source == "agent"


def test_rewrites_once_then_falls_back(log):
    llm = FakeLLM([NO_MORE, WRONG_NUMBER_REPORT, WRONG_NUMBER_REPORT])
    assert run(llm, log)[-1].source == "basic"
    assert llm.calls == 3
    assert "95" in llm.prompts[-1] and "95" not in llm.prompts[1]


def test_rewrite_can_succeed(log):
    assert run(FakeLLM([NO_MORE, WRONG_NUMBER_REPORT, GOOD_REPORT]), log)[-1].source == "agent"


@pytest.mark.parametrize("text", [
    "JSON 아님", "[]", "{}", '{"sections": []}', '{"sections": {"한눈에 보기": ["문장"]}}',
    '{"sections": {"한눈에 보기": [{"text": 1, "evidence_ids": ["E6"]}]}}',
    '{"sections": {"한눈에 보기": [{"text": "좋은 공", "evidence_ids": "E6"}]}}',
    report_json(section="구종과 구속"),  # 핵심이 있는데 한눈에 보기가 빈 리포트
])
def test_broken_report_falls_back(log, text):
    report = run(FakeLLM([NO_MORE, text, text]), log)[-1]
    assert report.source == "basic" and report.sections["한눈에 보기"]


def test_code_fence_is_accepted(log):
    assert run(FakeLLM([NO_MORE, f"```json\n{GOOD_REPORT}\n```"]), log)[-1].source == "agent"


@pytest.mark.parametrize("replies", [None, [LLMError("429")], [NO_MORE, LLMError("429")],
                                     [tool_reply("recent_change"), LLMError("시간 초과")]])
def test_llm_failure_still_returns_report(log, replies):
    report = run(FakeLLM(replies) if replies else None, log)[-1]
    assert report.source == "basic"
    assert find_number_errors(report) == []


def test_no_new_call_after_time_limit(log):
    ticks = iter([0, 10, 61, 62, 63])
    llm = FakeLLM([tool_reply("recent_change"), NO_MORE, GOOD_REPORT])
    assert run(llm, log, clock=lambda: next(ticks))[-1].source == "basic"
    assert llm.calls == 1


def test_too_few_pitches_never_calls_llm():
    llm = FakeLLM([])
    report = run(llm, make_log(10))[-1]
    assert llm.calls == 0 and report.source == "basic" and "10구가 더" in report.notice


def test_pitcher_name_is_not_sent(log):
    llm = FakeLLM([tool_reply("recent_change"), tool_reply("run_sql"), NO_MORE, WRONG_NUMBER_REPORT, GOOD_REPORT])
    run(llm, log)
    assert NAME not in llm.all_text


def run_with_waits(llm, log):
    now, waits = [0.0], []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds
    return run(llm, log, clock=lambda: now[0], sleep=sleep)[-1], waits


def test_waits_for_rate_limit_then_continues(log):
    report, waits = run_with_waits(FakeLLM([NO_MORE, LLMRateLimitError("429", 8), GOOD_REPORT]), log)
    assert report.source == "agent" and waits == [8]


def test_does_not_wait_past_time_limit(log):
    report, waits = run_with_waits(FakeLLM([LLMRateLimitError("429", 3600)]), log)
    assert report.source == "basic" and waits == []


def test_repeated_rate_limits_end_at_time_limit(log):
    llm = FakeLLM([LLMRateLimitError("429", 25)] * 10)
    report, waits = run_with_waits(llm, log)
    assert report.source == "basic" and waits == [25, 25]


def test_small_differences_are_not_sent_as_findings(log):
    # 좌우 타자에 따른 차이가 없는 기록이라 최근 변화도 뚜렷하지 않다
    llm = FakeLLM([tool_reply("recent_change"), NO_MORE, GOOD_REPORT])
    drill = run(llm, log)[1]
    assert {e.level for e in drill.evidence} == {"normal"}
    assert "뚜렷한 차이 없음" in llm.prompts[1]
    assert "최근 30일에는" not in llm.prompts[1]


def test_finished_drills_are_removed_from_choices():
    log = make_log()
    rows = log.df.assign(result="볼", at_bat_id=range(len(log.df)), pitch_no=1)
    full = PitchLog(rows, [], {"result", "at_bat_id", "pitch_no"})
    llm = FakeLLM([tool_reply("recent_change"), tool_reply("pitch_result", pitch_type="FF"),
                   tool_reply("pitch_result", pitch_type="SL"), NO_MORE, GOOD_REPORT])
    run(llm, full)

    def choices(i):
        return {s["function"]["name"]: s["function"]["parameters"]["properties"] for s in llm.tools[i]}
    assert "recent_change" in choices(0) and "recent_change" not in choices(1)
    assert choices(0)["pitch_result"]["pitch_type"]["enum"] == ["FF", "SL"]  # 안 던지는 구종은 처음부터 뺀다
    assert choices(2)["pitch_result"]["pitch_type"]["enum"] == ["SL"]
    assert "pitch_result" not in choices(3)
    assert "drill_down" in choices(3)


def test_tool_call_rejected_by_server_uses_a_turn_and_continues(log):
    llm = FakeLLM([LLMToolCallError("선택지에 없음"), tool_reply("recent_change"), NO_MORE, GOOD_REPORT])
    assert run(llm, log)[-1].source == "agent"
    llm = FakeLLM([LLMToolCallError("선택지에 없음")] * 5 + [GOOD_REPORT])
    assert run(llm, log)[-1].source == "agent" and llm.tool_rounds == 5


def test_fallback_reason_is_shown(log):
    out = run(FakeLLM([NO_MORE, WRONG_NUMBER_REPORT, WRONG_NUMBER_REPORT]), log)
    assert "계산과 맞지 않아" in out[-2].message


def test_bad_call_message_is_plain(log):
    out = run(FakeLLM([tool_reply("run_sql"), NO_MORE, GOOD_REPORT]), log)
    assert out[1].message == "추가 조사: 할 수 없는 조사라 건너뜀"


def test_only_a_few_reference_findings_are_sent():
    llm = FakeLLM([NO_MORE, GOOD_REPORT, GOOD_REPORT])
    run(llm, make_log(60))  # 상황마다 60구라 모두 참고용
    assert 0 < llm.prompts[0].count("[참고]") <= 4


@pytest.mark.parametrize("error, message", [(LLMRateLimitError("groq 사용 한도 초과", 864), "무료 AI 사용 한도"),
                                            (LLMError("groq 호출 실패"), "AI를 쓸 수 없어")])
def test_failure_reason_is_shown_and_logged(log, caplog, error, message):
    out = run(FakeLLM([error]), log)
    assert message in out[-2].message
    assert str(error) in caplog.text and NAME not in caplog.text
