"""코치가 올린 투구 기록 파일(CSV/xlsx)을 표 하나로 읽고 검사한다.

파일은 한 번 읽고 버린다. 저장하거나 로그에 남기지 않는다.
"""

import csv
import io
import math
import os
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from services.coach_agent import PITCH_KR_ALIASES
from services.scouting_service import PITCH_LABEL_KR

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_LINES = 50_000
MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_SCANNED_ROWS = 1_048_576  # 엑셀 한 시트의 최대 줄 수
MAX_INT = 2_147_483_647
MAX_PROBLEMS = 10

PITCH_CODES = set(PITCH_LABEL_KR)
KNOWN_PITCH_NAMES = {**{name: code for code, name in PITCH_LABEL_KR.items()}, **PITCH_KR_ALIASES}
RESULTS = {"볼", "루킹", "헛스윙", "파울", "아웃", "안타", "장타", "사구"}
STANDS = {"좌": "L", "L": "L", "우": "R", "R": "R"}
RUNNERS = {"있음", "없음"}
_TIME = r"(?:(?:\s+|T)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?)?"
DATE_PATTERNS = [
    re.compile(r"^(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*\.?" + _TIME + "$"),
    re.compile(r"^(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일" + _TIME + "$"),
]
INT_PATTERN = re.compile(r"^([+-]?\d+)(?:\.0+)?$")


class PitchLogError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class PitchLog:
    df: pd.DataFrame
    unknown_pitches: list[str]
    available: set[str]


def count_group(balls: int, strikes: int) -> str:
    if strikes == 2:
        return "two_strikes"
    if balls == 0 and strikes == 0:
        return "first"
    if strikes > balls:
        return "ahead"
    if balls > strikes:
        return "behind"
    return "even"


# ---- 칸 하나를 검사하는 함수들. 잘못되면 ValueError(코치가 읽을 설명)를 낸다 ----

def _int_in(low: int, high: int):
    def parse(text: str) -> int:
        match = INT_PATTERN.match(text)
        if not match:
            raise ValueError("정수로 적어주세요")
        value = int(match.group(1))  # float을 거치면 긴 숫자가 깎인다
        if not low <= value <= high:
            raise ValueError(f"{low}~{high} 사이여야 합니다")
        return value
    return parse


_any_int = _int_in(0, MAX_INT)


def _number(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise ValueError("숫자로 적어주세요") from None
    if not math.isfinite(value):
        raise ValueError("숫자로 적어주세요")
    return value


def _text(text: str) -> str:
    return text


def _date(text: str) -> pd.Timestamp:
    for pattern in DATE_PATTERNS:
        match = pattern.match(text)
        if match:
            break
    else:
        raise ValueError("연도가 있는 날짜(예: 2026-05-03)로 적어주세요")
    try:
        return pd.Timestamp(date(*(int(g) for g in match.groups())))
    except ValueError:
        raise ValueError("없는 날짜입니다") from None


def _one_of(allowed: set[str]):
    def parse(text: str) -> str:
        if text not in allowed:
            raise ValueError("사용할 수 있는 값: " + ", ".join(sorted(allowed)))
        return text
    return parse


def _stand(text: str) -> str:
    key = text.upper()
    if key not in STANDS:
        raise ValueError("좌, 우, L, R 중 하나로 적어주세요")
    return STANDS[key]


# (내부 이름, 엑셀 제목, 필수 여부, 검사 함수, 표 자료형)
COLUMNS = [
    ("game_date", "날짜", True, _date, None),
    ("pitcher", "투수", True, _text, None),
    ("batter_stand", "타자 좌우", True, _stand, None),
    ("balls", "볼", True, _int_in(0, 3), "int64"),
    ("strikes", "스트라이크", True, _int_in(0, 2), "int64"),
    ("pitch_type", "구종", True, None, None),
    ("at_bat_id", "타석 번호", False, _any_int, "Int64"),
    ("pitch_no", "공 순서", False, _any_int, "Int64"),
    ("zone", "코스", False, _int_in(0, 9), "Int64"),
    ("result", "결과", False, _one_of(RESULTS), None),
    ("speed_kmh", "구속", False, _number, "float64"),
    ("inning", "이닝", False, _any_int, "Int64"),
    ("runners", "주자", False, _one_of(RUNNERS), None),
]
OPTIONAL_NAMES = {name for name, _, required, _, _ in COLUMNS if not required}

HOW_TO_WRITE = [
    ("날짜", "필수", "연도가 있는 날짜. 예: 2026-05-03"),
    ("투수", "필수", "투수 이름"),
    ("타자 좌우", "필수", "좌, 우, L, R 중 하나"),
    ("볼", "필수", "0~3 사이 정수"),
    ("스트라이크", "필수", "0~2 사이 정수"),
    ("구종", "필수", "직구, 슬라이더, 커브 같은 이름이나 FF, SL 같은 코드. 모르는 이름은 올린 뒤 직접 맞출 수 있음"),
    ("타석 번호", "선택", "정수. 같은 날짜, 같은 투수 안에서 타석마다 다르게"),
    ("공 순서", "선택", "정수. 타석 안에서 몇 번째 공인지"),
    ("코스", "선택", "1~9, 스트라이크존 바깥은 0. 포수가 보는 방향으로 왼쪽 위가 1"),
    ("결과", "선택", "볼, 루킹, 헛스윙, 파울, 아웃, 안타, 장타, 사구 중 하나"),
    ("구속", "선택", "숫자(km/h)"),
    ("이닝", "선택", "정수"),
    ("주자", "선택", "있음 또는 없음"),
    ("", "", "선택 열은 비워도 됨. 값이 하나도 없는 열은 그 열이 필요한 분석만 빠짐"),
]


# ---- 파일 읽기 ----

def _check_file(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".csv", ".xlsx"):
        raise PitchLogError(["csv나 xlsx 파일만 올릴 수 있습니다"])
    if not os.path.isfile(path):
        raise PitchLogError(["파일을 찾을 수 없습니다"])
    size = os.path.getsize(path)
    if size == 0:
        raise PitchLogError(["파일이 비어 있습니다"])
    if size > MAX_FILE_BYTES:
        raise PitchLogError(["파일이 너무 큽니다. 5MB 이하로 올려주세요"])
    return ext


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _iter_csv_rows(path: str):
    with open(path, "rb") as f:
        raw = f.read()
    for encoding in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise PitchLogError(["글자 인코딩을 읽을 수 없습니다. UTF-8이나 CP949(엑셀 기본 CSV)로 저장해주세요"])
    try:
        for row in csv.reader(io.StringIO(text)):
            yield [_cell_text(c) for c in row]
    except csv.Error:
        raise PitchLogError(["CSV 파일을 읽을 수 없습니다. 칸 하나가 너무 길거나 따옴표가 맞지 않습니다"]) from None


def _iter_xlsx_rows(path: str):
    try:
        with zipfile.ZipFile(path) as z:
            total = sum(info.file_size for info in z.infolist())
    except zipfile.BadZipFile:
        raise PitchLogError(["xlsx 파일을 읽을 수 없습니다. 파일이 깨졌거나 엑셀 파일이 아닙니다"]) from None
    if total > MAX_UNCOMPRESSED_BYTES:
        raise PitchLogError(["파일이 너무 큽니다. 압축을 풀면 50MB를 넘습니다"])
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            for row in wb.worksheets[0].iter_rows(values_only=True):
                yield [_cell_text(c) for c in row]
        finally:
            wb.close()
    except PitchLogError:
        raise
    except Exception:  # openpyxl이 깨진 파일마다 다른 예외를 내서 한 곳에서 묶는다
        raise PitchLogError(["xlsx 파일을 읽을 수 없습니다. 파일이 깨졌거나 엑셀 파일이 아닙니다"]) from None


def _read_rows(path: str, ext: str) -> list[tuple[int, list[str]]]:
    """빈 줄은 버리고 (줄 번호, 칸들)만 모은다. 줄 번호는 파일 기준이다."""
    rows = _iter_csv_rows(path) if ext == ".csv" else _iter_xlsx_rows(path)
    kept = []
    for line, row in enumerate(rows, start=1):
        if any(row):
            if line > MAX_SCANNED_ROWS or len(kept) >= MAX_LINES:
                raise PitchLogError([f"줄이 너무 많습니다. {MAX_LINES:,}줄 이하로 올려주세요"])
            kept.append((line, row))
        elif line > MAX_SCANNED_ROWS:
            break
    return kept


# ---- 표 만들기 ----

def _find_columns(header: list[str]) -> dict[str, int]:
    titles = [h.strip() for h in header]
    problems, found = [], {}
    for name, title, required, _, _ in COLUMNS:
        count = titles.count(title)
        if count > 1:
            problems.append(f"'{title}' 열이 {count}번 있습니다. 하나만 남겨주세요")
        elif count == 1:
            found[name] = titles.index(title)
        elif required:
            problems.append(f"필수 열 '{title}'이(가) 없습니다")
    if problems:
        raise PitchLogError(problems[:MAX_PROBLEMS])
    return found


def _pitch_parser(names: dict[str, str], unknown: list[str]):
    def parse(text: str) -> str:
        if text in names:
            return names[text]
        if text.upper() in PITCH_CODES:
            return text.upper()
        if text in KNOWN_PITCH_NAMES:
            return KNOWN_PITCH_NAMES[text]
        if text not in unknown:
            unknown.append(text)
        return text
    return parse


def _parse_row(line: int, row: list[str], found: dict[str, int], parsers: dict, problems: list[str]) -> dict:
    record = {}
    for name, title, required, _, _ in COLUMNS:
        if name not in found:
            continue
        index = found[name]
        text = row[index] if index < len(row) else ""
        if not text:
            if required:
                problems.append(f"{line}번째 줄 '{title}': 비어 있습니다")
            record[name] = None
            continue
        try:
            record[name] = parsers[name](text)
        except ValueError as e:
            problems.append(f"{line}번째 줄 '{title}': {e} (적힌 값: {text})")
            record[name] = None
    return record


def _build_frame(records: list[dict], found: dict[str, int]) -> pd.DataFrame:
    df = pd.DataFrame(records, columns=[name for name, *_ in COLUMNS if name in found])
    for name, _, _, _, dtype in COLUMNS:
        if name in df.columns and dtype:
            df[name] = df[name].astype(dtype)
    return df


def load_pitch_log(path: str, pitch_names: dict[str, str] | None = None) -> PitchLog:
    ext = _check_file(path)
    rows = _read_rows(path, ext)
    if not rows or rows[0][0] != 1:
        raise PitchLogError(["첫 줄에 열 제목이 없습니다"])
    found = _find_columns(rows[0][1])

    unknown: list[str] = []
    parsers = {name: parse for name, _, _, parse, _ in COLUMNS}
    parsers["pitch_type"] = _pitch_parser(pitch_names or {}, unknown)
    problems: list[str] = []
    records = []
    for line, row in rows[1:]:
        records.append(_parse_row(line, row, found, parsers, problems))
        if len(problems) >= MAX_PROBLEMS:
            raise PitchLogError(problems[:MAX_PROBLEMS])
    if problems:
        raise PitchLogError(problems)
    if not records:
        raise PitchLogError(["기록이 한 줄도 없습니다"])

    df = _build_frame(records, found)
    available = {n for n in OPTIONAL_NAMES if n in df.columns and df[n].notna().any()}
    return PitchLog(df=df, unknown_pitches=unknown, available=available)


# ---- 양식 ----

def write_template(path: str) -> None:
    wb = Workbook()
    sheet = wb.active
    sheet.title = "기록"
    sheet.append([title for _, title, *_ in COLUMNS])
    required_fill = PatternFill("solid", fgColor="FFF2CC")
    for cell, (_, _, required, _, _) in zip(sheet[1], COLUMNS):
        cell.font = Font(bold=True)
        if required:
            cell.fill = required_fill
        sheet.column_dimensions[cell.column_letter].width = 14
    guide = wb.create_sheet("작성 방법")
    guide.append(["열 제목", "필수 여부", "적는 방법"])
    for row in HOW_TO_WRITE:
        guide.append(list(row))
    guide.append(["", "", "노란색 열 제목은 꼭 채워야 하는 열"])
    guide.column_dimensions["A"].width = 14
    guide.column_dimensions["C"].width = 80
    wb.save(path)
