"""근거(Evidence)를 코치와 선수가 읽는 한국어 문장으로 옮긴 기본 리포트. LLM 없이 만든다.

문장의 숫자는 모두 근거 값을 반올림해서 쓴다. verifier.find_number_errors가 같은 규칙으로
검사하므로, 여기서 만든 리포트는 항상 통과해야 한다.
"""

from dataclasses import dataclass

from services.scouting_agent.evidence import MIN_N, SOLID_N, Evidence
from services.scouting_agent.tools import RECENT_DAYS
from services.scouting_service import pitch_label_kr

GLANCE, MIX, COUNT, SIDE, CAREFUL, REFERENCE = (
    "한눈에 보기", "구종과 구속", "카운트별 공략", "좌타자 / 우타자", "조심할 공", "참고만 할 내용")
SECTIONS = (GLANCE, MIX, COUNT, SIDE, CAREFUL, REFERENCE)
MAX_GLANCE = 3
MAX_REFERENCE = 10

# 조건 낱말: (명사구, "가장 많이 던지는 공은" 앞 조사, "...비율이" 앞 조사)
SCOPE_WORDS = {
    "count_group": {"first": ("초구", "에", "에는"),
                    "ahead": ("투수에게 유리한 카운트", "에서", "에서는"),
                    "behind": ("투수에게 불리한 카운트", "에서", "에서는"),
                    "even": ("볼과 스트라이크가 같은 카운트", "에서", "에서는"),
                    "two_strikes": ("2스트라이크", "에서", "에서는")},
    "batter_stand": {"L": ("좌타자 상대", "로", "에는"), "R": ("우타자 상대", "로", "에는")},
    "runners": {"on": ("주자가 있을 때", "", "는"), "empty": ("주자가 없을 때", "", "는")},
    "inning_group": {"1-3": ("1~3회", "에", "에는"), "4-6": ("4~6회", "에", "에는"),
                     "7+": ("7회 이후", "에", "에는")},
}
BASE_WORDS = {
    "count_tendency": "다른 카운트", "drill_down": "그 외 상황", "recent_change": "그 이전 공",
    "sequence_tendency": "다른 공 다음", "zone_tendency": "다른 구종", "pitch_result": "다른 구종",
}
RARE_SHARE = 0.01  # 전체의 1%도 안 되는 구종은 핵심 문장과 구종 목록에 쓰지 않는다
OTHER_SIDE = {"L": "R", "R": "L"}
RESULT_WORDS = {"whiff_rate": "헛스윙 비율(스윙 중)", "hit_rate": "안타 비율(던진 공 중)",
                "xbh_rate": "장타 비율(던진 공 중)"}


@dataclass(frozen=True)
class Sentence:
    text: str
    evidence_ids: tuple[str, ...]


@dataclass
class Report:
    sections: dict[str, list[Sentence]]
    evidence: list[Evidence]
    source: str  # basic 또는 agent
    notice: str


# ---- 문장 조각 ----

def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def _parts(condition: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in condition.split("&")) if "=" in condition else {}


def _scope(e: Evidence, top: bool = False) -> str:
    """top이면 '가장 많이 던지는 공은' 앞에, 아니면 '...비율이' 앞에 붙는 모양."""
    parts = _parts(e.condition)
    if e.condition == "all":
        return "전체"
    if e.condition == "period=recent":
        return f"마지막 등판일 기준 최근 {RECENT_DAYS}일" + ("동안" if top else "에는")
    if "previous_pitch" in parts:
        return f"{pitch_label_kr(parts['previous_pitch'])} 다음 공" + ("에서" if top else "에서는")
    words = [SCOPE_WORDS[k][v] for k, v in parts.items()]
    return ", ".join(w[0] for w in words) + words[-1][1 if top else 2]


def _zone_word(condition: str) -> str:
    zone = _parts(condition)["zone"]
    return "스트라이크존 밖" if zone == "0" else f"{zone}번 코스"


def _subject(e: Evidence) -> str:
    label = pitch_label_kr(e.pitch_type)
    if e.metric == "zone_share":
        return f"{label}의 {_zone_word(e.condition)} 비율"
    if e.metric in RESULT_WORDS:
        return f"{label}의 {RESULT_WORDS[e.metric]}"
    return f"{_scope(e)} {label} 비율"


def _base_word(e: Evidence) -> str:
    if e.tool == "platoon_split":
        return SCOPE_WORDS["batter_stand"][OTHER_SIDE[_parts(e.condition)["batter_stand"]]][0]
    return BASE_WORDS[e.tool]


def _basis(e: Evidence) -> str:
    return f"(스윙 {e.n}구 기준)" if e.metric == "whiff_rate" else f"({e.n}구 기준)"


def describe(e: Evidence) -> str:
    """근거 하나를 문장 하나로. 비교 기준이 있으면 무엇과 비교했는지 같이 쓴다."""
    if e.metric == "speed_kmh":
        return f"{pitch_label_kr(e.pitch_type)}의 평균 구속은 {e.value:.1f}km/h입니다 ({e.n}구 기준)."
    if e.diff is None:
        return f"{_subject(e)}이 {_pct(e.value)}입니다 {_basis(e)}."
    base = f"{_base_word(e)}({_pct(e.baseline)})"
    if _pct(e.value) == _pct(e.baseline):
        compare = f"{base}와 비슷합니다"
    else:
        compare = f"{base}보다 {'높습니다' if e.diff > 0 else '낮습니다'}"
    return f"{_subject(e)}이 {_pct(e.value)}로, {compare} {_basis(e)}."


def table_cells(e: Evidence) -> tuple[str, str, str, str]:
    """근거 표 한 줄: 내용, 공 개수, 값, 비교 기준."""
    if e.metric == "speed_kmh":
        return f"{pitch_label_kr(e.pitch_type)} 평균 구속", f"{e.n:,}구", f"{e.value:.1f}km/h", ""
    base = f"{_base_word(e)} {_pct(e.baseline)}" if e.baseline is not None else ""
    return _subject(e), f"{e.n:,}구", _pct(e.value), base


def _top_sentence(e: Evidence) -> str:
    label = pitch_label_kr(e.pitch_type)
    return f"{_scope(e, top=True)} 가장 많이 던지는 공은 {label}({_pct(e.value)}, {e.n}구 기준)입니다."


# ---- 근거 고르기 ----

def _usable(e: Evidence) -> bool:
    return e.level in ("normal", "key")


def _by_gap(items: list[Evidence]) -> list[Evidence]:
    return sorted(items, key=lambda e: -abs(e.diff or 0))


def _rare_pitches(evidence: list[Evidence]) -> set[str]:
    return {e.pitch_type for e in evidence if e.tool == "pitch_mix" and e.metric == "pitch_share"
            and e.value is not None and e.value < RARE_SHARE}


def _key_evidence(evidence: list[Evidence]) -> list[Evidence]:
    rare = _rare_pitches(evidence)
    return [e for e in evidence if e.level == "key"
            and not {e.pitch_type, _parts(e.condition).get("previous_pitch")} & rare]


def _platoon_once(items: list[Evidence]) -> list[Evidence]:
    """구종마다 한 번만, 비율이 더 높은 쪽 타자 기준으로."""
    best: dict[str, Evidence] = {}
    for e in items:
        old = best.get(e.pitch_type)
        if e.tool == "platoon_split" and (old is None or (e.diff > 0, abs(e.diff)) > (old.diff > 0, abs(old.diff))):
            best[e.pitch_type] = e
    return _by_gap(list(best.values()))


def _platoon_keys(evidence: list[Evidence]) -> list[Evidence]:
    return _platoon_once(_key_evidence(evidence))


def _glance_picks(evidence: list[Evidence]) -> list[Evidence]:
    keys = [e for e in _key_evidence(evidence) if e.tool != "platoon_split"] + _platoon_keys(evidence)
    picked, tools = [], set()
    for e in _by_gap(keys):  # 같은 도구의 결과는 거울처럼 겹치므로 하나만
        if e.tool not in tools:
            tools.add(e.tool)
            picked.append(e)
    return picked[:MAX_GLANCE]


def _most_used(evidence: list[Evidence], tool: str, condition: str) -> Evidence | None:
    rare = _rare_pitches(evidence)
    found = [e for e in evidence if (e.tool, e.condition, e.metric) == (tool, condition, "pitch_share")
             and _usable(e) and e.pitch_type not in rare]
    return max(found, key=lambda e: e.value, default=None)


# ---- 섹션 ----

def _sentence(e: Evidence, text: str | None = None) -> Sentence:
    return Sentence(text or describe(e), (e.id,))


def _mix_section(evidence: list[Evidence]) -> list[Sentence]:
    return _mix_sentences([e for e in evidence if _usable(e)], evidence)


def _mix_sentences(usable: list[Evidence], evidence: list[Evidence]) -> list[Sentence]:
    speeds = {e.pitch_type: e for e in usable if e.metric == "speed_kmh"}
    rare = _rare_pitches(evidence)
    shares = [e for e in usable if e.tool == "pitch_mix" and e.metric == "pitch_share" and e.pitch_type not in rare]
    out = []
    for e in sorted(shares, key=lambda e: -e.value):
        text = f"{pitch_label_kr(e.pitch_type)}: 전체의 {_pct(e.value)}({e.n}구 기준)"
        ids = (e.id,)
        speed = speeds.get(e.pitch_type)
        if speed:
            text += f", 평균 구속 {speed.value:.1f}km/h"
            ids += (speed.id,)
        out.append(Sentence(text + ".", ids))
    return out


def _top_sentences(evidence: list[Evidence], tool: str, conditions: list[str]) -> list[Sentence]:
    tops = [_most_used(evidence, tool, c) for c in conditions]
    return [_sentence(e, _top_sentence(e)) for e in tops if e]


def _count_section(evidence: list[Evidence], groups: list[str]) -> list[Sentence]:
    keys = [e for e in _key_evidence(evidence) if e.tool == "count_tendency"]
    return _top_sentences(evidence, "count_tendency", groups) + [_sentence(e) for e in keys]


def _side_section(evidence: list[Evidence], sides: list[str]) -> list[Sentence]:
    return (_top_sentences(evidence, "platoon_split", sides)
            + [_sentence(e) for e in _platoon_keys(evidence)])


def _careful_section(evidence: list[Evidence]) -> list[Sentence]:
    top = _most_used(evidence, "count_tendency", "count_group=two_strikes")
    out = [_sentence(top, _top_sentence(top))] if top else []
    whiffs = [e for e in _key_evidence(evidence)
              if e.tool == "pitch_result" and e.metric == "whiff_rate" and e.diff > 0]
    return out + [_sentence(e) for e in whiffs]


def _reference_section(evidence: list[Evidence]) -> list[Sentence]:
    """한 경기치 기록이면 모두 참고용이 되므로, 구종 비율과 구속은 개수 제한 없이 먼저 보여준다."""
    refs = [e for e in evidence if e.level == "reference"]
    mix = _mix_sentences(refs, evidence)
    used = {i for s in mix for i in s.evidence_ids}
    speeds = [e for e in refs if e.metric == "speed_kmh" and e.id not in used]
    gaps = [e for e in refs if e.diff is not None and e.tool != "platoon_split"] + _platoon_once(refs)
    return mix + [_sentence(e) for e in _by_gap(gaps)[:MAX_REFERENCE] + speeds]


def _notice(evidence: list[Evidence], total: int) -> str:
    if total < MIN_N:
        return (f"투구 기록이 {total}구뿐이라 분석 문장을 만들지 않았습니다. "
                f"{MIN_N - total}구가 더 쌓이면 볼 수 있습니다.")
    if total < SOLID_N:
        return (f"투구 기록이 {total}구라 모두 참고용입니다. 뚜렷한 습관은 같은 상황에서 {SOLID_N}구가 넘어야 "
                f"가려내므로, 적어도 {SOLID_N - total}구가 더 필요합니다.")
    if not _key_evidence(evidence):
        return "뚜렷한 습관은 찾지 못했습니다."
    return ""


def build_basic_report(evidence: list[Evidence], total: int) -> Report:
    sections: dict[str, list[Sentence]] = {name: [] for name in SECTIONS}
    if total >= MIN_N:
        count_groups = [f"count_group={g}" for g in SCOPE_WORDS["count_group"]]
        sides = [f"batter_stand={s}" for s in SCOPE_WORDS["batter_stand"]]
        sections[GLANCE] = [_sentence(e) for e in _glance_picks(evidence)]
        sections[MIX] = _mix_section(evidence)
        sections[COUNT] = _count_section(evidence, count_groups)
        sections[SIDE] = _side_section(evidence, sides)
        sections[CAREFUL] = _careful_section(evidence)
        sections[REFERENCE] = _reference_section(evidence)
    return Report(sections, list(evidence), "basic", _notice(evidence, total))
