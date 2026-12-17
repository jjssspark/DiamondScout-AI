"""리포트 문장의 숫자를 근거와 맞춰 본다. 하나라도 틀리면 그 리포트는 쓰지 않는다.

오류 메시지는 LLM에게 다시 쓰라고 돌려주므로 짧게 쓰고 문제의 문장을 그대로 넣는다.
"""

import re

from services.scouting_agent.evidence import Evidence
from services.scouting_agent.report import GLANCE, MAX_GLANCE, REFERENCE, SECTIONS, Report, Sentence
from services.scouting_agent.tools import RECENT_DAYS

WHOLE_TOLERANCE = 0.5
DECIMAL_TOLERANCE = 0.05
FLOAT_SLACK = 1e-9

# 세지 않는 숫자: 이닝 범위, 카운트, 이닝, 스트라이크, 볼
IGNORED = re.compile(
    r"\d+\s*[-~]\s*\d+\s*(?:회|카운트)|\d+\s*회(?:\s*이후)?|\d+\s*스트라이크|\d+\s*볼|\d+\s*[-~]\s*\d+")
NUMBER = re.compile(r"(\d+(?:,\d+)*(?:\.\d+)?)\s?(%p|%|km/h|구(?![종속간])|일|번\s?코스)?")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
DECIMAL_COMMA = re.compile(r"\d+,\d+")


def find_number_errors(report: Report) -> list[str]:
    by_id = {e.id: e for e in report.evidence}
    errors = []
    for name, sentences in report.sections.items():
        if name not in SECTIONS:
            errors.append(f'모르는 섹션 이름: "{name}"')
        if name == GLANCE and len(sentences) > MAX_GLANCE:
            errors.append(f"한눈에 보기는 최대 {MAX_GLANCE}문장인데 {len(sentences)}문장임")
        for sentence in sentences:
            errors += _sentence_errors(name, sentence, by_id)
    return errors


def _sentence_errors(section: str, sentence: Sentence, by_id: dict[str, Evidence]) -> list[str]:
    quote = f'"{sentence.text}"'
    if not sentence.evidence_ids:
        return [f"근거가 없는 문장: {quote}"]
    errors, cited = [], []
    for eid in sentence.evidence_ids:
        problem = _evidence_problem(section, by_id.get(eid), eid)
        if problem:
            errors.append(f"{problem}: {quote}")
        else:
            cited.append(by_id[eid])
    return errors + _number_errors(sentence.text, cited)


def _evidence_problem(section: str, e: Evidence | None, eid: str) -> str | None:
    if e is None:
        return f"없는 근거 {eid}"
    if e.level == "excluded":
        return f"표본이 너무 적어 쓸 수 없는 근거 {eid}"
    if e.level == "reference" and section != REFERENCE:
        return f"참고용 근거 {eid}는 '{REFERENCE}'에만 쓸 수 있음"
    if section == GLANCE and e.level != "key":
        return f"핵심이 아닌 근거 {eid}는 '{GLANCE}'에 쓸 수 없음"
    return None


# ---- 숫자 ----

def _number_errors(text: str, cited: list[Evidence]) -> list[str]:
    errors = []
    for raw, unit in NUMBER.findall(IGNORED.sub(" ", text)):
        token = raw + (unit or "")
        if not unit:
            errors.append(f'단위 없는 숫자 {token}: "{text}"')
            continue
        parsed = _parse(raw)
        if parsed is None:
            errors.append(f'읽을 수 없는 숫자 {token}: "{text}"')
        elif not _matches(*parsed, unit, cited):
            errors.append(f'숫자 {token}이(가) 근거와 다름: "{text}"')
    return errors


def _parse(raw: str) -> tuple[float, int] | None:
    """(값, 소수점 아래 자릿수). 1,200은 천 단위, 12,5는 소수점 쉼표로 읽는다."""
    if THOUSANDS.fullmatch(raw):
        raw = raw.replace(",", "")
    elif DECIMAL_COMMA.fullmatch(raw):
        raw = raw.replace(",", ".")
    if not re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return None
    return float(raw), len(raw.partition(".")[2])


def _is_close(value: float, decimals: int, truth: float) -> bool:
    if decimals > 1:
        return False
    tolerance = DECIMAL_TOLERANCE if decimals else WHOLE_TOLERANCE
    return abs(value - truth) <= tolerance + FLOAT_SLACK


def _truths(unit: str, cited: list[Evidence]) -> list[float]:
    if unit == "구":
        return [float(e.n) for e in cited]
    if unit == "km/h":
        return [e.value for e in cited if e.metric == "speed_kmh" and e.value is not None]
    gaps = [abs(e.diff) * 100 for e in cited if e.diff is not None]
    if unit == "%p":
        return gaps
    shares = [x * 100 for e in cited if e.metric != "speed_kmh" for x in (e.value, e.baseline) if x is not None]
    return shares + gaps


def _matches(value: float, decimals: int, unit: str, cited: list[Evidence]) -> bool:
    if unit == "일":
        return value == RECENT_DAYS and any(e.tool == "recent_change" for e in cited)
    if unit.startswith("번"):
        return any(_zone_of(e) == value for e in cited)
    return any(_is_close(value, decimals, truth) for truth in _truths(unit, cited))


def _zone_of(e: Evidence) -> float | None:
    for part in e.condition.split("&"):
        if part.startswith("zone="):
            return float(part[5:])
    return None
