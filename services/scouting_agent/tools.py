"""전력분석 도구 8개. 보고서의 모든 숫자는 여기서 계산하고 Evidence로 남긴다.

LLM은 도구와 입력값만 고른다. 기본 도구 4개(pitch_mix, count_tendency, platoon_split,
zone_tendency)는 run_base가 돌리고, 나머지 4개(drill_down, pitch_result,
sequence_tendency, recent_change)는 run으로 부른다.
"""

import copy
import math

import pandas as pd

from services.scouting_agent.evidence import Evidence, compare_share, size_level
from services.scouting_agent.pitch_log import PitchLog, count_group
from services.scouting_agent.tool_specs import (
    DRILL_CONDITIONS, DRILL_TOOL_SPECS, ToolInputError, validate_tool_call)

RECENT_DAYS = 30
TOP_ZONES = 3
RUNNER_KEYS = {"있음": "on", "없음": "empty"}
SWING_RESULTS = ["헛스윙", "파울", "아웃", "안타", "장타"]
HIT_RESULTS = ["안타", "장타"]
INNING_BINS = [0, 3, 6, math.inf]

# 도구마다 필요한 선택 열. 비어 있으면 그 도구는 쓸 수 없다
TOOL_COLUMNS = {"pitch_result": {"result"}, "sequence_tendency": {"at_bat_id", "pitch_no"}}
# drill_down 입력값이 기대는 선택 열
ARG_COLUMNS = {"runners": "runners", "inning_group": "inning"}
# drill_down 입력값 -> 표 안의 열 (파생 열 포함)
ARG_FRAME_COLUMNS = {"batter_stand": "batter_stand", "count_group": "count_group",
                     "runners": "runners_key", "inning_group": "inning_group"}


class ScoutingTools:
    def __init__(self, log: PitchLog, pitcher: str):
        if log.unknown_pitches:
            raise ValueError(f"모르는 구종 이름이 남아 있음: {log.unknown_pitches}")
        df = log.df[log.df["pitcher"] == pitcher].copy()  # 원본 표는 건드리지 않는다
        if df.empty:
            raise ValueError(f"기록에 없는 투수: {pitcher}")
        self._df = _with_derived_columns(df, log.available)
        self._available = set(log.available)
        self._types = sorted(df["pitch_type"].unique())
        self._count = 0

    # ---- 공개 ----

    def run_base(self) -> list[Evidence]:
        steps = [self._pitch_mix, self._count_tendency, self._platoon_split]
        if "zone" in self._available:
            steps.append(self._zone_tendency)
        return [e for step in steps for e in step()]

    def run(self, name: str, args: dict) -> list[Evidence]:
        args = validate_tool_call(name, args)
        self._check_columns(name, args)
        if name == "drill_down":
            return self._drill_down(args)
        if name == "pitch_result":
            return self._pitch_result(args["pitch_type"])
        if name == "sequence_tendency":
            return self._sequence_tendency(args["previous_pitch"])
        return self._recent_change()

    def available_specs(self) -> list[dict]:
        specs = []
        for spec in copy.deepcopy(DRILL_TOOL_SPECS):
            name = spec["function"]["name"]
            if not TOOL_COLUMNS.get(name, set()) <= self._available:
                continue
            if name == "drill_down":
                props = spec["function"]["parameters"]["properties"]
                for arg, column in ARG_COLUMNS.items():
                    if column not in self._available:
                        del props[arg]
            specs.append(spec)
        return specs

    # ---- 공통 ----

    def _check_columns(self, name: str, args: dict) -> None:
        needed = set(TOOL_COLUMNS.get(name, set()))
        needed |= {ARG_COLUMNS[a] for a in args if a in ARG_COLUMNS}
        missing = needed - self._available
        if missing:
            raise ToolInputError(f"{name}에 필요한 열이 기록에 없음: {sorted(missing)}")

    def _evidence(self, tool, condition, metric, pitch_type, stats: dict) -> Evidence:
        self._count += 1
        return Evidence(f"E{self._count}", tool, condition, metric, pitch_type, **stats)

    def _shares(self, tool, condition, metric, sub: pd.Series, rest: pd.Series) -> list[Evidence]:
        """조건 안(sub)과 밖(rest)의 구종 비율. 한 번도 안 던진 구종도 0%로 남긴다."""
        if sub.empty:
            return []
        return [
            self._evidence(tool, condition, metric, t, compare_share(
                int((sub == t).sum()), len(sub), int((rest == t).sum()), len(rest)))
            for t in self._types
        ]

    def _split_shares(self, tool, condition, mask: pd.Series, frame=None) -> list[Evidence]:
        frame = self._df if frame is None else frame
        types = frame["pitch_type"]
        return self._shares(tool, condition, "pitch_share", types[mask], types[~mask])

    # ---- 기본 도구 ----

    def _pitch_mix(self) -> list[Evidence]:
        types = self._df["pitch_type"]
        out = self._shares("pitch_mix", "all", "pitch_share", types, types.iloc[0:0])
        if "speed_kmh" in self._available:
            out += self._speeds()
        return out

    def _speeds(self) -> list[Evidence]:
        speeds = self._df.dropna(subset=["speed_kmh"])
        out = []
        for t in self._types:
            sample = speeds.loc[speeds["pitch_type"] == t, "speed_kmh"]
            if sample.empty:
                continue
            stats = {"value": float(sample.mean()), "n": len(sample), "baseline": None, "diff": None,
                     "ci_low": None, "ci_high": None, "level": size_level(len(sample))}
            out.append(self._evidence("pitch_mix", "all", "speed_kmh", t, stats))
        return out

    def _count_tendency(self) -> list[Evidence]:
        out = []
        for group in DRILL_CONDITIONS["count_group"]:
            mask = self._df["count_group"] == group
            out += self._split_shares("count_tendency", f"count_group={group}", mask)
        return out

    def _platoon_split(self) -> list[Evidence]:
        out = []
        for stand in DRILL_CONDITIONS["batter_stand"]:
            mask = self._df["batter_stand"] == stand
            out += self._split_shares("platoon_split", f"batter_stand={stand}", mask)
        return out

    def _zone_tendency(self) -> list[Evidence]:
        frame = self._df.dropna(subset=["zone"])
        out = []
        for t in self._types:
            mine = frame.loc[frame["pitch_type"] == t, "zone"]
            others = frame.loc[frame["pitch_type"] != t, "zone"]
            for zone, hit in _top_zones(mine):
                stats = compare_share(hit, len(mine), int((others == zone).sum()), len(others))
                out.append(self._evidence("zone_tendency", f"zone={zone}", "zone_share", t, stats))
        return out

    # ---- 물어서 쓰는 도구 ----

    def _drill_down(self, args: dict) -> list[Evidence]:
        names = [a for a in DRILL_CONDITIONS if a in args]  # 입력 표의 순서대로
        columns = [ARG_FRAME_COLUMNS[a] for a in names]
        frame = self._df.dropna(subset=columns)
        mask = pd.Series(True, index=frame.index)
        for arg, column in zip(names, columns):
            mask &= frame[column] == args[arg]
        condition = "&".join(f"{a}={args[a]}" for a in names)
        return self._split_shares("drill_down", condition, mask, frame)

    def _recent_change(self) -> list[Evidence]:
        # 투수 본인의 마지막 날짜 기준. 파일 전체 기준이면 한 달 쉰 투수는 최근 공이 없다
        dates = self._df["game_date"]
        mask = dates > dates.max() - pd.Timedelta(days=RECENT_DAYS)
        return self._split_shares("recent_change", "period=recent", mask)

    def _sequence_tendency(self, previous: str) -> list[Evidence]:
        frame = self._df.dropna(subset=["at_bat_id", "pitch_no"]).sort_values(
            ["game_date", "at_bat_id", "pitch_no"])
        nxt = frame.groupby(["game_date", "at_bat_id"])[["pitch_type", "pitch_no"]].shift(-1)
        linked = nxt["pitch_no"] == frame["pitch_no"] + 1
        after, follower = frame["pitch_type"][linked], nxt["pitch_type"][linked]
        return self._shares("sequence_tendency", f"previous_pitch={previous}", "pitch_share",
                            follower[after == previous], follower[after != previous])

    def _pitch_result(self, pitch_type: str) -> list[Evidence]:
        frame = self._df.dropna(subset=["result"])
        mine = _result_counts(frame[frame["pitch_type"] == pitch_type]["result"])
        others = _result_counts(frame[frame["pitch_type"] != pitch_type]["result"])
        out = []
        for metric, (hit, n) in mine.items():
            if n:
                stats = compare_share(hit, n, *others[metric])
                out.append(self._evidence("pitch_result", "pitch=self", metric, pitch_type, stats))
        return out


def _with_derived_columns(df: pd.DataFrame, available: set[str]) -> pd.DataFrame:
    df["count_group"] = [count_group(b, s) for b, s in zip(df["balls"], df["strikes"])]
    if "runners" in available:
        df["runners_key"] = df["runners"].map(RUNNER_KEYS)
    if "inning" in available:
        bins = pd.cut(df["inning"].astype("float64"), INNING_BINS, labels=DRILL_CONDITIONS["inning_group"])
        df["inning_group"] = bins.astype("object")  # 0 이하는 비어 있는 값으로 남는다
    return df


def _top_zones(zones: pd.Series) -> list[tuple[int, int]]:
    """많이 던진 코스 상위 몇 곳. 같으면 번호가 작은 코스가 먼저라 결과가 늘 같다."""
    counts = [(int(z), int(c)) for z, c in zones.value_counts().items()]
    return sorted(counts, key=lambda zc: (-zc[1], zc[0]))[:TOP_ZONES]


def _result_counts(results: pd.Series) -> dict[str, tuple[int, int]]:
    swings = int(results.isin(SWING_RESULTS).sum())
    return {
        "whiff_rate": (int((results == "헛스윙").sum()), swings),
        "hit_rate": (int(results.isin(HIT_RESULTS).sum()), len(results)),
        "xbh_rate": (int((results == "장타").sum()), len(results)),
    }
