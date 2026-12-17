import pandas as pd
import pytest

from scripts.export_mlb_pitch_logs import to_pitch_log
from services.scouting_agent.pitch_log import load_pitch_log

BASE = {"game_date": "2025-05-01", "pitcher": 7, "stand": "L", "balls": 1, "strikes": 2, "pitch_type": "SL",
        "at_bat_number": 3, "pitch_number": 4, "zone": 13, "description": "hit_into_play", "events": "double",
        "release_speed": 100.0, "inning": 5, "on_1b": None, "on_2b": 12345.0, "on_3b": None}


def raw(**changes):
    return pd.DataFrame([{**BASE, **changes}])


def test_converts_statcast_row():
    row = to_pitch_log(raw()).iloc[0]
    assert row["구속"] == 160.9
    assert row["코스"] == 0
    assert row["결과"] == "장타"
    assert row["타자 좌우"] == "좌"
    assert row["주자"] == "있음"


@pytest.mark.parametrize("description, events, expected", [
    ("swinging_strike_blocked", None, "헛스윙"), ("foul_tip", None, "헛스윙"), ("called_strike", None, "루킹"),
    ("blocked_ball", None, "볼"), ("foul", None, "파울"), ("hit_by_pitch", "hit_by_pitch", "사구"),
    ("hit_into_play", "single", "안타"), ("hit_into_play", "field_out", "아웃"),
    ("hit_into_play", "home_run", "장타")])
def test_results(description, events, expected):
    assert to_pitch_log(raw(description=description, events=events)).iloc[0]["결과"] == expected


@pytest.mark.parametrize("changes", [{"description": "foul_bunt"}, {"description": "missed_bunt"},
                                     {"description": "pitchout"}, {"events": "sac_bunt"}, {"pitch_type": None},
                                     {"balls": 4}])
def test_drops_bunts_pitchouts_and_broken_rows(changes):
    assert to_pitch_log(raw(**changes)).empty


def test_exported_file_is_readable(tmp_path):
    path = tmp_path / "p.csv"
    to_pitch_log(pd.concat([raw(), raw(zone=None, release_speed=None, pitch_number=5)])).to_csv(path, index=False)
    log = load_pitch_log(str(path))
    assert len(log.df) == 2 and log.unknown_pitches == [] and log.df["zone"].isna().sum() == 1
