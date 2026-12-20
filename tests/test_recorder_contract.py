"""터치 기록 화면(recorder/)이 내보낸 CSV를 분석 탭이 고칠 것 없이 읽는지 본다."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from services.scouting_agent.pitch_log import load_pitch_log
from services.scouting_service import PITCH_LABEL_KR

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "recorder" / "tests" / "make_sample_csv.mjs"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node가 없어 기록 화면 계약 시험을 건너뜀")


def _make_csv(tmp_path) -> tuple[Path, int]:
    path = tmp_path / "투구기록_2026-05-03.csv"
    out = subprocess.run([NODE, str(SCRIPT), str(path)], capture_output=True, text=True, check=True)
    return path, int(out.stdout.strip())


def test_recorder_csv_loads_in_analysis_tab(tmp_path):
    path, pitch_count = _make_csv(tmp_path)
    log = load_pitch_log(str(path))
    assert log.unknown_pitches == []
    assert len(log.df) == pitch_count


def test_recorder_csv_values(tmp_path):
    path, _ = _make_csv(tmp_path)
    df = load_pitch_log(str(path)).df
    assert df["pitcher"].nunique() == 2
    assert (int(df["balls"].iloc[0]), int(df["strikes"].iloc[0])) == (0, 0)
    assert (df["zone"] == 0).any()
    assert df["pitcher"].iloc[0].startswith("'=")
    assert set(df["batter_stand"]) == {"L", "R"}


def test_pitch_labels_match_python():
    out = subprocess.run([NODE, str(SCRIPT), "--labels"], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [list(item) for item in PITCH_LABEL_KR.items()]
