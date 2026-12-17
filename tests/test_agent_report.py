import pandas as pd
import pytest

from services.scouting_agent.evidence import Evidence
from services.scouting_agent.pitch_log import OPTIONAL_NAMES, PitchLog
from services.scouting_agent.report import SECTIONS, Report, Sentence, build_basic_report
from services.scouting_agent.tools import ScoutingTools
from services.scouting_agent.verifier import find_number_errors

GLANCE, MIX, COUNT, SIDE, CAREFUL, REF = SECTIONS


def ev(id, tool="count_tendency", condition="count_group=two_strikes", metric="pitch_share",
       pitch_type="SL", value=0.8, n=120, baseline=0.2, diff=0.6, level="key"):
    return Evidence(id, tool, condition, metric, pitch_type, value, n, baseline, diff, None, None, level)


def value_errors(report):
    """구종과 상황 검사(test_review_fixes.py)를 빼고 숫자와 근거 규칙만 본다."""
    subject = ("근거에 없는 구종", "근거의 구종", "근거의 상황", "근거에 없는 상황")
    return [e for e in find_number_errors(report) if not e.startswith(subject)]


def report_of(evidence, section, text, ids):
    return Report({section: [Sentence(text, tuple(ids))]}, evidence, "agent", "")


@pytest.fixture
def report_with():
    e1 = ev("E1")  # 80.0%, 120구, 기준 20%, 차이 60%p

    def make(text, ids, section=GLANCE, evidence=None):
        return report_of(evidence or [e1], section, text, ids)
    return make


@pytest.fixture
def sample_evidence():
    return [
        ev("E1"),
        ev("E2", pitch_type="FF", value=0.2, baseline=0.8, diff=-0.6),
        ev("E3", condition="count_group=first", value=0.5, baseline=0.4, diff=0.1, level="normal"),
        ev("E4", tool="pitch_mix", condition="all", n=320, value=0.6, baseline=None, diff=None, level="normal"),
        ev("E5", tool="pitch_mix", condition="all", metric="speed_kmh", n=190, value=143.25,
           baseline=None, diff=None, level="normal"),
    ]


def texts(report, section):
    return [s.text for s in report.sections[section]]


# ---- 기본 리포트 ----

def test_basic_report_passes_own_check(sample_evidence):
    assert find_number_errors(build_basic_report(sample_evidence, 320)) == []


def test_all_six_sections_always_present(sample_evidence):
    for report in (build_basic_report(sample_evidence, 320), build_basic_report([], 10)):
        assert tuple(report.sections) == SECTIONS
        assert report.source == "basic"


def test_at_most_three_key_points():
    tools = ["count_tendency", "platoon_split", "drill_down", "recent_change", "zone_tendency"]
    five = [ev(f"E{i}", tool=t, condition={"platoon_split": "batter_stand=L", "drill_down": "runners=on",
                                           "recent_change": "period=recent", "zone_tendency": "zone=3"}.get(
                                               t, "count_group=first"),
                metric="zone_share" if t == "zone_tendency" else "pitch_share", diff=0.5 + i / 100)
            for i, t in enumerate(tools)]
    glance = build_basic_report(five, 500).sections[GLANCE]
    assert [s.evidence_ids for s in glance] == [("E4",), ("E3",), ("E2",)]  # 차이가 큰 순서


def two_pitch_evidence():
    """직구와 슬라이더만 던지는 투수. 도구마다 두 구종이 거울처럼 같은 습관을 보여 준다."""
    def pair(tool, condition, a_pitch, b_pitch, value, base, n=400, ids=0):
        return [ev(f"E{ids + 1}", tool=tool, condition=condition, pitch_type=a_pitch, value=value,
                   baseline=base, diff=value - base, n=n),
                ev(f"E{ids + 2}", tool=tool, condition=condition, pitch_type=b_pitch, value=1 - value,
                   baseline=1 - base, diff=base - value, n=n)]
    return (pair("count_tendency", "count_group=two_strikes", "SL", "FF", 0.8, 0.2, ids=0)
            + pair("platoon_split", "batter_stand=L", "SL", "FF", 0.5, 0.3, ids=2)
            + pair("platoon_split", "batter_stand=R", "FF", "SL", 0.7, 0.5, ids=4))


def test_glance_takes_one_finding_per_tool():  # 한 도구가 두 구종 거울로 두 칸을 먹지 않는다
    glance = build_basic_report(two_pitch_evidence(), 800).sections[GLANCE]
    assert [s.evidence_ids for s in glance] == [("E1",), ("E3",)]  # 카운트 하나, 좌우 하나


def test_platoon_states_each_pitch_once_from_the_higher_side():
    evidence = [
        ev("E1", tool="platoon_split", condition="batter_stand=L", pitch_type="SI", value=0.32,
           baseline=0.03, diff=0.29, n=706),
        ev("E2", tool="platoon_split", condition="batter_stand=R", pitch_type="SI", value=0.03,
           baseline=0.32, diff=-0.29, n=706)]
    side = texts(build_basic_report(evidence, 800), SIDE)
    assert "좌타자 상대에는 싱커 비율이 32%로, 우타자 상대(3%)보다 높습니다 (706구 기준)." in side
    assert sum("싱커 비율" in t for t in side) == 1


def test_two_pitch_pitcher_platoon_section_has_one_sentence_per_pitch():
    report = build_basic_report(two_pitch_evidence(), 800)
    ids = [s.evidence_ids for s in report.sections[SIDE] if "비율이" in s.text and "가장" not in s.text]
    assert sorted(ids) == [("E3",), ("E5",)]  # SL은 좌타자, FF는 우타자 쪽에서
    assert find_number_errors(report) == []


def test_glance_uses_key_only(sample_evidence):
    glance = build_basic_report(sample_evidence, 320).sections[GLANCE]
    assert [s.evidence_ids for s in glance] == [("E1",)]  # E2도 key라서 같은 조건 중 큰 쪽만. E3는 normal


def test_reference_only_in_reference_section_and_excluded_nowhere():
    evidence = [ev("E1", level="reference", n=60, diff=0.3), ev("E2", level="excluded", n=10, diff=0.9),
                ev("E3", level="normal", n=150, diff=0.1, condition="count_group=first")]
    report = build_basic_report(evidence, 200)
    cited = {name: {i for s in ss for i in s.evidence_ids} for name, ss in report.sections.items()}
    assert cited[REF] == {"E1"}
    assert all("E1" not in ids for name, ids in cited.items() if name != REF)
    assert all("E2" not in ids for ids in cited.values())
    assert "60구 기준" in texts(report, REF)[0]  # 공이 적다는 안내는 화면이 섹션마다 한 번 붙인다


def test_reference_section_capped_at_ten_largest_first():
    refs = [ev(f"E{i}", level="reference", n=60, condition=f"count_group=first", diff=i / 100, pitch_type="SL")
            for i in range(1, 15)]
    ids = [s.evidence_ids[0] for s in build_basic_report(refs, 200).sections[REF]]
    assert ids == [f"E{i}" for i in range(14, 4, -1)]


def test_short_log_explains_shortage():
    r = build_basic_report([ev("E1")], 18)
    assert "18구" in r.notice and "12구" in r.notice
    assert all(not s for s in r.sections.values())


def test_no_key_evidence_says_no_clear_habit():
    r = build_basic_report([ev("E1", level="normal", diff=0.05)], 300)
    assert "뚜렷한 습관" in r.notice
    assert build_basic_report([ev("E1")], 300).notice == ""


def test_count_section_has_most_used_per_group_and_key_differences(sample_evidence):
    count = texts(build_basic_report(sample_evidence, 320), COUNT)
    assert any("초구" in t and "50%" in t for t in count)
    assert any("2스트라이크" in t and "20%" in t for t in count)  # 차이 문장


def test_mix_section_has_share_and_speed(sample_evidence):
    mix = texts(build_basic_report(sample_evidence, 320), MIX)
    assert mix == ["슬라이더: 전체의 60%(320구 기준), 평균 구속 143.2km/h."]


def test_careful_section_two_strike_pitch_and_whiff():
    evidence = [ev("E1", value=0.7, baseline=0.3, diff=0.4),
                ev("E2", tool="pitch_result", condition="pitch=self", metric="whiff_rate", n=110,
                   value=0.4, baseline=0.2, diff=0.2),
                ev("E3", tool="pitch_result", condition="pitch=self", metric="hit_rate", n=110,
                   value=0.4, baseline=0.2, diff=0.2)]
    careful = [s.evidence_ids for s in build_basic_report(evidence, 300).sections[CAREFUL]]
    assert careful == [("E1",), ("E2",)]


def test_platoon_section_per_side():
    evidence = [ev("E1", tool="platoon_split", condition="batter_stand=L", value=0.6, diff=0.2,
                   baseline=0.4, level="normal"),
                ev("E2", tool="platoon_split", condition="batter_stand=R", value=0.7, diff=0.2,
                   baseline=0.5, level="normal")]
    side = texts(build_basic_report(evidence, 300), SIDE)
    assert any("좌타자" in t for t in side) and any("우타자" in t for t in side)


def test_wording_names_what_is_compared():
    cases = {
        ev("E1", tool="platoon_split", condition="batter_stand=L"): "우타자 상대(20%)보다",
        ev("E1", tool="recent_change", condition="period=recent"): "마지막 등판일 기준 최근 30일",
        ev("E1", tool="sequence_tendency", condition="previous_pitch=FF"): "포심 패스트볼 다음 공",
        ev("E1", tool="zone_tendency", condition="zone=0", metric="zone_share"): "스트라이크존 밖",
        ev("E1", tool="pitch_result", condition="pitch=self", metric="whiff_rate"): "다른 구종(20%)보다",
        ev("E1", tool="drill_down", condition="batter_stand=R&runners=on"): "주자가 있을 때",
    }
    for e, phrase in cases.items():
        text = build_basic_report([e], 300).sections[GLANCE][0].text
        assert phrase in text, text


def test_no_markdown_bold_in_basic_report(sample_evidence):
    report = build_basic_report(sample_evidence, 320)
    assert not any("**" in s.text for ss in report.sections.values() for s in ss)


def test_comparison_sentence_shows_both_rates_without_gap():
    e = ev("E1", value=0.28, baseline=0.15, diff=0.13, n=120)
    text = build_basic_report([e], 300).sections[GLANCE][0].text
    assert text == "2스트라이크에서는 슬라이더 비율이 28%로, 다른 카운트(15%)보다 높습니다 (120구 기준)."
    assert "%p" not in text
    low = ev("E1", value=0.15, baseline=0.28, diff=-0.13, n=120)
    assert build_basic_report([low], 300).sections[GLANCE][0].text.endswith("다른 카운트(28%)보다 낮습니다 (120구 기준).")


def test_most_used_sentence_grammar():
    evidence = [ev("E1", condition="count_group=first", pitch_type="FF", value=0.51, n=793, level="normal"),
                ev("E2", condition="count_group=first", pitch_type="SL", value=0.2, n=793, level="normal")]
    assert texts(build_basic_report(evidence, 800), COUNT) == [
        "초구에 가장 많이 던지는 공은 포심 패스트볼(51%, 793구 기준)입니다."]


@pytest.mark.parametrize("tool, condition, top, compare", [
    ("count_tendency", "count_group=first", "초구에 가장 많이 던지는", "초구에는 슬라이더 비율이"),
    ("count_tendency", "count_group=ahead", "투수에게 유리한 카운트에서 가장 많이 던지는",
     "투수에게 유리한 카운트에서는 슬라이더 비율이"),
    ("count_tendency", "count_group=two_strikes", "2스트라이크에서 가장 많이 던지는",
     "2스트라이크에서는 슬라이더 비율이"),
    ("platoon_split", "batter_stand=L", "좌타자 상대로 가장 많이 던지는", "좌타자 상대에는 슬라이더 비율이"),
    ("drill_down", "runners=on", None, "주자가 있을 때는 슬라이더 비율이"),
    ("drill_down", "inning_group=1-3", None, "1~3회에는 슬라이더 비율이"),
    ("drill_down", "inning_group=7+", None, "7회 이후에는 슬라이더 비율이"),
    ("drill_down", "batter_stand=L&count_group=two_strikes", None,
     "좌타자 상대, 2스트라이크에서는 슬라이더 비율이"),
    ("sequence_tendency", "previous_pitch=FF", None, "포심 패스트볼 다음 공에서는 슬라이더 비율이"),
    ("recent_change", "period=recent", None, "마지막 등판일 기준 최근 30일에는 슬라이더 비율이"),
])
def test_scope_phrases_read_naturally_and_pass_the_checker(tool, condition, top, compare):
    e = ev("E1", tool=tool, condition=condition, level="key")
    report = build_basic_report([e], 300)
    assert report.sections[GLANCE][0].text.startswith(compare)
    assert find_number_errors(report) == []
    if top:
        top_report = build_basic_report([ev("E1", tool=tool, condition=condition, level="normal")], 300)
        text = (texts(top_report, COUNT) + texts(top_report, SIDE))[0]
        assert text.startswith(top) and find_number_errors(top_report) == []


def test_two_strike_whiff_only_when_higher_than_other_pitches():
    def whiff(id, diff):
        return ev(id, tool="pitch_result", condition="pitch=self", metric="whiff_rate", n=110,
                  value=0.3 + diff, baseline=0.3, diff=diff)
    careful = build_basic_report([whiff("E1", 0.2), whiff("E2", -0.2)], 300).sections[CAREFUL]
    assert [s.evidence_ids for s in careful] == [("E1",)]


def test_pitch_type_under_one_percent_is_left_out():
    evidence = [ev("E1", tool="pitch_mix", condition="all", pitch_type="FF", value=0.995, n=1000,
                   baseline=None, diff=None, level="normal"),
                ev("E2", tool="pitch_mix", condition="all", pitch_type="CU", value=0.005, n=1000,
                   baseline=None, diff=None, level="normal"),
                ev("E3", tool="pitch_mix", condition="all", metric="speed_kmh", pitch_type="CU", value=120.0,
                   n=100, baseline=None, diff=None, level="normal"),
                ev("E4", pitch_type="CU", diff=0.9),
                ev("E5", tool="platoon_split", condition="batter_stand=L", pitch_type="CU", diff=0.5),
                ev("E6", tool="pitch_result", condition="pitch=self", metric="whiff_rate", pitch_type="CU",
                   diff=0.4),
                ev("E7", tool="sequence_tendency", condition="previous_pitch=CU", pitch_type="FF", diff=0.3)]
    report = build_basic_report(evidence, 1000)
    cited = {i for ss in report.sections.values() for s in ss for i in s.evidence_ids}
    assert cited == {"E1"}
    assert "뚜렷한 습관" in report.notice


# ---- 숫자 검사 ----

def test_wrong_number_is_caught(report_with):
    errors = find_number_errors(report_with("2스트라이크에서 슬라이더가 85%입니다.", ["E1"]))
    assert errors and "2스트라이크에서 슬라이더가 85%입니다." in errors[0]


@pytest.mark.parametrize("text", [
    "2스트라이크에서 슬라이더가 80%입니다.",
    "120구 중 80.0%가 슬라이더입니다.",
    "기준 20%보다 60%p 높습니다.",
    "120구입니다.",
    "80,0%입니다.",           # 소수점 쉼표
    "3~5회와 7회 이후, 2볼 1스트라이크, 3-2 카운트는 세지 않음",
])
def test_correct_number_passes(report_with, text):
    assert value_errors(report_with(text, ["E1"])) == []


def test_number_without_evidence_is_caught(report_with):
    assert find_number_errors(report_with("슬라이더가 80%입니다.", []))


def test_unit_must_match_the_number(report_with):
    assert find_number_errors(report_with("80구입니다.", ["E1"]))       # 80은 %이지 구가 아님
    assert find_number_errors(report_with("120%입니다.", ["E1"]))       # 120은 구
    assert find_number_errors(report_with("80%p 높습니다.", ["E1"]))    # %p는 차이만
    assert find_number_errors(report_with("120km/h입니다.", ["E1"]))    # 구속 근거 아님


def test_thousands_comma_is_read_correctly():
    big = [ev("E1", n=1200, value=0.8, baseline=0.2, diff=0.6)]
    assert value_errors(report_of(big, GLANCE, "1,200구 중 80%입니다.", ["E1"])) == []
    assert value_errors(report_of(big, GLANCE, "1,300구 중 80%입니다.", ["E1"]))


def test_tolerance_whole_and_one_decimal():
    e = [ev("E1", value=0.8049, baseline=0.2, diff=0.6049, n=120)]
    check = lambda text: value_errors(report_of(e, GLANCE, text, ["E1"]))  # noqa: E731
    assert check("80%입니다.") == []        # 정수는 0.5 안
    assert check("80.5%입니다.") == []      # 80.49에 0.05 안
    assert check("81%입니다.")              # 0.5 밖
    assert check("80.6%입니다.")            # 소수는 0.05 안만
    assert check("80.49%입니다.")           # 소수점 둘째 자리는 오류


def test_whole_number_boundary_is_not_lost_to_float_error():
    e = [ev("E1", value=0.285, baseline=0.1, diff=0.185, n=100)]  # 28.499999999999996
    assert value_errors(report_of(e, GLANCE, "29%입니다.", ["E1"])) == []


def test_speed_unit(report_with):
    speed = [ev("E1", tool="pitch_mix", condition="all", metric="speed_kmh", value=143.2, baseline=None,
                diff=None, level="normal", n=200)]
    assert value_errors(report_of(speed, MIX, "평균 구속 143.2km/h입니다.", ["E1"])) == []
    assert value_errors(report_of(speed, MIX, "평균 구속 150km/h입니다.", ["E1"]))
    assert value_errors(report_of(speed, MIX, "평균 구속 143%입니다.", ["E1"]))


def test_days_only_with_recent_change():
    recent = [ev("E1", tool="recent_change", condition="period=recent")]
    plain = [ev("E1")]
    text = "마지막 등판일 기준 최근 30일에는 80%입니다."
    assert value_errors(report_of(recent, GLANCE, text, ["E1"])) == []
    assert value_errors(report_of(plain, GLANCE, text, ["E1"]))
    assert value_errors(report_of(recent, GLANCE, text.replace("30일", "20일"), ["E1"]))


def test_course_number_only_when_cited_zone_matches():
    zone = [ev("E1", tool="zone_tendency", condition="zone=3", metric="zone_share")]
    assert value_errors(report_of(zone, GLANCE, "3번 코스 비율이 80%입니다.", ["E1"])) == []
    assert value_errors(report_of(zone, GLANCE, "4번 코스 비율이 80%입니다.", ["E1"]))


def test_unknown_unit_or_bare_number_is_error(report_with):
    assert find_number_errors(report_with("슬라이더가 2개입니다.", ["E1"]))
    assert find_number_errors(report_with("슬라이더가 80입니다.", ["E1"]))


def test_unknown_id_and_excluded_evidence_are_errors(report_with):
    assert find_number_errors(report_with("슬라이더입니다.", ["E9"]))
    excluded = [ev("E1", level="excluded", n=10)]
    assert find_number_errors(report_of(excluded, GLANCE, "슬라이더입니다.", ["E1"]))


def test_reference_outside_reference_section_is_error():
    ref = [ev("E1", level="reference", n=60)]
    assert value_errors(report_of(ref, MIX, "슬라이더입니다.", ["E1"]))
    assert value_errors(report_of(ref, REF, "슬라이더입니다.", ["E1"])) == []


def test_non_key_in_glance_is_error():
    normal = [ev("E1", level="normal")]
    assert value_errors(report_of(normal, GLANCE, "슬라이더입니다.", ["E1"]))
    assert value_errors(report_of(normal, COUNT, "슬라이더입니다.", ["E1"])) == []


def test_unknown_section_and_too_many_glance_sentences(report_with):
    assert find_number_errors(report_with("슬라이더입니다.", ["E1"], section="딴 섹션"))
    e1 = ev("E1")
    four = Report({GLANCE: [Sentence("슬라이더입니다.", ("E1",))] * 4}, [e1], "agent", "")
    assert find_number_errors(four)


def test_one_cited_valid_evidence_is_enough_but_numbers_come_from_cited_only():
    e1, e2 = ev("E1"), ev("E2", value=0.5, n=50, baseline=0.1, diff=0.4)
    assert value_errors(report_of([e1, e2], GLANCE, "50%입니다.", ["E1"]))
    assert value_errors(report_of([e1, e2], GLANCE, "50%입니다.", ["E1", "E2"])) == []


@pytest.mark.parametrize("text", [
    "70~90%입니다.", "70-90%입니다.", "70~90구입니다.", "10-20%p 높습니다.", "60-40으로 나뉩니다.",
    "80~90%입니다.",                       # 한쪽 끝이 참이어도 범위는 오류
    "분당 2400회전입니다.", "50볼넷입니다.", "95스트라이크존입니다.", "90볼입니다.",
    "21회입니다.", "4볼일 때입니다.", "3스트라이크에서는 80%입니다.", "1-3회에는 80%입니다.",
    "21~25회에는 80%입니다.",
])
def test_ranges_and_out_of_bounds_numbers_are_errors(report_with, text):
    assert find_number_errors(report_with(text, ["E1"]))


@pytest.mark.parametrize("text", [
    "2스트라이크에서는 80%입니다.", "3볼일 때 80%입니다.", "7회 이후 80%입니다.", "1~3회에는 80%입니다.",
    "2-1 카운트에서 80%입니다.", "0-2 카운트이면 80%입니다.", "20회까지 80%입니다.", "1스트라이크 이상이면 80%입니다.",
])
def test_baseball_numbers_still_pass(report_with, text):
    assert value_errors(report_with(text, ["E1"])) == []


@pytest.mark.parametrize("text", [
    "절반 가까이 던집니다.", "다른 구종보다 두 배 많습니다.", "세 배 높습니다.", "네 배입니다.",
    "열 번 중 여덟 번 던집니다.", "일곱 번 중 한 번 던집니다.", "팔십 퍼센트입니다.", "이십 프로입니다.",
])
def test_quantities_spelled_in_words_are_errors(report_with, text):
    assert find_number_errors(report_with(text, ["E1"]))


@pytest.mark.parametrize("text", [
    "여든 퍼센트입니다.", "여든 프로입니다.", "서른 퍼센트입니다.", "스물 프로입니다.", "스무 프로입니다.",
    "열여섯 번 중 열두 번 던집니다.", "열 중 여덟 던집니다.", "마흔 퍼센트입니다.", "쉰 프로입니다.",
    "예순 퍼센트입니다.", "일흔 프로입니다.", "아흔 퍼센트입니다.", "스물한 퍼센트입니다.",
    "서른다섯 프로입니다.", "열하나 퍼센트입니다.", "열둘 프로입니다.", "아흔아홉 퍼센트입니다.",
    "스물 한 개 중 열 개입니다.", "열 중 여덟이 슬라이더입니다.",
    "반반입니다.", "한 배 반 많습니다.", "열두 배 높습니다.",
])
def test_native_korean_number_words_are_errors(report_with, text):
    assert find_number_errors(report_with(text, ["E1"]))


@pytest.mark.parametrize("text", [
    "한 번 더 던집니다.", "두 구종을 섞어 던집니다.", "프로 선수입니다.", "세 번째 공입니다.",
    "이 중 슬라이더가 많습니다.", "경기 중 가장 많이 던집니다.", "카운트 중 가장 많이 던집니다.",
    "한가운데로 던집니다.", "반대로 던집니다.", "열세인 카운트입니다.",
])
def test_ordinary_words_pass(report_with, text):
    assert value_errors(report_with(text, ["E1"])) == []


def test_comma_before_one_digit_is_a_decimal_comma_not_a_thousands_comma(report_with):
    assert value_errors(report_with("120,0구입니다.", ["E1"])) == []   # 120.0으로 읽고 n=120이 참
    big = [ev("E1", n=1200)]
    assert value_errors(report_of(big, GLANCE, "120,0구입니다.", ["E1"]))  # 120.0은 1200이 아님
    assert value_errors(report_with("1,2,3구입니다.", ["E1"]))


# ---- 처음부터 끝까지 ----

def make_log():
    rows = []
    for k in range(160):  # 타석 160개, 타석마다 4구. 4번째 공(2스트라이크)은 대부분 슬라이더
        for i, (balls, strikes) in enumerate([(0, 0), (0, 1), (1, 1), (1, 2)], start=1):
            slider = (i == 4 and k % 5 != 0) or (i == 3 and k % 4 == 0)
            rows.append({
                "game_date": pd.Timestamp("2026-04-01") + pd.Timedelta(days=k // 4),
                "pitcher": "A", "batter_stand": "LR"[k % 2], "balls": balls, "strikes": strikes,
                "pitch_type": "SL" if slider else "FF", "at_bat_id": k, "pitch_no": i,
                "zone": (k + i) % 10, "inning": k % 9 + 1, "runners": ["있음", "없음"][k % 2],
                "speed_kmh": (134.0 if slider else 150.0) + (k % 5) * 0.3,
                "result": ["볼", "헛스윙", "파울", "아웃", "안타", "장타"][(k + i) % 6],
            })
    df = pd.DataFrame(rows)
    for name in ["at_bat_id", "pitch_no", "zone", "inning"]:
        df[name] = df[name].astype("Int64")
    available = {n for n in OPTIONAL_NAMES if n in df.columns and df[n].notna().any()}
    return PitchLog(df=df, unknown_pitches=[], available=available)


def test_end_to_end_two_strike_slider_habit(capsys):
    tools = ScoutingTools(make_log(), "A")
    evidence = tools.run_base()
    for name, args in [("drill_down", {"count_group": "two_strikes", "batter_stand": "L"}),
                       ("drill_down", {"runners": "on", "inning_group": "1-3"}),
                       ("pitch_result", {"pitch_type": "SL"}), ("sequence_tendency", {"previous_pitch": "FF"}),
                       ("recent_change", {})]:
        evidence += tools.run(name, args)
    report = build_basic_report(evidence, 640)

    assert find_number_errors(report) == []
    assert any("2스트라이크" in t and "슬라이더" in t for t in texts(report, GLANCE) + texts(report, CAREFUL))
    with capsys.disabled():
        print("\n[알림]", report.notice)
        for name, sentences in report.sections.items():
            print(f"\n## {name}")
            for s in sentences:
                print(f"- {s.text}  {s.evidence_ids}")
