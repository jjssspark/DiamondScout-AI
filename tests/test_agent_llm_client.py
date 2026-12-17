import pytest
import requests

from services.scouting_agent.llm_client import LLMClient, LLMError, LLMRateLimitError, LLMReply, LLMToolCallError
from services.scouting_agent.tool_specs import DRILL_TOOL_SPECS, ToolInputError, validate_tool_call


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")

    def json(self):
        return self._payload


OLLAMA_REPLY = {"message": {"role": "assistant", "content": "", "tool_calls": [
    {"function": {"name": "recent_change", "arguments": {}}}]}}
GROQ_REPLY = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
    {"id": "call_1", "type": "function", "function": {"name": "recent_change", "arguments": "{}"}}]}}]}


@pytest.fixture
def fake_post(monkeypatch):
    sent = {}

    def _post(url, json=None, headers=None, timeout=None):
        sent.update(url=url, json=json, headers=headers, timeout=timeout)
        return FakeResponse(GROQ_REPLY if "groq" in url else OLLAMA_REPLY)

    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post", _post)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    return sent


@pytest.fixture
def timeout_post(monkeypatch):
    def _post(*args, **kwargs):
        raise requests.Timeout("slow")

    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post", _post)


def test_rejects_unknown_tool():
    with pytest.raises(ToolInputError):
        validate_tool_call("run_sql", {"q": "select 1"})


def test_rejects_three_conditions():
    with pytest.raises(ToolInputError):
        validate_tool_call("drill_down", {"batter_stand": "L", "count_group": "first", "runners": "on"})


def test_rejects_zero_conditions_and_bad_value():
    with pytest.raises(ToolInputError):
        validate_tool_call("drill_down", {})
    with pytest.raises(ToolInputError):
        validate_tool_call("drill_down", {"batter_stand": "X"})


def test_rejects_unknown_pitch_code_and_extra_args():
    with pytest.raises(ToolInputError):
        validate_tool_call("pitch_result", {"pitch_type": "ZZ"})
    with pytest.raises(ToolInputError):
        validate_tool_call("recent_change", {"x": 1})


def test_accepts_valid_calls():
    assert validate_tool_call("drill_down", {"batter_stand": "L", "runners": "on"}) == {
        "batter_stand": "L", "runners": "on"}
    assert validate_tool_call("sequence_tendency", {"previous_pitch": "SL"}) == {"previous_pitch": "SL"}
    assert validate_tool_call("recent_change", {}) == {}


@pytest.mark.parametrize("backend", ["ollama", "groq"])
def test_parses_tool_call(backend, fake_post):
    reply = LLMClient(backend, "m").chat([{"role": "user", "content": "x"}], DRILL_TOOL_SPECS)
    assert isinstance(reply, LLMReply)
    assert reply.tool_calls[0].name == "recent_change"
    assert reply.tool_calls[0].args == {}
    assert fake_post["json"]["model"] == "m"
    assert fake_post["json"]["tools"] == DRILL_TOOL_SPECS
    assert fake_post["json"].get("temperature", fake_post["json"].get("options", {}).get("temperature")) == 0


def test_groq_bad_argument_json_becomes_llm_error(monkeypatch, fake_post):
    bad = {"choices": [{"message": {"tool_calls": [
        {"id": "c", "function": {"name": "recent_change", "arguments": "{oops"}}]}}]}
    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post",
                        lambda *a, **k: FakeResponse(bad))
    with pytest.raises(LLMError):
        LLMClient("groq", "m").chat([{"role": "user", "content": "x"}])


def test_plain_text_reply_has_no_tool_calls(monkeypatch):
    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post",
                        lambda *a, **k: FakeResponse({"message": {"content": "안녕"}}))
    reply = LLMClient("ollama", "m").chat([{"role": "user", "content": "x"}])
    assert reply.text == "안녕" and reply.tool_calls == []


def test_timeout_becomes_llm_error(timeout_post):
    with pytest.raises(LLMError):
        LLMClient("ollama", "m").chat([{"role": "user", "content": "x"}])


def test_groq_without_key_is_llm_error(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMError):
        LLMClient("groq", "m").chat([{"role": "user", "content": "x"}])


def test_is_correct_requires_exact_tool_and_args():
    import sys
    sys.path.insert(0, "scripts")
    from eval_tool_selection import is_correct
    from services.scouting_agent.llm_client import ToolCall

    call = ToolCall("1", "pitch_result", {"pitch_type": "SL"})
    assert is_correct("pitch_result", {"pitch_type": "SL"}, [call])
    assert not is_correct("pitch_result", {"pitch_type": "CH"}, [call])
    assert not is_correct("", {}, [call])
    assert is_correct("", {}, [])
    assert not is_correct("recent_change", {}, [])


def _spec(name):
    return next(s["function"] for s in DRILL_TOOL_SPECS if s["function"]["name"] == name)


def test_required_fields_match_validation():
    assert _spec("pitch_result")["parameters"]["required"] == ["pitch_type"]
    assert _spec("sequence_tendency")["parameters"]["required"] == ["previous_pitch"]
    assert _spec("drill_down")["parameters"]["required"] == []
    assert _spec("recent_change")["parameters"]["required"] == []


def test_pitch_result_description_names_real_metrics():
    desc = _spec("pitch_result")["description"].lower()
    assert "whiff" in desc and "extra-base" in desc and "strike" not in desc


def test_v2_answer_key_shape_and_validity():
    import json
    from collections import Counter

    from openpyxl import load_workbook

    rows = list(load_workbook("data/eval/tool_selection_questions_v2.xlsx").active.iter_rows(
        min_row=2, values_only=True))
    assert len(rows) == 20 and len({r[0] for r in rows}) == 20
    v1 = {r[0] for r in load_workbook("data/eval/tool_selection_questions.xlsx").active.iter_rows(
        min_row=2, values_only=True)}
    assert not v1 & {r[0] for r in rows}
    assert Counter(r[1] or "" for r in rows) == {
        "drill_down": 8, "pitch_result": 4, "sequence_tendency": 4, "recent_change": 2, "": 2}
    drill_sizes = Counter(len(json.loads(r[2])) for r in rows if r[1] == "drill_down")
    assert drill_sizes == {1: 4, 2: 4}
    for _, tool, args in rows:
        args = json.loads(args)
        if tool:
            assert validate_tool_call(tool, args) == args
        else:
            assert args == {}


def test_groq_key_set_after_import_is_used(monkeypatch, fake_post):
    monkeypatch.setenv("GROQ_API_KEY", "dummy-late-key")
    LLMClient("groq", "m").chat([{"role": "user", "content": "x"}])
    assert fake_post["headers"] == {"Authorization": "Bearer dummy-late-key"}


def test_eval_without_groq_key_writes_no_result_file(monkeypatch, tmp_path):
    import sys
    sys.path.insert(0, "scripts")
    import eval_tool_selection as ev

    out = tmp_path / "result.xlsx"
    monkeypatch.setattr(ev, "RESULT_PATH", out)
    monkeypatch.setattr(ev, "load_dotenv", lambda: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["eval", "--backend", "groq", "--model", "m"])
    asked = []
    monkeypatch.setattr(ev, "run_model", lambda *a, **k: asked.append(1))
    with pytest.raises(SystemExit) as exc:
        ev.main()
    assert not out.exists() and not asked
    assert "GROQ_API_KEY" in str(exc.value)


def test_v2_left_batter_ahead_question_names_pitcher_side():
    from openpyxl import load_workbook

    questions = [r[0] for r in load_workbook("data/eval/tool_selection_questions_v2.xlsx").active.iter_rows(
        min_row=2, values_only=True)]
    assert "좌타자를 상대로 투수가 유리한 카운트일 때는 뭘 던져?" in questions


@pytest.mark.parametrize("header, expected", [("8", 8.0), ("7.66", 7.66)])
def test_rate_limit_carries_wait_seconds(monkeypatch, header, expected):
    resp = FakeResponse({}, 429)
    resp.headers = {"retry-after": header}
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post", lambda *a, **k: resp)
    with pytest.raises(LLMRateLimitError) as exc:
        LLMClient("groq", "m").chat([])
    assert exc.value.retry_after == expected


@pytest.mark.parametrize("headers", [{}, {"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}])
def test_rate_limit_without_wait_seconds_is_plain_error(monkeypatch, headers):
    resp = FakeResponse({}, 429)
    resp.headers = headers
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post", lambda *a, **k: resp)
    with pytest.raises(LLMError) as exc:
        LLMClient("groq", "m").chat([])
    assert not isinstance(exc.value, LLMRateLimitError)


@pytest.mark.parametrize("model, effort", [("openai/gpt-oss-120b", "low"), ("qwen/qwen3.8-27b", None)])
def test_gpt_oss_uses_low_reasoning(fake_post, model, effort):
    LLMClient("groq", model).chat([])
    assert fake_post["json"].get("reasoning_effort") == effort


@pytest.mark.parametrize("payload, error", [
    ({"error": {"code": "tool_use_failed", "message": "did not match schema"}}, LLMToolCallError),
    ({"error": {"code": "context_length_exceeded"}}, LLMError), ([], LLMError)])
def test_groq_rejected_tool_call_is_told_apart(monkeypatch, payload, error):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr("services.scouting_agent.llm_client.requests.post",
                        lambda *a, **k: FakeResponse(payload, 400))
    with pytest.raises(LLMError) as exc:
        LLMClient("groq", "m").chat([])
    assert type(exc.value) is error
