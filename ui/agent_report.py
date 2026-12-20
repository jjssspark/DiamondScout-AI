"""전력분석 리포트 탭. 기록 파일을 받아 에이전트를 돌리고 리포트를 보여준다.

파일 속 글자와 LLM이 쓴 글은 믿을 수 없으므로 HTML에 넣기 전에 모두 escape 한다.
"""

import os
import tempfile
from collections.abc import Iterator
from datetime import date
from html import escape
from pathlib import Path

import gradio as gr

from scripts.make_virtual_pitcher import OUT_PATH as SAMPLE_PATH
from scripts.make_virtual_pitcher import PITCHER as SAMPLE_PITCHER
from services.scouting_agent.agent import ScoutingAgent, Step
from services.scouting_agent.pitch_log import PitchLog, PitchLogError, load_pitch_log, write_template
from services.scouting_agent.print_sheet import (
    SheetError, build_feedback_sheet, build_scout_sheet, game_dates)
from services.scouting_agent.report import GLANCE, REFERENCE, Report, Sentence, describe, table_cells
from services.scouting_service import PITCH_LABEL_KR
from ui.print_sheet import write_sheet_file

SESSION_SECONDS = 60 * 60  # 올린 기록을 메모리에 두는 시간
RECORDER_URL = "https://jjssspark.github.io/DiamondScout-AI/"
LEVEL_WORDS = {"key": "뚜렷함", "normal": "보통", "reference": "참고만"}
SOURCE_WORDS = {"agent": "AI가 조사하고 쓴 리포트", "basic": "기본 분석 리포트"}


# ---- 파일 ----

def open_log(path: str) -> tuple[PitchLog | None, list[str]]:
    try:
        return load_pitch_log(path), []
    except PitchLogError as exc:
        return None, exc.problems


def read_upload(path: str) -> tuple[PitchLog | None, list[str]]:
    """올린 파일은 읽자마자 지운다. 기록은 접속한 동안 메모리에만 있다."""
    try:
        return open_log(path)
    finally:
        Path(path).unlink(missing_ok=True)


def apply_pitch_names(log: PitchLog, names: dict[str, str]) -> PitchLog:
    df = log.df.assign(pitch_type=log.df["pitch_type"].replace(names))
    return PitchLog(df, [p for p in log.unknown_pitches if p not in names], log.available)


# ---- HTML ----

def render_problems_html(problems: list[str]) -> str:
    items = "".join(f"<li>{escape(p)}</li>" for p in problems)
    return f'<div class="ar-note ar-note-bad"><b>파일을 읽지 못했습니다</b><ul>{items}</ul></div>'


def _note(text: str) -> str:
    return f'<div class="ar-note">{escape(text)}</div>'


def _log_summary(log: PitchLog) -> str:
    if log.unknown_pitches:
        return _note("처음 보는 구종 이름이 있습니다. 아래에서 맞는 구종을 골라주세요.")
    return _note(f"{len(log.df):,}구, 투수 {log.df['pitcher'].nunique()}명의 기록을 읽었습니다.")


def _step_detail(step: Step) -> str:
    if not step.evidence:
        return ""
    if not step.message.startswith("추가 조사"):
        return f"근거 {len(step.evidence)}개를 계산했습니다."
    keys = [e for e in step.evidence if e.level == "key"]
    if not keys:
        return "뚜렷한 차이는 없었습니다."
    return describe(max(keys, key=lambda e: abs(e.diff)))


def render_steps_html(steps: list[Step]) -> str:
    items = "".join(
        f'<li><b>{escape(s.message)}</b><span>{escape(_step_detail(s))}</span></li>' for s in steps)
    return f'<section class="ar-steps"><h3>조사 과정</h3><ol>{items}</ol></section>'


def _sentence_html(sentence: Sentence, numbers: dict[str, int]) -> str:
    marks = "".join(f'<a href="#ar-ref-{numbers[i]}" aria-label="근거 {numbers[i]}">{numbers[i]}</a>'
                    for i in sentence.evidence_ids)
    return f"<li>{escape(sentence.text)} <sup>{marks}</sup></li>"


def _section_html(name: str, sentences: list[Sentence], numbers: dict[str, int]) -> str:
    if not sentences:
        return ""
    kind = " ar-glance" if name == GLANCE else ""
    items = "".join(_sentence_html(s, numbers) for s in sentences)
    hint = '<p class="ar-hint">공이 적어 우연일 수 있습니다.</p>' if name == REFERENCE else ""
    return f'<section class="ar-section{kind}"><h3>{escape(name)}</h3>{hint}<ul>{items}</ul></section>'


def _table_html(report: Report, numbers: dict[str, int]) -> str:
    by_id = {e.id: e for e in report.evidence}
    rows = ""
    for eid, number in numbers.items():
        subject, n, value, base = table_cells(by_id[eid])
        level = LEVEL_WORDS.get(by_id[eid].level, "") if base else ""
        cells = (subject, n, value, base, level)
        rows += (f'<tr id="ar-ref-{number}"><th scope="row">{number}</th>'
                 + "".join(f"<td>{escape(c)}</td>" for c in cells) + "</tr>")
    if not rows:
        return ""
    head = "".join(f'<th scope="col">{h}</th>' for h in ("번호", "내용", "공 개수", "값", "비교", "차이"))
    return (f'<section class="ar-section"><h3>근거 표</h3><div class="ar-table"><table><thead><tr>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div></section>")


def render_report_html(report: Report, pitcher: str) -> str:
    cited = [i for sentences in report.sections.values() for s in sentences for i in s.evidence_ids]
    numbers = {eid: n for n, eid in enumerate(dict.fromkeys(cited), start=1)}
    virtual = '<span class="ar-tag">가상 기록</span>' if pitcher == SAMPLE_PITCHER else ""
    notice = _note(report.notice) if report.notice else ""
    sections = "".join(_section_html(name, s, numbers) for name, s in report.sections.items())
    return (f'<article class="ar-report"><header><h2>{escape(pitcher)}</h2>{virtual}'
            f'<span class="ar-tag ar-tag-source">{SOURCE_WORDS[report.source]}</span></header>'
            f"{notice}{sections}{_table_html(report, numbers)}"
            "<footer>기록이 정확하다는 전제로 분석했습니다.</footer></article>")


# ---- 동작 ----

def make_report(agent: ScoutingAgent, log: PitchLog | None, pitcher: str | None) -> Iterator[tuple[str, str]]:
    """(조사 과정, 리포트) HTML을 단계마다 낸다."""
    if log is None or not pitcher:
        yield _note("먼저 기록 파일을 올리고 투수를 골라주세요."), ""
        return
    if log.unknown_pitches:
        yield _note("먼저 구종 이름을 맞춰주세요."), ""
        return
    steps: list[Step] = []
    for item in agent.run(log, pitcher):
        if isinstance(item, Step):
            steps.append(item)
            yield render_steps_html(steps), ""
        else:
            if item.source == "agent":
                steps[-1] = Step("리포트를 완성했습니다.", [])
            yield render_steps_html(steps), render_report_html(item, pitcher)


SCOUT_KIND = "상대 분석용"
FEEDBACK_KIND = "우리 투수 피드백용"


def make_print_file(log: PitchLog | None, pitcher: str | None, kind: str, day: str | None,
                    made_on: str) -> tuple[str | None, str]:
    """(인쇄 파일 경로, 안내 HTML). 못 만들면 경로는 None이고 안내에 이유를 적는다."""
    if log is None or not pitcher:
        return None, _note("기록을 먼저 올리고 투수를 골라주세요.")
    if log.unknown_pitches:
        return None, _note("먼저 구종 이름을 맞춰주세요.")
    if kind == FEEDBACK_KIND and not day:
        return None, _note("돌아볼 경기 날짜를 골라주세요.")
    try:
        sheet = (build_feedback_sheet(log, pitcher, day) if kind == FEEDBACK_KIND
                 else build_scout_sheet(log, pitcher))
    except SheetError as exc:
        return None, _note(str(exc))
    return write_sheet_file(sheet, made_on), ""


def _day_choices(log: PitchLog | None, pitcher: str | None):
    days = game_dates(log, pitcher) if log is not None and pitcher else []
    return gr.Dropdown(choices=days, value=days[-1] if days else None)


def _loaded(log: PitchLog | None, problems: list[str]):
    """파일을 읽은 뒤 바뀌는 화면: 기록, 안내, 모르는 구종, 투수 목록, 조사 과정, 리포트."""
    if log is None:
        return None, render_problems_html(problems), [], gr.Dropdown(choices=[], value=None), "", ""
    names = sorted(log.df["pitcher"].unique())
    return log, _log_summary(log), log.unknown_pitches, gr.Dropdown(choices=names, value=names[0]), "", ""


def build_agent_report_tab(agent: ScoutingAgent) -> None:
    template = os.path.join(tempfile.mkdtemp(), "투구기록_양식.xlsx")
    write_template(template)
    log_state = gr.State(None, time_to_live=SESSION_SECONDS)
    unknown_state = gr.State([])

    gr.Markdown("상대 투수의 투구 기록을 올리면 경기 전에 볼 리포트를 만듭니다. 숫자는 코드가 계산하고, "
                "AI는 더 조사할 것을 고르고 문장을 씁니다. "
                f"경기 중 기록은 휴대폰에서 [터치 기록 화면]({RECORDER_URL})으로 남기고, 내보낸 CSV를 그대로 올리면 됩니다.")
    with gr.Row(elem_classes=["ar-input"]):
        upload = gr.File(label="투구 기록 (CSV, 엑셀)", file_types=[".csv", ".xlsx"], height=140, scale=3)
        with gr.Column(scale=2, min_width=240):
            sample_btn = gr.Button("예시로 해보기", variant="primary", elem_classes=["ds-btn-analyze"])
            gr.DownloadButton("빈 양식 받기", value=template)
            gr.Markdown("올린 파일은 읽은 뒤 바로 지웁니다. AI에는 계산 결과만 보내고 투수 이름은 보내지 않습니다.",
                        elem_classes=["ar-privacy"])
    status = gr.HTML()

    @gr.render(inputs=[unknown_state])
    def pitch_name_form(unknown):
        if not unknown:
            return
        choices = [(label, code) for code, label in PITCH_LABEL_KR.items()]
        pickers = [gr.Dropdown(choices=choices, value=None, label=f"적은 이름: {name}", key=name) for name in unknown]
        confirm = gr.Button("구종 맞추기")

        def confirm_names(log, *codes):
            if log is None or not all(codes):
                return log, _note("모든 이름의 구종을 골라주세요."), unknown
            fixed = apply_pitch_names(log, dict(zip(unknown, codes)))
            return fixed, _log_summary(fixed), fixed.unknown_pitches
        confirm.click(confirm_names, [log_state, *pickers], [log_state, status, unknown_state])

    with gr.Row(elem_classes=["ar-run"]):
        pitcher = gr.Dropdown(label="투수", choices=[], interactive=True, scale=3)
        run_btn = gr.Button("리포트 만들기", variant="primary", elem_classes=["ds-btn-analyze"], scale=2)
    steps_html = gr.HTML()
    report_html = gr.HTML()

    def run(log, name):
        yield from make_report(agent, log, name)

    with gr.Group(elem_classes=["ar-print"]):
        gr.Markdown("인쇄용 A4 한 장. 내려받은 파일을 브라우저로 열고 인쇄하면 됩니다. AI를 쓰지 않습니다.")
        with gr.Row():
            print_kind = gr.Radio([SCOUT_KIND, FEEDBACK_KIND], value=SCOUT_KIND, label="종류", scale=3)
            print_day = gr.Dropdown(label="돌아볼 경기 날짜", choices=[], visible=False, scale=2)
            print_btn = gr.Button("인쇄용 파일 받기", scale=2)
        print_file = gr.File(label="인쇄용 파일", interactive=False, elem_classes=["ar-print-file"])
        print_note = gr.HTML()

    def make_print(log, name, kind, day):
        return make_print_file(log, name, kind, day, date.today().isoformat())

    print_kind.change(lambda kind: gr.Dropdown(visible=kind == FEEDBACK_KIND), print_kind, print_day)
    pitcher.change(_day_choices, [log_state, pitcher], print_day)
    print_btn.click(make_print, [log_state, pitcher, print_kind, print_day], [print_file, print_note])

    loaded = [log_state, status, unknown_state, pitcher, steps_html, report_html]
    # 같은 이름의 투수가 든 새 기록이면 투수 칸이 안 바뀌어 change가 안 불리므로 날짜를 따로 채운다
    upload.upload(lambda path: _loaded(*read_upload(path)), upload, loaded).then(
        _day_choices, [log_state, pitcher], print_day)
    run_btn.click(run, [log_state, pitcher], [steps_html, report_html], concurrency_id="agent")
    sample_btn.click(lambda: _loaded(*open_log(str(SAMPLE_PATH))), None, loaded).then(
        _day_choices, [log_state, pitcher], print_day).then(
        run, [log_state, pitcher], [steps_html, report_html], concurrency_id="agent")
