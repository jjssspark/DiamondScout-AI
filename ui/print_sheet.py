"""인쇄용 표 데이터(Sheet)를 A4 한 장짜리 HTML 문서로 그린다.

외부 파일과 스크립트 없이 CSS만 문서 안에 넣어, 내려받은 파일을 브라우저로 열어 바로 인쇄한다.
"""

import os
import tempfile
from html import escape

from services.scouting_agent.evidence import SOLID_N
from services.scouting_agent.print_sheet import OTHER, Cell, MixRow, Row, Sheet
from services.scouting_service import pitch_label_kr

TITLES = {"scout": "상대 투수 분석", "feedback": "투구 돌아보기"}
FILE_NAMES = {"scout": "인쇄_상대분석.html", "feedback": "인쇄_투구돌아보기.html"}
WEAK_NOTE = "공이 적어 우연일 수 있음"
FEEDBACK_NOTE = "한 경기 기준이라 검증되지 않은 차이"

CSS = """
@page { size: A4 portrait; margin: 11mm 12mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", sans-serif;
       font-size: 10pt; color: #111; margin: 0; line-height: 1.35; }
header { display: flex; justify-content: space-between; align-items: flex-end;
         border-bottom: 2px solid #111; padding-bottom: 4px; margin-bottom: 6px; }
h1 { font-size: 16pt; margin: 0; }
.who { font-size: 12pt; font-weight: bold; }
.meta { text-align: right; font-size: 10pt; }
.meta p { margin: 0; }
.caution { font-weight: bold; }
h2 { font-size: 11pt; margin: 9px 0 3px; }
ul.summary { margin: 0; padding-left: 18px; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #555; padding: 2px 4px; text-align: center; }
thead th { background: #f4f4f4; }
tbody th { text-align: left; white-space: nowrap; }
td.n { color: #333; white-space: nowrap; }
td.strong { background: #bdbdbd; }
td.weak { background: #ececec; }
td.dim { color: #9e9e9e; }
.legend { margin: 8px 0 0; padding-left: 18px; }
.legend .box { display: inline-block; width: 22px; height: 11px; border: 1px solid #555;
               vertical-align: middle; margin-right: 4px; }
.memo { border: 1px solid #555; height: 90mm; margin-top: 4px; padding: 3px 5px; color: #777; }
@media screen { body { max-width: 186mm; margin: 12mm auto; } }
"""


def _pct(value: float | None) -> str:
    return "-" if value is None else str(round(value * 100))


def _pitch_name(code: str) -> str:
    return "기타" if code == OTHER else pitch_label_kr(code)


def _cell(cell: Cell, kind: str) -> str:
    text = _pct(cell.value) if kind == "scout" else f"{_pct(cell.value)} / {_pct(cell.base)}"
    if cell.mark == "strong":
        text = f"<b>{text}</b>"
    elif cell.mark == "weak":
        text += "*"
    css = " ".join(c for c in ("c", cell.mark) if c != "none")
    return f'<td class="{css}">{text}</td>'


def _count_text(row: Row, kind: str) -> str:
    return str(row.n) if kind == "scout" else f"오늘 {row.n} / 평소 {row.base_n}"


def _table(rows: list[Row], sheet: Sheet, first_header: str) -> str:
    heads = "".join(f"<th>{escape(_pitch_name(c))}</th>" for c in sheet.columns)
    body = "".join(
        f"<tr><th>{escape(r.label)}</th>"
        + "".join(_cell(r.cells[c], sheet.kind) for c in sheet.columns)
        + f'<td class="n">{_count_text(r, sheet.kind)}</td></tr>'
        for r in rows)
    return (f"<table><thead><tr><th>{first_header}</th>{heads}<th>공 개수</th></tr></thead>"
            f"<tbody>{body}</tbody></table>")


def _speed(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def _mix_table(sheet: Sheet) -> str:
    feedback = sheet.kind == "feedback"
    share_head = "비율 % (오늘 / 평소)" if feedback else "비율 %"
    speed_head = "평균 구속 km/h (오늘 / 평소)" if feedback else "평균 구속 km/h (잰 공 수)"
    heads = f"<th>구종</th><th>{share_head}</th>" + (f"<th>{speed_head}</th>" if sheet.has_speed else "")

    def line(m: MixRow) -> str:
        share = f"{_pct(m.share)} / {_pct(m.base_share)}" if feedback else _pct(m.share)
        cells = f"<th>{escape(_pitch_name(m.pitch))}</th><td>{share}</td>"
        if sheet.has_speed:
            speed = (f"{_speed(m.speed)} / {_speed(m.base_speed)}" if feedback
                     else f"{_speed(m.speed)} ({m.speed_n}구)")
            cells += f"<td>{speed}</td>"
        return f"<tr>{cells}</tr>"

    return f"<table><thead><tr>{heads}</tr></thead><tbody>{''.join(map(line, sheet.mix_rows))}</tbody></table>"


def _header(sheet: Sheet, made_on: str) -> str:
    if sheet.kind == "feedback":
        lines = [f"오늘: {escape(sheet.period)}, {sheet.total}구 / "
                 f"평소: 이전 {sheet.base_games}경기, {sheet.base_total}구"]
        if sheet.total < SOLID_N:
            lines.append(f'<span class="caution">오늘 {sheet.total}구라 대부분 참고 수준</span>')
    else:
        lines = [f"공 {sheet.total}구 · {escape(sheet.period)} ({sheet.base_games}경기)"]
    lines.append(f"만든 날짜 {escape(made_on)}")
    meta = "".join(f"<p>{line}</p>" for line in lines)
    return (f'<header><div><h1>{TITLES[sheet.kind]}</h1>'
            f'<div class="who">투수: {escape(sheet.pitcher)}</div></div>'
            f'<div class="meta">{meta}</div></header>')


def _legend(sheet: Sheet) -> str:
    if sheet.kind == "scout":
        rule = f"줄의 공이 {SOLID_N}구 이상"
        compare = "카운트 줄은 그 카운트가 아닌 공과, 좌타·우타 줄은 반대쪽 타자와 비교"
        numbers = "칸 숫자는 그 줄에서 구종이 차지한 비율(%)"
    else:
        rule = "오늘과 평소 모두 30구 이상"
        compare = "오늘을 평소의 같은 칸과 비교"
        numbers = "칸 숫자는 오늘 % / 평소 %"
    items = [
        f'<span class="box" style="background:#bdbdbd"></span><b>진한 칸, 굵은 글자</b>: '
        f"10%p 넘게 차이 나고, 95% 신뢰구간이 0을 포함하지 않고, {rule}",
        f'<span class="box" style="background:#ececec"></span>연한 칸, *: '
        f"10%p 넘게 차이 나지만 {WEAK_NOTE}",
        '<span style="color:#9e9e9e">흐린 글자</span>: 한쪽이라도 30구 미만이라 비교하지 않음. '
        "기타 열은 칠하지 않음",
        f"{compare}. {numbers}",
    ]
    if sheet.kind == "feedback":
        items.append(f"<b>{FEEDBACK_NOTE}</b>. 경기 뒤 이야기 거리로만 쓰기")
    return '<ul class="legend">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def render_sheet_html(sheet: Sheet, made_on: str) -> str:
    title = f"{TITLES[sheet.kind]} - {sheet.pitcher}"
    summary = "".join(f"<li>{escape(line)}</li>" for line in sheet.summary)
    return (
        '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title><style>{CSS}</style></head><body>"
        f"{_header(sheet, made_on)}"
        f'<h2>한 줄 정리</h2><ul class="summary">{summary}</ul>'
        f"<h2>1. 카운트별 구종 비율 (%)</h2>{_table(sheet.count_rows, sheet, '카운트')}"
        f"<h2>2. 좌타 / 우타별 구종 비율 (%)</h2>{_table(sheet.stand_rows, sheet, '타자')}"
        f"<h2>3. 구종 한눈에</h2>{_mix_table(sheet)}"
        f"{_legend(sheet)}"
        '<h2>메모</h2><div class="memo"></div>'
        "</body></html>")


def write_sheet_file(sheet: Sheet, made_on: str) -> str:
    # 파일 이름에 투수 이름을 넣지 않는다. 이름에 든 글자가 경로를 깨뜨리거나 내려받은 목록에 이름이 남는다
    path = os.path.join(tempfile.mkdtemp(), FILE_NAMES[sheet.kind])
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_sheet_html(sheet, made_on))
    return path
