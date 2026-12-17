"""전력분석 에이전트. 기본 분석은 코드가 하고, LLM은 더 볼 것을 고르고 문장을 쓴다.

LLM이 없거나 실패하면(무료 한도 초과 포함) 지금까지 모은 근거로 기본 리포트를 낸다.
"""

import copy
import json
import logging
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from services.scouting_agent.evidence import MIN_N, SOLID_N, Evidence
from services.scouting_agent.llm_client import LLMClient, LLMError, LLMRateLimitError, LLMReply, LLMToolCallError, ToolCall
from services.scouting_agent.pitch_log import PitchLog
from services.scouting_agent.report import (
    GLANCE, MAX_GLANCE, REFERENCE, SCOPE_WORDS, SECTIONS, Report, Sentence, build_basic_report, describe)
from services.scouting_agent.tool_specs import ToolInputError
from services.scouting_agent.tools import ScoutingTools
from services.scouting_agent.verifier import find_number_errors
from services.scouting_service import pitch_label_kr

logger = logging.getLogger(__name__)

MAX_DRILLS = 5
MAX_WRITES = 2  # 처음 한 번 + 다시 쓰기 한 번
TIME_LIMIT_SECONDS = 60
MIN_WAIT_SECONDS = 1
MAX_REFERENCE_FINDINGS = 4
FINDINGS_PER_DRILL = 4  # 무료 한도의 분당 토큰이 적어서 조사 하나에 몇 줄만 보낸다

BAD_CALL = "할 수 없는 조사라 건너뜀"
PITCH_ARGS = {"pitch_result": "pitch_type", "sequence_tendency": "previous_pitch"}

DRILL_PROMPT = (
    "너는 야구 전력분석원이다. 타자가 이 투수를 상대할 준비를 돕는다. "
    "아래는 이미 끝난 분석이다. 타자에게 도움이 될 추가 조사가 있으면 도구를 하나만 불러라. "
    "이미 한 조사는 다시 하지 마라. 한 종류만 되풀이하지 말고 주자, 이닝, 다음 공, 최근 변화도 골고루 봐라. 더 볼 것이 없으면 도구를 부르지 말고 '없음'이라고만 답해라."
)
WRITE_PROMPT = f"""너는 야구 전력분석원이다. 아래 분석 결과만 써서 타자와 코치가 경기 전에 읽을 리포트를 한국어로 써라.

JSON 하나만 답해라:
{{"sections": {{"섹션 이름": [{{"text": "문장", "evidence_ids": ["E1"]}}]}}}}

섹션 이름: {", ".join(SECTIONS)}

규칙
- "{GLANCE}"에는 [핵심] 표시가 있는 결과만 쓰고 1~{MAX_GLANCE}문장으로 쓴다. 같은 습관을 좌타자와 우타자로 뒤집어 두 번 쓰지 않는다.
- [참고] 표시가 있는 결과는 "{REFERENCE}"에만 쓰고, 표본이 작다고 밝힌다.
- "조심할 공"에는 헛스윙 비율이 높은 공과 2스트라이크에 많이 던지는 공을 쓴다.
- 다른 섹션은 각각 4문장 이하로 중요한 것만 쓴다. 쓸 것이 없으면 빈 목록으로 둔다.
- 문장마다 그 결과의 구종 이름과 상황(초구, 2스트라이크, 좌타자 상대 등)을 결과에 적힌 말 그대로 쓴다. 다른 구종이나 상황을 섞지 않는다.
- 숫자는 결과에 있는 것을 그대로 쓴다. 새로 계산하거나 범위, 배수, 글자(절반, 두 배)로 쓰지 않는다.
- 문장마다 그 숫자가 나온 결과의 번호를 evidence_ids에 넣는다. 문장 안에는 번호를 쓰지 않는다.
- 높다와 낮다를 뒤집지 않는다. 이닝은 1~3회처럼 쓴다.
- 비교하는 문장에는 비교 기준 숫자도 쓴다. 예: "좌타자 상대에는 커브 비율이 30%로, 우타자 상대(12%)보다 높습니다."
- 짧고 쉬운 존댓말로 쓰고, 결과 문장의 표현을 되도록 살린다. 결과에 없는 이유나 예상은 쓰지 않는다."""


@dataclass(frozen=True)
class Step:
    message: str
    evidence: list[Evidence]


@dataclass(frozen=True)
class _Drill:
    label: str
    evidence: list[Evidence]
    error: str = ""


class ScoutingAgent:
    def __init__(self, llm: LLMClient | None, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._llm = llm
        self._clock = clock
        self._sleep = sleep

    def run(self, log: PitchLog, pitcher: str) -> Iterator[Step | Report]:
        """진행 상황(Step)을 차례로 내고, 마지막에 항상 Report를 낸다."""
        deadline = self._clock() + TIME_LIMIT_SECONDS if self._llm else 0
        tools = ScoutingTools(log, pitcher)
        total = int((log.df["pitcher"] == pitcher).sum())
        base = tools.run_base()
        yield Step("기본 분석을 마쳤습니다.", base)
        evidence = list(base)
        if self._llm and total >= MIN_N:
            try:
                drills: list[_Drill] = []
                for drill in self._investigate(tools, base, total, deadline):
                    evidence += [e for e in drill.evidence if e not in evidence]
                    drills.append(drill)
                    yield Step(f"추가 조사: {drill.label}", drill.evidence)
                yield Step("리포트를 쓰고 있습니다.", [])
                report = self._write(base, drills, evidence, total, deadline)
                if report:
                    yield report
                    return
                yield Step("AI가 쓴 글이 계산과 맞지 않아 기본 리포트로 보여드립니다.", [])
            except LLMError as exc:
                logger.warning("기본 리포트로 대체: %s", exc)
                reason = "무료 AI 사용 한도에 걸려" if isinstance(exc, LLMRateLimitError) else "AI를 쓸 수 없어"
                yield Step(f"{reason} 기본 리포트로 보여드립니다.", [])
        yield build_basic_report(evidence, total)

    def _chat(self, system: str, user: str, deadline: float, tools: list[dict] | None = None) -> LLMReply:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        while True:
            left = deadline - self._clock()
            if left <= 0:
                raise LLMError("시간 제한을 넘음")
            try:
                return self._llm.chat(messages, tools, timeout=left)
            except LLMRateLimitError as exc:
                # 분당 한도는 몇 초면 풀리지만 하루 한도는 안 풀리므로, 제한 시간 안일 때만 기다린다
                wait = max(exc.retry_after, MIN_WAIT_SECONDS)
                if self._clock() + wait > deadline:
                    raise
                self._sleep(wait)

    def _investigate(self, tools: ScoutingTools, base: list[Evidence], total: int,
                     deadline: float) -> Iterator[_Drill]:
        specs = tools.available_specs()
        thrown = {e.pitch_type for e in base}
        done: dict[str, _Drill] = {}
        calls: list[ToolCall] = []
        used = 0
        while used < MAX_DRILLS:
            try:
                reply = self._chat(DRILL_PROMPT, _findings(base, list(done.values()), total), deadline,
                                   _open_specs(specs, thrown, calls))
            except LLMToolCallError as exc:
                used += 1
                done[f"rejected {used}"] = drill = _Drill(BAD_CALL, [], f"{exc}. 남은 선택지에서 골라라")
                yield drill
                continue
            if not reply.tool_calls:
                return
            for call in reply.tool_calls[:MAX_DRILLS - used]:
                used += 1
                calls.append(call)
                key = json.dumps([call.name, call.args], sort_keys=True, ensure_ascii=False)
                if key not in done:
                    done[key] = _run_drill(tools, call)
                yield done[key]

    def _write(self, base: list[Evidence], drills: list[_Drill], evidence: list[Evidence], total: int,
               deadline: float) -> Report | None:
        findings = prompt = _findings(base, drills, total)
        notice = build_basic_report(evidence, total).notice
        for _ in range(MAX_WRITES):
            text = self._chat(WRITE_PROMPT, prompt, deadline).text
            try:
                report = Report(_parse_sections(text), evidence, "agent", notice)
                errors = find_number_errors(report) + _missing_glance(report)
            except ValueError as exc:
                errors = [str(exc)]
            if not errors:
                return report
            prompt = (f"{findings}\n\n네가 쓴 리포트:\n{text}\n\n틀린 곳:\n- " + "\n- ".join(errors)
                      + "\n\n틀린 곳을 고쳐 JSON 전체를 다시 써라.")
        return None


def _open_specs(specs: list[dict], thrown: set[str], calls: list[ToolCall]) -> list[dict]:
    """아직 안 한 조사만 남긴다. 하지 말라고 말로만 하면 LLM이 같은 조사를 되풀이한다."""
    out = []
    for spec in copy.deepcopy(specs):
        name = spec["function"]["name"]
        props = spec["function"]["parameters"]["properties"]
        used = [c.args for c in calls if c.name == name]
        if name == "recent_change" and used:
            continue
        if name in PITCH_ARGS:
            arg = PITCH_ARGS[name]
            left = [p for p in props[arg]["enum"] if p in thrown and {arg: p} not in used]
            if not left:
                continue
            props[arg]["enum"] = left
        out.append(spec)
    return out


def _run_drill(tools: ScoutingTools, call: ToolCall) -> _Drill:
    try:
        return _Drill(_label(call), tools.run(call.name, call.args))
    except (ToolInputError, TypeError) as exc:  # LLM이 만든 값이라 목록처럼 비교 못 하는 값도 온다
        return _Drill(BAD_CALL, [], str(exc))


def _label(call: ToolCall) -> str:
    if call.name == "recent_change":
        return "최근 달라진 점"
    if call.name == "drill_down":
        words = [SCOPE_WORDS[k][v][0] for k, v in call.args.items() if v in SCOPE_WORDS.get(k, {})]
        return ", ".join(words) + " 구종 비율"
    pitch = pitch_label_kr(next(iter(call.args.values()), ""))
    return f"{pitch} 결과" if call.name == "pitch_result" else f"{pitch} 다음 공"


# ---- LLM에 보내는 글. 계산 결과만 넣고 원본 기록과 투수 이름은 넣지 않는다 ----

def _findings(base: list[Evidence], drills: list[_Drill], total: int) -> str:
    levels = {e.id: e.level for e in base}
    lines = [f"이 투수의 투구 {total}구를 분석한 결과"]
    seen = set()
    for name, sentences in build_basic_report(base, total).sections.items():
        if name == REFERENCE and total >= SOLID_N:
            sentences = sentences[:MAX_REFERENCE_FINDINGS]
        fresh = [s for s in sentences if s.evidence_ids not in seen]
        seen |= {s.evidence_ids for s in fresh}
        if fresh:
            lines.append(f"\n## {name}")
            lines += [_line(s.evidence_ids, levels[s.evidence_ids[0]], s.text) for s in fresh]
    for drill in drills:
        lines.append(f"\n## 추가 조사: {drill.label}")
        # 작은 차이까지 보내면 LLM이 38%와 37%를 특징처럼 쓴다
        picked = sorted((e for e in drill.evidence if e.level in ("key", "reference")),
                        key=lambda e: -abs(e.diff or 0))
        lines += [_line((e.id,), e.level, describe(e)) for e in picked[:FINDINGS_PER_DRILL]]
        if not picked:
            lines.append(f"결과 없음. {drill.error or _why_empty(drill.evidence)}")
    return "\n".join(lines)


def _why_empty(evidence: list[Evidence]) -> str:
    return "뚜렷한 차이 없음" if any(e.level == "normal" for e in evidence) else "공이 부족함"


def _line(ids: tuple[str, ...], level: str, text: str) -> str:
    mark = {"key": " [핵심]", "reference": " [참고]"}.get(level, "")
    return f"{','.join(ids)}{mark} {text}"


# ---- LLM이 쓴 리포트 읽기 ----

def _parse_sections(text: str) -> dict[str, list[Sentence]]:
    start, end = text.find("{"), text.rfind("}")  # 앞뒤에 코드 표시나 설명이 붙어도 읽는다
    try:
        written = json.loads(text[start:end + 1])["sections"]
        sections = {name: [_sentence(item) for item in items] for name, items in written.items()}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError("정해진 JSON 형식이 아님") from exc
    unknown = {name: items for name, items in sections.items() if name not in SECTIONS}
    return {name: sections.get(name, []) for name in SECTIONS} | unknown


def _sentence(item: dict) -> Sentence:
    text, ids = item["text"], item["evidence_ids"]
    if not isinstance(text, str) or not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise TypeError("text는 글자, evidence_ids는 글자 목록이어야 함")
    return Sentence(text, tuple(ids))


def _missing_glance(report: Report) -> list[str]:
    has_key = bool(build_basic_report(report.evidence, MIN_N).sections[GLANCE])
    if has_key and not report.sections[GLANCE]:
        return [f'"{GLANCE}"에 [핵심] 결과를 1문장 이상 써야 함']
    if not any(report.sections.values()):
        return ["쓴 문장이 없음"]
    return []
