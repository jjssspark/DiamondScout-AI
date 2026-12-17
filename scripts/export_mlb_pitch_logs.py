"""MLB 투구 기록을 앱이 받는 기록 양식으로 바꾼다. 평가용이며 로컬에서만 쓴다.

번트와 피치아웃은 평소 투구 습관이 아니라서 뺀다. 구종 정보가 없는 줄과 볼카운트가 잘못된 줄도 뺀다.
"""

from pathlib import Path

import pandas as pd

from services.scouting_service import PITCH_LABEL_KR

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "statcast_2025_full.csv"
RAW_COLUMNS = ["game_date", "pitcher", "stand", "balls", "strikes", "pitch_type", "at_bat_number", "pitch_number",
               "zone", "description", "events", "release_speed", "inning", "on_1b", "on_2b", "on_3b"]
KMH_PER_MPH = 1.609344
EXCLUDED = {"foul_bunt", "missed_bunt", "bunt_foul_tip", "pitchout"}
PITCH_RESULTS = {
    "ball": "볼", "blocked_ball": "볼", "called_strike": "루킹", "foul": "파울", "hit_by_pitch": "사구",
    "swinging_strike": "헛스윙", "swinging_strike_blocked": "헛스윙", "foul_tip": "헛스윙"}
HIT_RESULTS = {"single": "안타", "double": "장타", "triple": "장타", "home_run": "장타", "catcher_interf": None}


def to_pitch_log(raw: pd.DataFrame) -> pd.DataFrame:
    keep = (raw["pitch_type"].notna() & raw["balls"].between(0, 3) & raw["strikes"].between(0, 2)
            & ~raw["description"].isin(EXCLUDED) & (raw["events"] != "sac_bunt"))
    df = raw[keep]
    in_play = df["description"] == "hit_into_play"
    results = df["description"].map(PITCH_RESULTS)
    results = results.mask(in_play, df["events"].map(lambda e: HIT_RESULTS.get(e, "아웃")))
    return pd.DataFrame({
        "날짜": df["game_date"],
        "투수": df["pitcher"].astype(str),
        "타자 좌우": df["stand"].map({"L": "좌", "R": "우"}),
        "볼": df["balls"],
        "스트라이크": df["strikes"],
        "구종": df["pitch_type"].where(df["pitch_type"].isin(list(PITCH_LABEL_KR)), "OTHER"),
        "타석 번호": df["at_bat_number"].astype("Int64"),
        "공 순서": df["pitch_number"].astype("Int64"),
        "코스": df["zone"].astype("float64").where(lambda z: z.isna() | (z <= 9), 0).astype("Int64"),
        "결과": results,
        "구속": (df["release_speed"].astype("float64") * KMH_PER_MPH).round(1),
        "이닝": df["inning"].astype("Int64"),
        "주자": df[["on_1b", "on_2b", "on_3b"]].notna().any(axis=1).map({True: "있음", False: "없음"}),
    })


def load_raw() -> pd.DataFrame:
    return pd.read_csv(RAW_PATH, usecols=RAW_COLUMNS, low_memory=False)
