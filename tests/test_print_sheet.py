import pandas as pd
import pytest

from services.scouting_agent.pitch_log import OPTIONAL_NAMES, PitchLog
from services.scouting_agent.print_sheet import (
    MAX_COLUMNS, OTHER, SheetError, build_feedback_sheet, build_scout_sheet,
    game_dates, mark_cell,
)

INT_COLUMNS = ["at_bat_id", "pitch_no", "zone", "inning"]
DEFAULTS = {"game_date": "2026-05-01", "pitcher": "A", "batter_stand": "R",
            "balls": 1, "strikes": 1, "pitch_type": "FF"}


def rows_of(n, **kw):
    return [dict(kw) for _ in range(n)]


def make_log(rows):
    df = pd.DataFrame([{**DEFAULTS, **r} for r in rows])
    df["game_date"] = pd.to_datetime(df["game_date"])
    for name in INT_COLUMNS:
        if name in df.columns:
            df[name] = df[name].astype("Int64")
    if "speed_kmh" in df.columns:
        df["speed_kmh"] = df["speed_kmh"].astype("float64")
    available = {n for n in OPTIONAL_NAMES if n in df.columns and df[n].notna().any()}
    return PitchLog(df=df, unknown_pitches=[], available=available)


def row(rows, label):
    hits = [r for r in rows if r.label == label]
    assert len(hits) == 1
    return hits[0]


D1, D2, D3 = "2026-05-01", "2026-05-08", "2026-05-15"


def test_mark_cell_rules():
    assert mark_cell(20, 29, 10, 200, 30) == "dim"
    assert mark_cell(60, 100, 50, 29, 30) == "dim"
    assert mark_cell(55, 100, 50, 100, 30) == "none"
    assert mark_cell(70, 100, 30, 100, 100) == "strong"
    assert mark_cell(21, 60, 15, 100, 100) == "weak"
    assert mark_cell(21, 60, 15, 100, 30) == "strong"
    assert mark_cell(9, 30, 6, 30, 30) == "weak"


def test_game_dates_sorted_unique():
    log = make_log(rows_of(2, game_date=D3) + rows_of(1, game_date=D1) + rows_of(1, game_date=D2)
                   + rows_of(1, game_date="2026-06-01", pitcher="B"))
    assert game_dates(log, "A") == [D1, D2, D3]


def test_scout_count_rows_compare_outside_row():
    first = rows_of(70, balls=0, strikes=0) + rows_of(30, balls=0, strikes=0, pitch_type="SL")
    rest = rows_of(30) + rows_of(70, pitch_type="SL")
    sheet = build_scout_sheet(make_log(first + rest), "A")
    r = row(sheet.count_rows, "초구")
    cell = r.cells["FF"]
    assert (cell.value, cell.base, cell.mark, r.n, r.base_n) == (0.7, 0.3, "strong", 100, 100)
    assert sheet.kind == "scout" and sheet.total == 200


def test_scout_stand_rows_compare_other_side():
    log = make_log(rows_of(80, batter_stand="L", pitch_type="SL") + rows_of(20, batter_stand="L")
                   + rows_of(100, batter_stand="R"))
    sheet = build_scout_sheet(log, "A")
    left = row(sheet.stand_rows, "좌타")
    assert (left.cells["SL"].value, left.cells["SL"].base) == (0.8, 0.0)
    assert row(sheet.stand_rows, "우타").cells["SL"].base == 0.8


def test_scout_60_pitch_row_is_weak_not_strong():
    first = rows_of(40, balls=0, strikes=0, pitch_type="SL") + rows_of(20, balls=0, strikes=0)
    rest = rows_of(20, pitch_type="SL") + rows_of(120)
    sheet = build_scout_sheet(make_log(first + rest), "A")
    assert row(sheet.count_rows, "초구").cells["SL"].mark == "weak"


def three_games(today_rows=None):
    usual = rows_of(60, game_date=D1) + rows_of(60, game_date=D2)
    today = today_rows if today_rows is not None else rows_of(50, game_date=D3)
    return make_log(usual + today)


def test_feedback_split_today_and_usual():
    sheet = build_feedback_sheet(three_games(), "A", D3)
    assert (sheet.kind, sheet.total, sheet.base_total, sheet.base_games) == ("feedback", 50, 120, 2)


def test_feedback_ignores_later_games():
    sheet = build_feedback_sheet(three_games(), "A", D2)
    assert (sheet.total, sheet.base_total, sheet.base_games) == (60, 60, 1)


def test_feedback_needs_earlier_games():
    with pytest.raises(SheetError, match="앞선 경기"):
        build_feedback_sheet(make_log(rows_of(80, game_date=D1)), "A", D1)


def test_feedback_needs_30_usual_pitches():
    log = make_log(rows_of(29, game_date=D1) + rows_of(80, game_date=D2))
    with pytest.raises(SheetError, match="평소 기록이 30구"):
        build_feedback_sheet(log, "A", D2)


def test_feedback_unknown_day():
    with pytest.raises(SheetError):
        build_feedback_sheet(three_games(), "A", "2026-07-01")


def test_pitch_missing_today_is_zero():
    log = make_log(rows_of(60, game_date=D1, pitch_type="SL") + rows_of(60, game_date=D2)
                   + rows_of(50, game_date=D3))
    sheet = build_feedback_sheet(log, "A", D3)
    assert row(sheet.count_rows, "같은 카운트").cells["SL"].value == 0.0


def test_empty_row_today():
    log = make_log(rows_of(60, game_date=D1, batter_stand="L") + rows_of(60, game_date=D2)
                   + rows_of(50, game_date=D3))
    left = row(build_feedback_sheet(log, "A", D3).stand_rows, "좌타")
    assert left.n == 0
    assert all(c.mark == "dim" and c.value is None for c in left.cells.values())


def test_more_than_six_pitches_merge_into_other():
    codes = ["FF", "SL", "CH", "CU", "SI", "FC", "FS", "ST"]
    rows = [r for i, code in enumerate(codes) for r in rows_of(40 - i * 3, pitch_type=code)]
    sheet = build_scout_sheet(make_log(rows), "A")
    assert len(sheet.columns) == MAX_COLUMNS and sheet.columns[-1] == OTHER
    assert sheet.columns[:5] == ["FF", "SL", "CH", "CU", "SI"]
    for r in sheet.count_rows + sheet.stand_rows:
        assert r.cells[OTHER].mark in {"none", "dim"}


def test_other_pitch_code_joins_other_column():
    sheet = build_scout_sheet(make_log(rows_of(50) + rows_of(10, pitch_type="OTHER")), "A")
    assert sheet.columns == ["FF", OTHER]


def test_columns_same_for_today_and_usual():
    log = make_log(rows_of(60, game_date=D1, pitch_type="CU") + rows_of(60, game_date=D2)
                   + rows_of(50, game_date=D3, pitch_type="SL"))
    sheet = build_feedback_sheet(log, "A", D3)
    assert set(sheet.columns) == {"FF", "CU", "SL"}
    assert {m.pitch for m in sheet.mix_rows} == {"FF", "CU", "SL"}


def test_mix_rows_and_speed():
    rows = rows_of(2, speed_kmh=150.0) + rows_of(1, speed_kmh=146.0) + rows_of(1, speed_kmh=None) \
        + rows_of(4, pitch_type="SL", speed_kmh=None)
    sheet = build_scout_sheet(make_log(rows), "A")
    ff = next(m for m in sheet.mix_rows if m.pitch == "FF")
    assert sheet.has_speed and ff.share == 0.5 and ff.base_share is None
    assert (round(ff.speed, 2), ff.speed_n) == (148.67, 3)
    sl = next(m for m in sheet.mix_rows if m.pitch == "SL")
    assert (sl.speed, sl.speed_n) == (None, 0)


def test_mix_without_speed():
    sheet = build_scout_sheet(make_log(rows_of(40)), "A")
    assert not sheet.has_speed and sheet.mix_rows[0].speed is None


def test_summary_feedback_strong_cells():
    usual = rows_of(30, game_date=D1, balls=0, strikes=0, pitch_type="SL") \
        + rows_of(70, game_date=D1, balls=0, strikes=0)
    today = rows_of(35, game_date=D3, balls=0, strikes=0, pitch_type="SL") \
        + rows_of(15, game_date=D3, balls=0, strikes=0)
    sheet = build_feedback_sheet(make_log(usual + today), "A", D3)
    assert "초구 슬라이더가 평소보다 많았음 (오늘 70%, 평소 30%)" in sheet.summary
    assert "초구 포심 패스트볼이 평소보다 적었음 (오늘 30%, 평소 70%)" in sheet.summary
    assert len(sheet.summary) <= 3


def test_summary_feedback_none():
    sheet = build_feedback_sheet(three_games(rows_of(75, game_date=D3)), "A", D3)
    assert sheet.summary == ["평소와 뚜렷하게 다른 점은 없음. 오늘 공이 75구라 작은 차이는 가려내기 어려움"]


def test_summary_scout():
    first = rows_of(70, balls=0, strikes=0) + rows_of(30, balls=0, strikes=0, pitch_type="SL")
    rest = rows_of(30) + rows_of(70, pitch_type="SL")
    sheet = build_scout_sheet(make_log(first + rest), "A")
    assert "초구에는 포심 패스트볼이 다른 카운트보다 많음 (70%, 다른 카운트 30%)" in sheet.summary
    assert build_scout_sheet(make_log(rows_of(40)), "A").summary == ["뚜렷한 차이는 없음"]


def test_feedback_zero_share_is_not_strong():
    # 0/30 vs 4/30: 한쪽이 0%면 Wald 구간이 너무 좁아진다. 피드백용은 보정한 구간을 쓴다
    assert mark_cell(0, 30, 4, 30, 30) == "strong"
    assert mark_cell(0, 30, 4, 30, 30, adjust=True) == "weak"
    assert mark_cell(21, 60, 15, 100, 30, adjust=True) == "strong"
    assert mark_cell(70, 100, 30, 100, 30, adjust=True) == "strong"


def test_feedback_sheet_uses_adjusted_interval():
    usual = rows_of(26, game_date=D1) + rows_of(4, game_date=D1, pitch_type="CU")
    log = make_log(usual + rows_of(30, game_date=D3))
    cell = row(build_feedback_sheet(log, "A", D3).count_rows, "같은 카운트").cells["CU"]
    assert (cell.value, cell.mark) == (0.0, "weak")
