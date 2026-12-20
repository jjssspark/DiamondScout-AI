import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from services.scouting_agent import pitch_log
from services.scouting_agent.pitch_log import PitchLogError, count_group, load_pitch_log, write_template

HEADER = ["날짜", "투수", "타자 좌우", "볼", "스트라이크", "구종"]


def write_csv(tmp_path, rows, header=HEADER, name="a.csv", encoding="utf-8-sig"):
    lines = [",".join(header)] + [",".join(str(c) for c in r) for r in rows]
    path = tmp_path / name
    path.write_bytes(("\n".join(lines) + "\n").encode(encoding))
    return str(path)


def write_xlsx(tmp_path, rows, header=HEADER, name="a.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    path = tmp_path / name
    wb.save(path)
    return str(path)


@pytest.fixture
def csv_with(tmp_path):
    def make(date=None, balls=None, pitch=None, stand=None, strikes=None):
        n = max(len(x) for x in (date, balls, pitch, stand, strikes) if x is not None) if any(
            x is not None for x in (date, balls, pitch, stand, strikes)) else 1

        def col(v, default):
            v = v or [default]
            return (v + [v[-1]] * n)[:n]
        rows = zip(col(date, "2026-05-03"), ["김투수"] * n, col(stand, "좌"), col(balls, 0),
                   col(strikes, 0), col(pitch, "직구"))
        return write_csv(tmp_path, rows)
    return make


def problems_of(path, **kw):
    with pytest.raises(PitchLogError) as exc:
        load_pitch_log(path, **kw)
    return exc.value.problems


def test_reads_cp949_csv(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("날짜,투수,타자 좌우,볼,스트라이크,구종\n2026-05-03,김투수,좌,1,2,직구\n".encode("cp949"))
    log = load_pitch_log(str(path))
    assert log.df.loc[0, "pitch_type"] == "FF"
    assert log.df.loc[0, "batter_stand"] == "L"
    assert "zone" not in log.available


def test_reports_row_number(csv_with):
    with pytest.raises(PitchLogError) as exc:
        load_pitch_log(csv_with(balls=[1, 5]))
    assert "3번째 줄" in exc.value.problems[0]


def test_unknown_pitch_is_returned_then_mapped(csv_with):
    path = csv_with(pitch=["마구"])
    assert load_pitch_log(path).unknown_pitches == ["마구"]
    assert load_pitch_log(path, {"마구": "OTHER"}).unknown_pitches == []


def test_date_without_year_is_rejected(csv_with):
    with pytest.raises(PitchLogError):
        load_pitch_log(csv_with(date=["5/3"]))


@pytest.mark.parametrize("b,s,g", [(0, 0, "first"), (0, 1, "ahead"), (2, 1, "behind"), (1, 1, "even"), (3, 2, "two_strikes")])
def test_count_group(b, s, g):
    assert count_group(b, s) == g


def test_unknown_pitches_unique_in_order_and_left_as_written(csv_with):
    path = csv_with(pitch=["마구", "직구", "비밀구", "마구"])
    log = load_pitch_log(path)
    assert log.unknown_pitches == ["마구", "비밀구"]
    assert list(log.df["pitch_type"]) == ["마구", "FF", "비밀구", "마구"]


def test_pitch_codes_are_case_insensitive_and_trimmed(csv_with):
    log = load_pitch_log(csv_with(pitch=["ff", " sl ", "Ch", "  직구  "]))
    assert list(log.df["pitch_type"]) == ["FF", "SL", "CH", "FF"]
    assert log.unknown_pitches == []


def test_label_names_also_accepted(csv_with):
    log = load_pitch_log(csv_with(pitch=["포심 패스트볼", "기타 구종"]))
    assert list(log.df["pitch_type"]) == ["FF", "OTHER"]


def test_text_cells_are_trimmed(csv_with):
    log = load_pitch_log(csv_with(stand=[" 우 "]))
    assert log.df.loc[0, "batter_stand"] == "R"
    assert log.df.loc[0, "pitcher"] == "김투수"


def test_header_spaces_are_ignored(tmp_path):
    path = write_csv(tmp_path, [["2026-05-03", "김투수", "L", 0, 0, "FF"]],
                     header=[" 날짜 ", "투수 ", " 타자 좌우", "볼", "스트라이크", "구종"])
    assert len(load_pitch_log(path).df) == 1


@pytest.mark.parametrize("raw,expected", [("좌", "L"), ("우", "R"), ("L", "L"), ("r", "R")])
def test_batter_stand_values(csv_with, raw, expected):
    assert load_pitch_log(csv_with(stand=[raw])).df.loc[0, "batter_stand"] == expected


def test_bad_batter_stand_is_error(csv_with):
    assert "타자 좌우" in problems_of(csv_with(stand=["양"]))[0]


def test_missing_required_column_is_named(tmp_path):
    path = write_csv(tmp_path, [["2026-05-03", "김투수", "L", 0, 0]], header=HEADER[:-1])
    problems = problems_of(path)
    assert "구종" in problems[0]


def test_blank_required_cell_is_error_with_line_and_column(tmp_path):
    path = write_csv(tmp_path, [["2026-05-03", "", "L", 0, 0, "FF"]])
    assert "2번째 줄" in problems_of(path)[0] and "투수" in problems_of(path)[0]


def test_strikes_over_two_is_error(csv_with):
    assert "스트라이크" in problems_of(csv_with(strikes=[3]))[0]


def test_whole_number_float_ok_but_fraction_not(tmp_path):
    ok = write_csv(tmp_path, [["2026-05-03", "김투수", "L", "2.0", "1.0", "FF"]])
    assert load_pitch_log(ok).df.loc[0, "balls"] == 2
    bad = write_csv(tmp_path, [["2026-05-03", "김투수", "L", "2.5", "1", "FF"]], name="b.csv")
    assert "볼" in problems_of(bad)[0]


def test_date_formats_and_invalid_date(csv_with):
    log = load_pitch_log(csv_with(date=["2026-05-03", "2026/5/4", "2026.05.05"]))
    assert [d.day for d in log.df["game_date"]] == [3, 4, 5]
    assert "날짜" in problems_of(csv_with(date=["2026-13-45"]))[0]


def test_problems_capped_at_ten(csv_with):
    problems = problems_of(csv_with(balls=[9] * 30))
    assert len(problems) == 10


def test_optional_columns_available_only_with_values(tmp_path):
    header = HEADER + ["코스", "결과", "구속", "주자"]
    rows = [["2026-05-03", "김투수", "L", 0, 0, "FF", 5, "", 148.5, ""],
            ["2026-05-03", "김투수", "R", 1, 0, "FF", "", "", "", ""]]
    log = load_pitch_log(write_csv(tmp_path, rows, header=header))
    assert log.available == {"zone", "speed_kmh"}
    assert log.df.loc[0, "zone"] == 5
    assert log.df.loc[0, "speed_kmh"] == 148.5
    assert "inning" not in log.df.columns


def test_bad_optional_value_is_error(tmp_path):
    header = HEADER + ["코스", "결과", "주자"]
    row = ["2026-05-03", "김투수", "L", 0, 0, "FF"]
    assert "코스" in problems_of(write_csv(tmp_path, [row + [10, "", ""]], header=header))[0]
    assert "결과" in problems_of(write_csv(tmp_path, [row + ["", "도루", ""]], header=header, name="b.csv"))[0]
    assert "주자" in problems_of(write_csv(tmp_path, [row + ["", "", "모름"]], header=header, name="c.csv"))[0]


def test_all_optional_columns_parse(tmp_path):
    header = HEADER + ["타석 번호", "공 순서", "코스", "결과", "구속", "이닝", "주자"]
    row = ["2026-05-03", "김투수", "L", 0, 0, "FF", 1, 2, 0, "헛스윙", 150, 3, "있음"]
    log = load_pitch_log(write_csv(tmp_path, [row], header=header))
    assert log.available == {"at_bat_id", "pitch_no", "zone", "result", "speed_kmh", "inning", "runners"}
    assert log.df.loc[0, "result"] == "헛스윙"
    assert log.df.loc[0, "runners"] == "있음"


def test_blank_lines_are_skipped_but_line_numbers_kept(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("날짜,투수,타자 좌우,볼,스트라이크,구종\n2026-05-03,김투수,L,0,0,FF\n,,,,,\n"
                    "2026-05-03,김투수,L,7,0,FF\n", encoding="utf-8")
    assert "4번째 줄" in problems_of(str(path))[0]


def test_empty_and_header_only_files(tmp_path):
    empty = tmp_path / "e.csv"
    empty.write_bytes(b"")
    assert "비어" in problems_of(str(empty))[0]
    assert "기록" in problems_of(write_csv(tmp_path, [], name="h.csv"))[0]


def test_unreadable_encoding(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"\xff\xfe\x00\x81\x81\x81\n\x82\x82")
    assert "인코딩" in problems_of(str(path))[0]


def test_corrupt_xlsx(tmp_path):
    path = tmp_path / "a.xlsx"
    path.write_bytes(b"this is not a zip")
    assert "읽" in problems_of(str(path))[0]


def test_unsupported_extension_and_missing_file(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("x")
    assert "csv" in problems_of(str(path))[0]
    assert "찾" in problems_of(str(tmp_path / "none.csv"))[0]


def test_size_limit(tmp_path, monkeypatch):
    path = write_csv(tmp_path, [["2026-05-03", "김투수", "L", 0, 0, "FF"]])
    monkeypatch.setattr(pitch_log, "MAX_FILE_BYTES", 10)
    assert "너무 큽니다" in problems_of(path)[0]


def test_row_limit(tmp_path, monkeypatch):
    rows = [["2026-05-03", "김투수", "L", 0, 0, "FF"]] * 5
    monkeypatch.setattr(pitch_log, "MAX_LINES", 4)
    assert "줄" in problems_of(write_csv(tmp_path, rows))[0]
    monkeypatch.setattr(pitch_log, "MAX_LINES", 6)
    assert len(load_pitch_log(write_csv(tmp_path, rows, name="b.csv")).df) == 5


def test_xlsx_with_excel_numbers_and_dates(tmp_path):
    import datetime
    path = write_xlsx(tmp_path, [[datetime.datetime(2026, 5, 3), "김투수", "우", 2.0, 1.0, "slider"]])
    log = load_pitch_log(path)
    assert log.df.loc[0, "balls"] == 2 and log.df.loc[0, "game_date"].day == 3
    assert log.unknown_pitches == ["slider"]


def test_template_layout(tmp_path):
    path = str(tmp_path / "t.xlsx")
    write_template(path)
    wb = load_workbook(path)
    first, second = wb.worksheets[0], wb.worksheets[1]
    assert [c.value for c in first[1]] == ["날짜", "투수", "타자 좌우", "볼", "스트라이크", "구종", "타석 번호",
                                           "공 순서", "코스", "결과", "구속", "이닝", "주자"]
    assert first.max_row == 1
    assert first["A1"].fill.fgColor.rgb != first["G1"].fill.fgColor.rgb
    assert second.title == "작성 방법"
    assert second.max_row > 5


def test_template_round_trip(tmp_path):
    path = str(tmp_path / "t.xlsx")
    write_template(path)
    assert "기록" in problems_of(path)[0]
    wb = load_workbook(path)
    wb.worksheets[0].append(["2026-05-03", "김투수", "좌", 1, 2, "직구", 3, 4, 5, "헛스윙", 147, 2, "없음"])
    wb.save(path)
    log = load_pitch_log(path)
    assert len(log.df) == 1 and log.df.loc[0, "pitch_type"] == "FF"
    assert len(log.available) == 7


# ---- 보완 라운드 1 ----

import zipfile  # noqa: E402

GOOD = ["2026-05-03", "김투수", "L", 0, 0, "FF"]


def test_zip_uncompressed_size_over_cap_is_rejected(tmp_path, monkeypatch):
    path = write_xlsx(tmp_path, [GOOD])
    monkeypatch.setattr(pitch_log, "MAX_UNCOMPRESSED_BYTES", 100)
    assert "너무 큽니다" in problems_of(path)[0]


def test_real_zip_bomb_like_file_is_rejected(tmp_path):
    path = tmp_path / "a.xlsx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/big.xml", b"0" * (60 * 1024 * 1024))
    assert path.stat().st_size < pitch_log.MAX_FILE_BYTES
    assert "너무 큽니다" in problems_of(str(path))[0]


def test_xlsx_with_many_formatted_blank_rows_loads(tmp_path, monkeypatch):
    from openpyxl.styles import PatternFill
    wb = Workbook()
    ws = wb.active
    ws.append(HEADER)
    ws.append(GOOD)
    ws.append(GOOD)
    for r in range(4, 2004):
        ws.cell(row=r, column=1).fill = PatternFill("solid", fgColor="EEEEEE")
    path = str(tmp_path / "f.xlsx")
    wb.save(path)
    monkeypatch.setattr(pitch_log, "MAX_LINES", 10)
    assert len(load_pitch_log(path).df) == 2


def test_xlsx_line_numbers_survive_blank_rows(tmp_path):
    path = write_xlsx(tmp_path, [GOOD, [None] * 6, ["2026-05-03", "김투수", "L", 9, 0, "FF"]])
    assert "4번째 줄" in problems_of(path)[0]


def test_blank_csv_lines_do_not_count_toward_limit(tmp_path, monkeypatch):
    path = tmp_path / "a.csv"
    path.write_text(",".join(HEADER) + "\n" + "2026-05-03,김투수,L,0,0,FF\n" + ",,,,,\n" * 50, encoding="utf-8")
    monkeypatch.setattr(pitch_log, "MAX_LINES", 5)
    assert len(load_pitch_log(str(path)).df) == 1


@pytest.mark.parametrize("value", ["99999999999999999999", "2147483648", "-1", "1.5", "abc"])
@pytest.mark.parametrize("title", ["타석 번호", "공 순서", "이닝"])
def test_bad_large_or_negative_ints_are_ordinary_problems(tmp_path, title, value):
    path = write_csv(tmp_path, [GOOD + [value]], header=HEADER + [title])
    problem = problems_of(path)[0]
    assert "2번째 줄" in problem and title in problem


def test_int_max_and_trailing_zero_accepted(tmp_path):
    path = write_csv(tmp_path, [GOOD + ["2147483647", "3.0"]], header=HEADER + ["타석 번호", "이닝"])
    df = load_pitch_log(path).df
    assert df.loc[0, "at_bat_id"] == 2147483647 and df.loc[0, "inning"] == 3


def test_oversized_csv_field_becomes_pitch_log_error(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text(",".join(HEADER) + "\n2026-05-03," + "x" * 200_000 + ",L,0,0,FF\n", encoding="utf-8")
    assert "읽" in problems_of(str(path))[0]


@pytest.mark.parametrize("text", ["2026. 5. 3.", "2026.5.3", "2026년 5월 3일", "2026/5/3", "2026-05-03",
                                  "2026-05-03 00:00:00", "2026-05-03T09:30"])
def test_accepted_date_texts(tmp_path, text):
    path = write_csv(tmp_path, [[f'"{text}"'] + GOOD[1:]])
    assert load_pitch_log(path).df.loc[0, "game_date"] == pd.Timestamp(2026, 5, 3)


@pytest.mark.parametrize("text", ["2026-05-03 blah", "5/3", "5월 3일", "2026-02-30", "2026-5", "abc", "2026-05-03 25:00"])
def test_rejected_date_texts(tmp_path, text):
    path = write_csv(tmp_path, [[f'"{text}"'] + GOOD[1:]])
    assert "날짜" in problems_of(path)[0]


def test_numbers_stored_as_text_in_xlsx(tmp_path):
    path = write_xlsx(tmp_path, [["2026-05-03", "김투수", "L", "2", "1", "FF", "7"]], header=HEADER + ["타석 번호"])
    df = load_pitch_log(path).df
    assert df.loc[0, "balls"] == 2 and df.loc[0, "at_bat_id"] == 7


def test_duplicate_header_is_error(tmp_path):
    path = write_csv(tmp_path, [GOOD + [1]], header=HEADER + ["볼"])
    assert "볼" in problems_of(path)[0]
