"""분석 결과 한 줄(근거)의 형식과 신뢰도 규칙.

보고서의 모든 숫자는 여기서 나온 Evidence 값이고, 문장은 이 값을 인용만 한다.
"""

import math
from dataclasses import dataclass

MIN_N = 30        # 이보다 적으면 근거로 쓰지 않는다
SOLID_N = 100     # 이 이상이어야 핵심으로 올릴 수 있다
KEY_DIFF = 0.10   # 핵심으로 보는 차이(비율 기준, 10%p)
Z_95 = 1.96


@dataclass(frozen=True)
class Evidence:
    id: str
    tool: str
    condition: str
    metric: str
    pitch_type: str | None
    value: float | None
    n: int
    baseline: float | None
    diff: float | None
    ci_low: float | None
    ci_high: float | None
    level: str  # excluded, reference, normal, key


def size_level(n: int) -> str:
    if n < MIN_N:
        return "excluded"
    return "reference" if n < SOLID_N else "normal"


def _is_clear_gap(hit: int, n: int, base_hit: int, base_n: int) -> bool:
    # 실수 뺄셈은 0.30 - 0.20이 0.0999...가 되므로 정수로 비교한다
    gap = abs(hit * base_n - base_hit * n)
    return gap * 100 >= round(KEY_DIFF * 100) * n * base_n


def _excludes_zero(result: dict) -> bool:
    # 0에 딱 닿은 구간은 0을 제외한 것이 아니다
    return result["ci_low"] > 0 or result["ci_high"] < 0


def compare_share(hit: int, n: int, base_hit: int, base_n: int) -> dict:
    """조건 안의 비율을 조건 밖(나머지 공)의 비율과 비교한다."""
    result = {"value": None, "n": n, "baseline": None, "diff": None,
              "ci_low": None, "ci_high": None, "level": size_level(n)}
    if n == 0:
        return result
    value = hit / n
    result["value"] = value
    if base_n == 0:
        return result
    baseline = base_hit / base_n
    diff = value - baseline
    half = Z_95 * math.sqrt(value * (1 - value) / n + baseline * (1 - baseline) / base_n)
    result.update(baseline=baseline, diff=diff, ci_low=diff - half, ci_high=diff + half)
    if result["level"] == "normal":
        if base_n < MIN_N:
            result["level"] = "reference"
        elif _is_clear_gap(hit, n, base_hit, base_n) and _excludes_zero(result):
            result["level"] = "key"
    return result
