"""에이전트가 고를 수 있는 drill 도구 4개의 명세와 입력 검증.

LLM은 도구와 입력값만 고르고, 결과 계산은 코드가 한다. 그래서 LLM이 낸 값은
실행 전에 반드시 validate_tool_call을 통과해야 한다.
"""

from services.scouting_service import PITCH_LABEL_KR

PITCH_CODES = list(PITCH_LABEL_KR)

DRILL_CONDITIONS = {
    "batter_stand": ["L", "R"],
    "count_group": ["first", "ahead", "behind", "even", "two_strikes"],
    "runners": ["on", "empty"],
    "inning_group": ["1-3", "4-6", "7+"],
}
MAX_DRILL_CONDITIONS = 2

_PITCH_HELP = "Pitch code: " + ", ".join(f"{c}={n}" for c, n in PITCH_LABEL_KR.items())


class ToolInputError(ValueError):
    pass


def _function(name: str, description: str, properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "function", "function": {
        "name": name,
        "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required or []},
    }}


DRILL_TOOL_SPECS = [
    _function(
        "drill_down",
        "Break down the pitcher's pitch mix under 1 or 2 game conditions "
        "(batter handedness, count, runners, inning). Pass only the conditions the question mentions; "
        "at most 2. count_group: first=first pitch, ahead=pitcher ahead, behind=pitcher behind, "
        "even=even count, two_strikes=two strikes.",
        {name: {"type": "string", "enum": values} for name, values in DRILL_CONDITIONS.items()},
    ),
    _function(
        "pitch_result",
        "For one specific pitch type, show the whiff rate per swing, the hit rate per pitch and the "
        "extra-base-hit rate per pitch, each compared with the pitcher's other pitch types.",
        {"pitch_type": {"type": "string", "enum": PITCH_CODES, "description": _PITCH_HELP}},
        required=["pitch_type"],
    ),
    _function(
        "sequence_tendency",
        "Show which pitch the pitcher tends to throw next after one specific previous pitch type.",
        {"previous_pitch": {"type": "string", "enum": PITCH_CODES, "description": _PITCH_HELP}},
        required=["previous_pitch"],
    ),
    _function(
        "recent_change",
        "Compare the pitcher's recent games with the rest of the season to see what changed. Takes no input.",
        {},
    ),
]

_ENUMS = {
    "drill_down": DRILL_CONDITIONS,
    "pitch_result": {"pitch_type": PITCH_CODES},
    "sequence_tendency": {"previous_pitch": PITCH_CODES},
    "recent_change": {},
}


def validate_tool_call(name: str, args: dict) -> dict:
    """통과하면 검증된 인자를 돌려주고, 아니면 ToolInputError."""
    if name not in _ENUMS:
        raise ToolInputError(f"알 수 없는 도구: {name}")
    if not isinstance(args, dict):
        raise ToolInputError("인자는 객체여야 함")
    allowed = _ENUMS[name]
    unknown = set(args) - set(allowed)
    if unknown:
        raise ToolInputError(f"허용되지 않은 인자: {sorted(unknown)}")
    for key, value in args.items():
        if value not in allowed[key]:
            raise ToolInputError(f"{key} 값이 올바르지 않음: {value!r}")
    if name == "drill_down" and not 1 <= len(args) <= MAX_DRILL_CONDITIONS:
        raise ToolInputError("drill_down은 조건 1~2개만 받음")
    if name in ("pitch_result", "sequence_tendency") and len(args) != 1:
        raise ToolInputError(f"{name}은 구종 코드 1개가 필요함")
    return dict(args)
