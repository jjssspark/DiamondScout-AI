import copy

import pandas as pd
import pytest

from services.scouting_agent.pitch_log import OPTIONAL_NAMES, PitchLog
from services.scouting_agent.tool_specs import DRILL_TOOL_SPECS, ToolInputError
from services.scouting_agent.tools import ScoutingTools

INT_COLUMNS = ["at_bat_id", "pitch_no", "zone", "inning"]
DEFAULTS = {"game_date": "2026-05-01", "pitcher": "A", "batter_stand": "L",
            "balls": 0, "strikes": 0, "pitch_type": "FF"}


def rows_of(n, **kw):
    return [dict(kw) for _ in range(n)]


def make_log(rows, unknown=None):
    df = pd.DataFrame([{**DEFAULTS, **r} for r in rows])
    df["game_date"] = pd.to_datetime(df["game_date"])
    for name in INT_COLUMNS:
        if name in df.columns:
            df[name] = df[name].astype("Int64")
    if "speed_kmh" in df.columns:
        df["speed_kmh"] = df["speed_kmh"].astype("float64")
    available = {n for n in OPTIONAL_NAMES if n in df.columns and df[n].notna().any()}
    return PitchLog(df=df, unknown_pitches=unknown or [], available=available)


def find(evidence, tool, condition, pitch_type, metric=None):
    hits = [e for e in evidence if e.tool == tool and e.condition == condition
            and e.pitch_type == pitch_type and (metric is None or e.metric == metric)]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture
def log_slider_on_two_strikes():
    two = rows_of(96, strikes=2, pitch_type="SL") + rows_of(24, strikes=2, pitch_type="FF")
    rest = rows_of(40, pitch_type="SL") + rows_of(160, pitch_type="FF")
    return make_log(two + rest)


def test_two_strike_slider_is_key(log_slider_on_two_strikes):  # 2S 120구 중 SL 96, 나머지 200구 중 SL 40
    ev = find(ScoutingTools(log_slider_on_two_strikes, "A").run_base(),
              "count_tendency", "count_group=two_strikes", "SL")
    assert (ev.value, ev.n, ev.baseline, ev.level) == (0.8, 120, 0.2, "key")


def test_single_pitch_type_does_not_crash():
    log = make_log(rows_of(150, strikes=2) + rows_of(150, balls=1))
    evidence = ScoutingTools(log, "A").run_base()
    assert evidence and all(e.level != "key" for e in evidence)


def test_hides_tools_without_columns():
    log = make_log(rows_of(5))
    names = [s["function"]["name"] for s in ScoutingTools(log, "A").available_specs()]
    assert names == ["drill_down", "recent_change"]


def test_specs_follow_available_columns_and_stay_untouched():
    before = copy.deepcopy(DRILL_TOOL_SPECS)
    log = make_log(rows_of(3, result="볼", runners="있음"))
    specs = ScoutingTools(log, "A").available_specs()
    drill = specs[0]["function"]["parameters"]["properties"]
    assert set(drill) == {"batter_stand", "count_group", "runners"}  # 이닝 열 없음
    assert [s["function"]["name"] for s in specs] == ["drill_down", "pitch_result", "recent_change"]
    drill["runners"]["enum"].append("x")
    assert DRILL_TOOL_SPECS == before


def test_sequence_does_not_cross_at_bats():  # 타석1 끝 FF, 타석2 첫 공 SL
    log = make_log([
        dict(at_bat_id=1, pitch_no=1, pitch_type="SL"), dict(at_bat_id=1, pitch_no=2, pitch_type="FF"),
        dict(at_bat_id=2, pitch_no=1, pitch_type="SL"),
    ])
    assert ScoutingTools(log, "A").run("sequence_tendency", {"previous_pitch": "FF"}) == []


def test_sequence_counts_only_consecutive_pitches():
    log = make_log([
        dict(at_bat_id=1, pitch_no=1, pitch_type="FF"), dict(at_bat_id=1, pitch_no=2, pitch_type="SL"),
        dict(at_bat_id=2, pitch_no=1, pitch_type="FF"), dict(at_bat_id=2, pitch_no=2, pitch_type="FF"),
        dict(at_bat_id=3, pitch_no=1, pitch_type="FF"), dict(at_bat_id=3, pitch_no=3, pitch_type="SL"),  # 건너뜀
        dict(at_bat_id=4, pitch_no=1, pitch_type="SL"), dict(at_bat_id=4, pitch_no=2, pitch_type="FF"),
        dict(at_bat_id=5, game_date="2026-05-02", pitch_no=1, pitch_type="FF"),  # 다른 날 같은 번호
    ])
    ev = ScoutingTools(log, "A").run("sequence_tendency", {"previous_pitch": "FF"})
    sl = find(ev, "sequence_tendency", "previous_pitch=FF", "SL")
    ff = find(ev, "sequence_tendency", "previous_pitch=FF", "FF")
    assert (sl.value, sl.n, sl.baseline) == (0.5, 2, 0.0)   # FF 다음 공: SL, FF
    assert (ff.value, ff.baseline) == (0.5, 1.0)            # SL 다음 공: FF 하나


def test_other_pitchers_are_ignored():  # A 100구, B 50구
    log = make_log(rows_of(100) + rows_of(50, pitcher="B", pitch_type="SL"))
    evidence = ScoutingTools(log, "A").run_base()
    assert max(e.n for e in evidence) == 100
    assert {e.pitch_type for e in evidence} == {"FF"}


def test_unknown_pitcher_and_unknown_pitch_names_raise():
    with pytest.raises(ValueError):
        ScoutingTools(make_log(rows_of(3)), "Z")
    with pytest.raises(ValueError):
        ScoutingTools(make_log(rows_of(3, pitch_type="너클"), unknown=["너클"]), "A")


def test_exactly_ten_points_is_key_in_both_directions():
    # 표본이 작으면 구간이 0을 포함하므로 300구씩 쓴다(구간 하한 약 +0.03)
    first = rows_of(90, pitch_type="FF") + rows_of(210, pitch_type="SL")
    other = rows_of(60, balls=1, pitch_type="FF") + rows_of(240, balls=1, pitch_type="SL")
    ev = ScoutingTools(make_log(first + other), "A").run("drill_down", {"count_group": "first"})
    ff = find(ev, "drill_down", "count_group=first", "FF", "pitch_share")
    sl = find(ev, "drill_down", "count_group=first", "SL", "pitch_share")
    assert (ff.value, ff.baseline, ff.level) == (0.3, 0.2, "key")
    assert (sl.value, sl.baseline, sl.level) == (0.7, 0.8, "key")


def test_shares_include_zero_pitch_types_and_empty_condition_gives_nothing():
    log = make_log(rows_of(40, pitch_type="FF") + rows_of(40, balls=1, pitch_type="CH"),
                   )
    tools = ScoutingTools(log, "A")
    ev = tools.run("drill_down", {"count_group": "first"})
    ch = find(ev, "drill_down", "count_group=first", "CH", "pitch_share")
    assert (ch.value, ch.n, ch.baseline) == (0.0, 40, 1.0)
    assert tools.run("drill_down", {"count_group": "two_strikes"}) == []


def test_drill_condition_order_follows_argument_table_and_runner_mapping():
    log = make_log(
        rows_of(4, batter_stand="L", runners="있음", pitch_type="FF")
        + rows_of(4, batter_stand="R", runners="있음", pitch_type="SL")
        + rows_of(4, batter_stand="L", runners="없음", pitch_type="CH"))
    ev = ScoutingTools(log, "A").run("drill_down", {"runners": "on", "batter_stand": "L"})
    ff = find(ev, "drill_down", "batter_stand=L&runners=on", "FF", "pitch_share")
    assert (ff.value, ff.n, ff.baseline) == (1.0, 4, 0.0)
    assert ff.level == "excluded"


def test_blank_optional_values_leave_only_that_analysis():
    log = make_log(rows_of(4, runners="있음", pitch_type="FF") + rows_of(4, runners="없음", pitch_type="SL")
                   + rows_of(2, runners=None, pitch_type="CH"))
    tools = ScoutingTools(log, "A")
    ev = tools.run("drill_down", {"runners": "on"})
    ff = find(ev, "drill_down", "runners=on", "FF", "pitch_share")
    ch = find(ev, "drill_down", "runners=on", "CH", "pitch_share")
    assert (ff.n, ff.baseline) == (4, 0.0) and ch.value == 0.0 and ch.baseline == 0.0
    assert max(e.n for e in tools.run_base() if e.tool == "pitch_mix") == 10  # 다른 분석은 10구 모두 씀


def test_inning_seven_plus_includes_extra_innings():
    log = make_log(rows_of(1, inning=3) + rows_of(1, inning=4) + rows_of(1, inning=7, pitch_type="SL")
                   + rows_of(1, inning=10, pitch_type="SL"))
    ev = ScoutingTools(log, "A").run("drill_down", {"inning_group": "7+"})
    sl = find(ev, "drill_down", "inning_group=7+", "SL", "pitch_share")
    assert (sl.value, sl.n, sl.baseline) == (1.0, 2, 0.0)
    mid = ScoutingTools(log, "A").run("drill_down", {"inning_group": "4-6"})
    assert find(mid, "drill_down", "inning_group=4-6", "FF", "pitch_share").n == 1


def test_run_rejects_bad_calls_and_missing_columns():
    tools = ScoutingTools(make_log(rows_of(5)), "A")
    for name, args in [("pitch_result", {"pitch_type": "FF"}),
                       ("sequence_tendency", {"previous_pitch": "FF"}),
                       ("drill_down", {"runners": "on"}),
                       ("drill_down", {"inning_group": "7+"}),
                       ("nope", {}), ("drill_down", {})]:
        with pytest.raises(ToolInputError):
            tools.run(name, args)


def test_evidence_ids_keep_counting():
    tools = ScoutingTools(make_log(rows_of(40) + rows_of(40, pitch_type="SL")), "A")
    first = tools.run_base()
    more = tools.run("recent_change", {})
    ids = [e.id for e in first + more]
    assert ids == [f"E{i}" for i in range(1, len(ids) + 1)]
    assert len(more) > 0


def test_log_is_not_mutated():
    log = make_log(rows_of(5, result="볼", runners="있음", inning=1, at_bat_id=1, pitch_no=1, zone=5, speed_kmh=140))
    before = log.df.copy()
    tools = ScoutingTools(log, "A")
    tools.run_base()
    for name, args in [("drill_down", {"runners": "on"}), ("pitch_result", {"pitch_type": "FF"}),
                       ("sequence_tendency", {"previous_pitch": "FF"}), ("recent_change", {})]:
        tools.run(name, args)
    pd.testing.assert_frame_equal(log.df, before)


def test_zone_top_three_ties_go_to_smaller_zone_and_zero_counts():
    ff = (rows_of(3, zone=5) + rows_of(3, zone=2) + rows_of(3, zone=0) + rows_of(2, zone=8) + rows_of(2, zone=1))
    sl = rows_of(4, zone=5, pitch_type="SL") + rows_of(1, zone=1, pitch_type="SL")
    ev = [e for e in ScoutingTools(make_log(ff + sl), "A").run_base()
          if e.tool == "zone_tendency" and e.pitch_type == "FF"]
    assert [e.condition for e in ev] == ["zone=0", "zone=2", "zone=5"]
    z5 = find(ev, "zone_tendency", "zone=5", "FF", "zone_share")
    assert (z5.value, z5.n, z5.baseline) == (3 / 13, 13, 0.8)


def test_platoon_compares_each_side_with_the_other():
    log = make_log(rows_of(3, batter_stand="L") + rows_of(2, batter_stand="R", pitch_type="SL"))
    ev = ScoutingTools(log, "A").run_base()
    left_ff = find(ev, "platoon_split", "batter_stand=L", "FF", "pitch_share")
    right_sl = find(ev, "platoon_split", "batter_stand=R", "SL", "pitch_share")
    assert (left_ff.value, left_ff.baseline) == (1.0, 0.0)
    assert (right_sl.value, right_sl.baseline) == (1.0, 0.0)


def test_recent_change_uses_thirty_days_ending_on_last_date():
    log = make_log(rows_of(2, game_date="2026-04-30", pitch_type="FF")      # 31일 전: 이전
                   + rows_of(2, game_date="2026-05-01", pitch_type="SL")    # 30일째: 최근
                   + rows_of(2, game_date="2026-05-30", pitch_type="SL"))
    ev = ScoutingTools(log, "A").run("recent_change", {})
    sl = find(ev, "recent_change", "period=recent", "SL", "pitch_share")
    ff = find(ev, "recent_change", "period=recent", "FF", "pitch_share")
    assert (sl.value, sl.n, sl.baseline) == (1.0, 4, 0.0)
    assert (ff.value, ff.baseline) == (0.0, 1.0)


def test_recent_change_counts_back_from_the_pitchers_own_last_date():
    log = make_log(rows_of(2, game_date="2026-02-01", pitch_type="FF")
                   + rows_of(2, game_date="2026-03-20", pitch_type="SL")
                   + rows_of(3, game_date="2026-07-01", pitch_type="CH", pitcher="B"))
    ev = ScoutingTools(log, "A").run("recent_change", {})
    sl = find(ev, "recent_change", "period=recent", "SL", "pitch_share")
    assert (sl.value, sl.n) == (1.0, 2)


def test_pitch_result_rates():
    ff = [dict(result=r) for r in ["헛스윙"] * 2 + ["파울"] * 2 + ["볼"] * 4 + ["안타", "장타"]]
    sl = [dict(result=r, pitch_type="SL") for r in ["헛스윙"] * 3 + ["볼", "아웃"]]
    ev = ScoutingTools(make_log(ff + sl), "A").run("pitch_result", {"pitch_type": "FF"})
    whiff = find(ev, "pitch_result", "pitch=self", "FF", "whiff_rate")
    hit = find(ev, "pitch_result", "pitch=self", "FF", "hit_rate")
    xbh = find(ev, "pitch_result", "pitch=self", "FF", "xbh_rate")
    assert (whiff.value, whiff.n, whiff.baseline) == (2 / 6, 6, 0.75)   # 스윙 6개 중 헛스윙 2
    assert (hit.value, hit.n, hit.baseline) == (0.2, 10, 0.0)
    assert (xbh.value, xbh.n, xbh.baseline) == (0.1, 10, 0.0)


def test_pitch_result_without_pitches_of_that_type_is_empty():
    log = make_log(rows_of(5, result="볼"))
    assert ScoutingTools(log, "A").run("pitch_result", {"pitch_type": "SL"}) == []


def test_speed_is_value_only_and_follows_sample_size():
    log = make_log([dict(speed_kmh=140.0), dict(speed_kmh=150.0), dict(speed_kmh=None)])
    ev = find(ScoutingTools(log, "A").run_base(), "pitch_mix", "all", "FF", "speed_kmh")
    assert (ev.value, ev.n) == (145.0, 2)
    assert ev.baseline is None and ev.diff is None and ev.ci_low is None and ev.level == "excluded"


def test_pitch_mix_has_no_baseline():
    log = make_log(rows_of(60) + rows_of(40, pitch_type="SL"))
    ev = find(ScoutingTools(log, "A").run_base(), "pitch_mix", "all", "FF", "pitch_share")
    assert (ev.value, ev.n, ev.baseline, ev.diff, ev.level) == (0.6, 100, None, None, "normal")
