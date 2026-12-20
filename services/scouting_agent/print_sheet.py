"""A4 인쇄용 표 데이터. 계산만 하고 그리기는 ui/print_sheet.py가 한다.

상대 분석용은 줄 안의 공을 줄 밖의 공과 비교하고, 피드백용은 고른 날(오늘)을
그 앞의 모든 날(평소)과 비교한다. LLM은 쓰지 않는다.
"""

import math
from dataclasses import dataclass

import pandas as pd

from services.scouting_agent.evidence import MIN_N, SOLID_N, Z_95, _is_clear_gap, compare_share
from services.scouting_agent.pitch_log import PitchLog, count_group
from services.scouting_service import pitch_label_kr

OTHER = "OTHER"
MAX_COLUMNS = 6

COUNT_ROWS = [("first", "초구"), ("ahead", "유리할 때"), ("behind", "불리할 때"),
              ("even", "같은 카운트"), ("two_strikes", "2스트라이크")]
STAND_ROWS = [("L", "좌타"), ("R", "우타")]
MAX_SUMMARY = 3


class SheetError(ValueError):
    """종이를 만들 수 없는 이유. 문장을 사용자에게 그대로 보여준다."""


@dataclass(frozen=True)
class Cell:
    value: float | None
    base: float | None
    mark: str  # strong, weak, none, dim


@dataclass(frozen=True)
class Row:
    label: str
    n: int
    base_n: int
    cells: dict[str, Cell]


@dataclass(frozen=True)
class MixRow:
    pitch: str
    share: float
    base_share: float | None
    speed: float | None
    speed_n: int
    base_speed: float | None


@dataclass(frozen=True)
class Sheet:
    kind: str  # scout, feedback
    pitcher: str
    columns: list[str]
    count_rows: list[Row]
    stand_rows: list[Row]
    mix_rows: list[MixRow]
    has_speed: bool
    total: int
    base_total: int  # 피드백용 평소 공 수. 상대 분석용은 0
    period: str
    base_games: int  # 피드백용은 평소 경기 수, 상대 분석용은 전체 경기 수
    summary: list[str]


def _adjusted_excludes_zero(hit: int, n: int, base_hit: int, base_n: int) -> bool:
    # Agresti-Caffo: 양쪽에 성공 1, 실패 1을 더한다. 한쪽이 0%나 100%일 때 Wald 구간이
    # 폭 0으로 줄어 작은 차이를 뚜렷하다고 보는 것을 막는다
    p1, p2 = (hit + 1) / (n + 2), (base_hit + 1) / (base_n + 2)
    half = Z_95 * math.sqrt(p1 * (1 - p1) / (n + 2) + p2 * (1 - p2) / (base_n + 2))
    return abs(p1 - p2) > half


def mark_cell(hit: int, n: int, base_hit: int, base_n: int, solid_n: int, adjust: bool = False) -> str:
    """adjust=True(피드백용)는 보정한 구간을 쓴다. 상대 분석용은 1단계 리포트와 같은 식을 쓴다."""
    if n < MIN_N or base_n < MIN_N:
        return "dim"
    if not _is_clear_gap(hit, n, base_hit, base_n):
        return "none"
    if adjust:
        excludes_zero = _adjusted_excludes_zero(hit, n, base_hit, base_n)
    else:
        result = compare_share(hit, n, base_hit, base_n)
        excludes_zero = result["ci_low"] > 0 or result["ci_high"] < 0
    return "strong" if n >= solid_n and excludes_zero else "weak"


def _pitcher_frame(log: PitchLog, pitcher: str) -> pd.DataFrame:
    df = log.df[log.df["pitcher"] == pitcher]
    if df.empty:
        raise SheetError(f"기록에 없는 투수입니다: {pitcher}")
    df = df.copy()  # 원본 표는 건드리지 않는다
    df["day"] = df["game_date"].dt.strftime("%Y-%m-%d")
    df["group"] = [count_group(int(b), int(s)) for b, s in zip(df["balls"], df["strikes"])]
    return df


def game_dates(log: PitchLog, pitcher: str) -> list[str]:
    return sorted(_pitcher_frame(log, pitcher)["day"].unique())


def _columns(df: pd.DataFrame) -> list[str]:
    counts = df["pitch_type"].value_counts()
    named = sorted((p for p in counts.index if p != OTHER), key=lambda p: (-counts[p], p))
    has_other = OTHER in counts.index
    if len(named) + has_other > MAX_COLUMNS:
        named, has_other = named[:MAX_COLUMNS - 1], True
    return named + [OTHER] if has_other else named


def _with_column(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    df = df.copy()
    df["col"] = [p if p in columns else OTHER for p in df["pitch_type"]]
    return df


def _row(label: str, inside: pd.DataFrame, base: pd.DataFrame,
         columns: list[str], solid_n: int, adjust: bool = False) -> Row:
    n, base_n = len(inside), len(base)
    cells = {}
    for col in columns:
        hit = int((inside["col"] == col).sum())
        base_hit = int((base["col"] == col).sum())
        if col == OTHER:
            mark = "dim" if n < MIN_N or base_n < MIN_N else "none"
        else:
            mark = mark_cell(hit, n, base_hit, base_n, solid_n, adjust)
        cells[col] = Cell(hit / n if n else None, base_hit / base_n if base_n else None, mark)
    return Row(label, n, base_n, cells)


def _speed(df: pd.DataFrame, has_speed: bool) -> tuple[float | None, int]:
    if not has_speed:
        return None, 0
    speeds = df["speed_kmh"].dropna()
    return (float(speeds.mean()) if len(speeds) else None), len(speeds)


def _mix_rows(today: pd.DataFrame, usual: pd.DataFrame | None,
              columns: list[str], has_speed: bool) -> list[MixRow]:
    rows = []
    for col in columns:
        mine = today[today["col"] == col]
        speed, speed_n = _speed(mine, has_speed)
        base_share = base_speed = None
        if usual is not None:
            theirs = usual[usual["col"] == col]
            base_share = len(theirs) / len(usual)
            base_speed = _speed(theirs, has_speed)[0]
        rows.append(MixRow(col, len(mine) / len(today), base_share, speed, speed_n, base_speed))
    return rows


def _josa(word: str, with_final: str, without_final: str) -> str:
    last = word[-1]
    has_final = "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 != 0
    return word + (with_final if has_final else without_final)


def _pct(value: float) -> str:
    return f"{round(value * 100)}%"


def _pitch_name(code: str) -> str:
    return "기타" if code == OTHER else pitch_label_kr(code)


def _strong_cells(rows: list[Row]) -> list[tuple[Row, str, Cell]]:
    found = [(r, col, c) for r in rows for col, c in r.cells.items() if c.mark == "strong"]
    found.sort(key=lambda item: -abs(item[2].value - item[2].base))
    return found[:MAX_SUMMARY]


def _feedback_summary(rows: list[Row], total: int) -> list[str]:
    lines = []
    for r, col, c in _strong_cells(rows):
        more = "많았음" if c.value > c.base else "적었음"
        lines.append(f"{r.label} {_josa(_pitch_name(col), '이', '가')} 평소보다 {more} "
                     f"(오늘 {_pct(c.value)}, 평소 {_pct(c.base)})")
    return lines or [f"평소와 뚜렷하게 다른 점은 없음. 오늘 공이 {total}구라 작은 차이는 가려내기 어려움"]


def _scout_summary(count_rows: list[Row], stand_rows: list[Row]) -> list[str]:
    other_side = {"좌타": "우타", "우타": "좌타"}
    lines = []
    for r, col, c in _strong_cells(count_rows + stand_rows):
        if r.label in other_side:
            where, compare = f"{r.label}에게는", other_side[r.label]
        else:
            where, compare = f"{r.label}에는", "다른 카운트"
        more = "많음" if c.value > c.base else "적음"
        lines.append(f"{where} {_josa(_pitch_name(col), '이', '가')} {compare}보다 {more} "
                     f"({_pct(c.value)}, {compare} {_pct(c.base)})")
    return lines or ["뚜렷한 차이는 없음"]


def build_scout_sheet(log: PitchLog, pitcher: str) -> Sheet:
    df = _pitcher_frame(log, pitcher)
    columns = _columns(df)
    df = _with_column(df, columns)
    has_speed = "speed_kmh" in log.available
    count_rows = [_row(label, df[df["group"] == g], df[df["group"] != g], columns, SOLID_N)
                  for g, label in COUNT_ROWS]
    stand_rows = [_row(label, df[df["batter_stand"] == s], df[df["batter_stand"] != s],
                       columns, SOLID_N) for s, label in STAND_ROWS]
    days = sorted(df["day"].unique())
    period = days[0] if len(days) == 1 else f"{days[0]} ~ {days[-1]}"
    return Sheet("scout", pitcher, columns, count_rows, stand_rows,
                 _mix_rows(df, None, columns, has_speed), has_speed, len(df), 0, period,
                 len(days), _scout_summary(count_rows, stand_rows))


def build_feedback_sheet(log: PitchLog, pitcher: str, day: str) -> Sheet:
    df = _pitcher_frame(log, pitcher)
    if day not in set(df["day"]):
        raise SheetError(f"{day}에는 이 투수의 기록이 없습니다.")
    df = df[df["day"] <= day]
    usual_days = sorted(d for d in df["day"].unique() if d < day)
    if not usual_days:
        raise SheetError("앞선 경기 기록이 없어 평소와 비교할 수 없습니다. 상대 분석용은 만들 수 있습니다.")
    columns = _columns(df)
    df = _with_column(df, columns)
    today, usual = df[df["day"] == day], df[df["day"] < day]
    if len(usual) < MIN_N:
        raise SheetError(f"평소 기록이 {MIN_N}구보다 적어({len(usual)}구) 비교할 수 없습니다.")
    has_speed = "speed_kmh" in log.available
    count_rows = [_row(label, today[today["group"] == g], usual[usual["group"] == g], columns, MIN_N,
                       adjust=True)
                  for g, label in COUNT_ROWS]
    stand_rows = [_row(label, today[today["batter_stand"] == s], usual[usual["batter_stand"] == s],
                       columns, MIN_N, adjust=True) for s, label in STAND_ROWS]
    return Sheet("feedback", pitcher, columns, count_rows, stand_rows,
                 _mix_rows(today, usual, columns, has_speed), has_speed, len(today), len(usual),
                 day, len(usual_days), _feedback_summary(count_rows + stand_rows, len(today)))
