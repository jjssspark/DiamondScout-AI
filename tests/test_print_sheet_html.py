import os
import re
import tempfile

from services.scouting_agent.print_sheet import OTHER, Cell, MixRow, Row, Sheet
from ui.print_sheet import render_sheet_html, write_sheet_file

MADE_ON = "2026-12-20"


def make_sheet(kind="feedback", pitcher="홍길동", cell=None, n=50, has_speed=True):
    cell = cell or Cell(0.35, 0.18, "strong")
    rows = [Row("초구", n, 100, {"SL": cell, OTHER: Cell(0.1, 0.1, "none")})]
    stand = [Row("좌타", 0, 60, {"SL": Cell(None, 0.2, "dim"), OTHER: Cell(None, 0.1, "dim")})]
    mix = [MixRow("SL", 0.4, 0.3 if kind == "feedback" else None,
                  148.66 if has_speed else None, 20 if has_speed else 0,
                  147.2 if has_speed and kind == "feedback" else None)]
    return Sheet(kind, pitcher, ["SL", OTHER], rows, stand, mix, has_speed, n,
                 120 if kind == "feedback" else 0, "2026-05-15", 2, ["요약 한 줄"])


def first_cell_html(html):
    match = re.search(r'<td class="([^"]*)">([^<]*(?:<b>[^<]*</b>)?[^<]*)</td>', html.split("<th>초구</th>")[1])
    return match.group(1), match.group(2)


def test_document_is_standalone_a4():
    html = render_sheet_html(make_sheet(), MADE_ON)
    assert html.startswith("<!DOCTYPE html>")
    assert "@page" in html and "A4" in html
    assert "<script" not in html and "http" not in html


def test_titles():
    assert "상대 투수 분석" in render_sheet_html(make_sheet("scout"), MADE_ON)
    assert "투구 돌아보기" in render_sheet_html(make_sheet("feedback"), MADE_ON)


def test_feedback_cell_shows_today_and_usual():
    _, text = first_cell_html(render_sheet_html(make_sheet(), MADE_ON))
    assert "35 / 18" in text


def test_scout_cell_shows_value_only():
    sheet = make_sheet("scout", cell=Cell(0.7, 0.3, "none"))
    _, text = first_cell_html(render_sheet_html(sheet, MADE_ON))
    assert text == "70"


def test_strong_cell_bold_and_class():
    cls, text = first_cell_html(render_sheet_html(make_sheet(), MADE_ON))
    assert "strong" in cls and "<b>" in text


def test_weak_cell_has_marker_and_legend():
    html = render_sheet_html(make_sheet(cell=Cell(0.35, 0.18, "weak")), MADE_ON)
    cls, text = first_cell_html(html)
    assert "weak" in cls and "*" in text
    assert "공이 적어 우연일 수 있음" in html


def test_dim_row_class():
    cls, _ = first_cell_html(render_sheet_html(make_sheet(cell=Cell(0.35, 0.18, "dim")), MADE_ON))
    assert "dim" in cls


def test_row_count_column():
    assert "오늘 50 / 평소 100" in render_sheet_html(make_sheet(), MADE_ON)
    scout = render_sheet_html(make_sheet("scout", n=150), MADE_ON)
    assert ">150<" in scout


def test_empty_row_shows_dash():
    html = render_sheet_html(make_sheet(), MADE_ON)
    left = html.split("<th>좌타</th>")[1].split("</tr>")[0]
    assert ">- / 20<" in left


def test_feedback_footer():
    assert "한 경기 기준이라 검증되지 않은 차이" in render_sheet_html(make_sheet(), MADE_ON)
    assert "한 경기 기준이라" not in render_sheet_html(make_sheet("scout"), MADE_ON)


def test_header_lines():
    html = render_sheet_html(make_sheet(), MADE_ON)
    assert "오늘: 2026-05-15, 50구 / 평소: 이전 2경기, 120구" in html
    assert "오늘 50구라 대부분 참고 수준" in html and MADE_ON in html


def test_speed_column():
    html = render_sheet_html(make_sheet(), MADE_ON)
    assert "구속" in html and "148.7" in html


def test_no_speed_column_header():
    assert "구속" not in render_sheet_html(make_sheet(has_speed=False), MADE_ON)


def test_names_are_escaped():
    html = render_sheet_html(make_sheet(pitcher="<script>x</script>"), MADE_ON)
    assert "&lt;script&gt;" in html and "<script>x" not in html


def test_memo_box():
    assert 'class="memo"' in render_sheet_html(make_sheet(), MADE_ON)


def test_write_sheet_file(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    sheet = make_sheet("scout")
    path = write_sheet_file(sheet, MADE_ON)
    assert os.path.basename(path) == "인쇄_상대분석.html"
    assert "홍길동" not in path
    with open(path, encoding="utf-8") as f:
        assert f.read() == render_sheet_html(sheet, MADE_ON)
    assert os.path.basename(write_sheet_file(make_sheet(), MADE_ON)) == "인쇄_투구돌아보기.html"
