import dataclasses
import os
import shutil

import pytest

from scripts.make_virtual_pitcher import OUT_PATH, PITCHER, build_rows
from services.scouting_agent.agent import ScoutingAgent, Step
from services.scouting_agent.llm_client import groq_from_env
from services.scouting_agent.pitch_log import load_pitch_log, write_template
from services.scouting_agent.report import Report, Sentence
from ui.agent_report import (
    FEEDBACK_KIND, SCOUT_KIND, apply_pitch_names, make_print_file, make_report, open_log, read_upload,
    render_problems_html, render_report_html, render_steps_html)

SCRIPT = "<script>alert(1)</script>"


@pytest.fixture(scope="module")
def outputs():
    return list(ScoutingAgent(None).run(load_pitch_log(str(OUT_PATH)), PITCHER))


@pytest.fixture
def basic_report(outputs):
    return outputs[-1]


def written(report, text, ids):
    return Report({"한눈에 보기": [Sentence(text, tuple(ids))]}, report.evidence, "agent", "")


def test_pitcher_name_is_escaped(basic_report):
    html = render_report_html(basic_report, SCRIPT)
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_llm_sentence_is_escaped(basic_report):
    html = render_report_html(written(basic_report, SCRIPT, [basic_report.evidence[0].id]), "A")
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_step_and_problem_are_escaped():
    assert "<script>" not in render_steps_html([Step(SCRIPT, [])])
    assert "<script>" not in render_problems_html([SCRIPT])


def test_sample_finds_planted_habit(basic_report):
    glance = [s.text for s in basic_report.sections["한눈에 보기"]]
    assert any("2스트라이크" in t and "슬라이더" in t for t in glance)


def test_sample_is_600_pitches_and_reproducible():
    log = load_pitch_log(str(OUT_PATH))
    assert len(log.df) == 600 and log.unknown_pitches == []
    assert build_rows() == build_rows()
    assert len(log.available) == 7


def test_basic_report_is_labelled(basic_report):
    html = render_report_html(basic_report, "A")
    assert "기본 분석" in html and "기록이 정확하다는 전제로 분석했습니다" in html


def test_agent_report_is_labelled(basic_report):
    html = render_report_html(written(basic_report, "문장", [basic_report.evidence[0].id]), "A")
    assert "AI가 조사하고 쓴 리포트" in html


def test_virtual_pitcher_is_marked(basic_report):
    assert "가상 기록" in render_report_html(basic_report, PITCHER)
    assert "가상 기록" not in render_report_html(basic_report, "김투수")


def test_evidence_table_has_only_cited_rows_in_order(basic_report):
    e = basic_report.evidence
    html = render_report_html(written(basic_report, "문장", [e[5].id, e[2].id]), "A")
    assert html.count("<tr id=") == 2
    assert html.index(f"{e[5].n:,}구") < len(html)


def test_steps_show_finding(outputs):
    html = render_steps_html([s for s in outputs if isinstance(s, Step)])
    assert "기본 분석을 마쳤습니다" in html


def test_upload_is_deleted_after_reading(tmp_path):
    path = tmp_path / "기록.csv"
    shutil.copy(OUT_PATH, path)
    log, problems = read_upload(str(path))
    assert problems == [] and len(log.df) == 600 and not path.exists()


def test_bad_upload_returns_problems_and_is_deleted(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("날짜,투수\n2026-05-01,김\n", encoding="utf-8")
    log, problems = read_upload(str(path))
    assert log is None and any("구종" in p for p in problems) and not path.exists()


def test_empty_template_shows_friendly_problem(tmp_path):
    path = tmp_path / "양식.xlsx"
    write_template(str(path))
    assert read_upload(str(path)) == (None, ["기록이 한 줄도 없습니다"])


def test_unknown_pitch_names_are_mapped(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("날짜,투수,타자 좌우,볼,스트라이크,구종\n" + "2026-05-01,김,좌,0,0,마구\n" * 120, encoding="utf-8")
    log, _ = open_log(str(path))
    assert log.unknown_pitches == ["마구"]
    fixed = apply_pitch_names(log, {"마구": "SL"})
    assert fixed.unknown_pitches == [] and set(fixed.df["pitch_type"]) == {"SL"}
    assert set(log.df["pitch_type"]) == {"마구"}
    assert list(make_report(ScoutingAgent(None), log, "김"))[-1][1] == ""  # 구종을 맞추기 전에는 안 만든다
    assert "구종과 구속" in list(make_report(ScoutingAgent(None), fixed, "김"))[-1][1]


def test_make_report_without_file_or_pitcher_explains():
    (steps, report), = make_report(ScoutingAgent(None), None, None)
    assert "파일" in steps and report == ""


def test_groq_from_env(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert groq_from_env() is None
    monkeypatch.setenv("GROQ_API_KEY", "k")
    assert groq_from_env().model == "openai/gpt-oss-120b"


def test_reference_section_says_sample_is_small(basic_report):
    ref = next(e for e in basic_report.evidence if e.level == "reference")
    report = Report({"참고만 할 내용": [Sentence("문장", (ref.id,))]}, basic_report.evidence, "agent", "")
    assert "공이 적어 우연일 수 있습니다" in render_report_html(report, "A")


def test_finished_steps_do_not_say_writing():
    class Writer:
        def run(self, log, pitcher):
            yield Step("리포트를 쓰고 있습니다.", [])
            yield Report({}, [], "agent", "")
    html = list(make_report(Writer(), load_pitch_log(str(OUT_PATH)), PITCHER))[-1][0]
    assert "쓰고 있습니다" not in html and "완성했습니다" in html


@pytest.fixture(scope="module")
def sample_log():
    return open_log(str(OUT_PATH))[0]


def test_make_print_file_scout(sample_log):
    path, note = make_print_file(sample_log, PITCHER, SCOUT_KIND, None, "2026-12-20")
    assert path and os.path.exists(path) and note == ""


def test_make_print_file_feedback_latest_day(sample_log):
    last = sample_log.df["game_date"].max().strftime("%Y-%m-%d")
    path, note = make_print_file(sample_log, PITCHER, FEEDBACK_KIND, last, "2026-12-20")
    assert path and "투구 돌아보기" in open(path, encoding="utf-8").read() and note == ""


def test_make_print_file_reports_reason(sample_log):
    first = sample_log.df["game_date"].min()
    one_day = dataclasses.replace(sample_log, df=sample_log.df[sample_log.df["game_date"] == first])
    path, note = make_print_file(one_day, PITCHER, FEEDBACK_KIND, first.strftime("%Y-%m-%d"), "2026-12-20")
    assert path is None and "앞선 경기" in note
    assert make_print_file(one_day, PITCHER, SCOUT_KIND, None, "2026-12-20")[0]


def test_make_print_file_without_log():
    path, note = make_print_file(None, None, SCOUT_KIND, None, "2026-12-20")
    assert path is None and "기록을 먼저" in note


def test_make_print_file_feedback_without_day(sample_log):
    path, note = make_print_file(sample_log, PITCHER, FEEDBACK_KIND, None, "2026-12-20")
    assert path is None and "날짜" in note
