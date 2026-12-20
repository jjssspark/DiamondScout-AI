import dataclasses
import math

import pytest

from services.scouting_agent.evidence import Evidence, compare_share, size_level


@pytest.mark.parametrize("args,level", [
    ((20, 29, 100, 500), "excluded"),
    ((60, 99, 100, 500), "reference"),
    ((60, 100, 100, 500), "key"),       # 60% 대 20%
    ((25, 100, 100, 500), "normal"),    # 차이 5%p
    ((60, 100, 5, 29), "reference"),    # 비교할 공이 30구 미만
])
def test_level(args, level):
    assert compare_share(*args)["level"] == level


def test_empty_baseline():
    r = compare_share(60, 100, 0, 0)
    assert r["baseline"] is None and r["diff"] is None and r["level"] == "normal"
    assert r["ci_low"] is None and r["ci_high"] is None


def test_exactly_ten_points_is_key_both_directions():
    # 구간 하한 약 +0.004, 상한 약 -0.032라 0을 포함하지 않는다(손계산)
    assert compare_share(30, 100, 100, 500)["level"] == "key"   # 0.30 - 0.20
    assert compare_share(10, 100, 100, 500)["level"] == "key"   # 0.10 - 0.20
    assert compare_share(29, 100, 100, 500)["level"] == "normal"


@pytest.mark.parametrize("args,level", [
    ((50, 100, 12, 30), "normal"),    # 차이 10%p지만 구간 약 -0.10~0.30이 0을 포함
    ((55, 100, 45, 100), "normal"),   # 차이 10%p, 구간 약 -0.04~0.24
    ((45, 100, 55, 100), "normal"),   # 음수 방향, 구간 약 -0.24~0.04
    ((20, 100, 60, 100), "key"),      # -40%p, 구간이 0 아래
])
def test_interval_containing_zero_is_not_key(args, level):
    assert compare_share(*args)["level"] == level


def test_zero_n_does_not_raise():
    r = compare_share(0, 0, 10, 100)
    assert r["level"] == "excluded" and r["value"] is None and r["n"] == 0


def test_interval_matches_hand_calculation():
    # p1 = 0.5 (n 100), p2 = 0.2 (n 100): se = sqrt(.25/100 + .16/100) = sqrt(.0041)
    r = compare_share(50, 100, 20, 100)
    half = 1.96 * math.sqrt(0.0041)
    assert r["diff"] == pytest.approx(0.3)
    assert r["ci_low"] == pytest.approx(0.3 - half)
    assert r["ci_high"] == pytest.approx(0.3 + half)


def test_size_level():
    assert [size_level(n) for n in (0, 29, 30, 99, 100)] == [
        "excluded", "excluded", "reference", "reference", "normal"]


def test_evidence_is_frozen():
    ev = Evidence("E1", "t", "all", "pitch_share", "FF", 0.5, 100, None, None, None, None, "normal")
    with pytest.raises(dataclasses.FrozenInstanceError):
        ev.value = 1
