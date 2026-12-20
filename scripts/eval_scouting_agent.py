"""MLB 투수 20명으로 기본 리포트(A)와 에이전트 리포트(C)를 평가한다.

사용: ./venv/bin/python scripts/eval_scouting_agent.py          (A만)
      ./venv/bin/python scripts/eval_scouting_agent.py --agent  (C도. 무료 한도가 차면 멈추고, 다시 실행하면 이어서 함)
8월 31일까지의 기록으로 리포트를 만들고, 9월 이후 기록으로 같은 버릇이 이어지는지 확인한다.
"""

import argparse
import json
import random
import statistics
import sys
import time
from dataclasses import asdict
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.export_mlb_pitch_logs import load_raw, to_pitch_log  # noqa: E402
from services.scouting_agent.agent import ScoutingAgent, Step  # noqa: E402
from services.scouting_agent.evidence import MIN_N, Evidence, compare_share  # noqa: E402
from services.scouting_agent.llm_client import LLMRateLimitError, groq_from_env  # noqa: E402
from services.scouting_agent.pitch_log import PitchLog, load_pitch_log  # noqa: E402
from services.scouting_agent.report import GLANCE, Report, Sentence  # noqa: E402
from services.scouting_agent.tools import ScoutingTools  # noqa: E402
from services.scouting_agent.verifier import find_number_errors  # noqa: E402

SPLIT_DATE = "2025-08-31"
SEED = 42
PER_GROUP = 10
MIN_AFTER = 100
GROUPS = {"많음": (1500, 10**9), "적음": (500, 999)}
SMALL_SIZES = (50, 100, 300)
REQUIRED = ["날짜", "투수", "타자 좌우", "볼", "스트라이크", "구종"]
ROSTER_PATH = ROOT / "data" / "eval" / "agent_eval_pitchers.csv"
LOG_DIR = ROOT / "data" / "eval" / "mlb_logs"
AGENT_CACHE = LOG_DIR / "agent_reports.json"
RESULT_PATH = ROOT / "output" / "metrics" / "agent_eval.xlsx"
BLIND_DIR = ROOT / "output" / "agent_eval"
RESULT_COLUMNS = ["KEPT", "REVERSED", "UNKNOWN"]
NOT_CHECKED = "NOT_CHECKED"


# ---- 준비 ----

def pick_pitchers(table: pd.DataFrame) -> pd.DataFrame:
    """결과를 보기 전에 정해진 조건으로 뽑아 저장하고, 있으면 그 명단을 그대로 쓴다."""
    if ROSTER_PATH.exists():
        return pd.read_csv(ROSTER_PATH, dtype={"pitcher": str})
    before = table[table["날짜"] <= SPLIT_DATE].groupby("투수").size()
    after = table[table["날짜"] > SPLIT_DATE].groupby("투수").size().reindex(before.index, fill_value=0)
    rng = random.Random(SEED)
    rows = []
    for group, (low, high) in GROUPS.items():
        pool = sorted(before[before.between(low, high) & (after >= MIN_AFTER)].index)
        rows += [{"group": group, "pitcher": p, "before": before[p], "after": after[p]}
                 for p in rng.sample(pool, PER_GROUP)]
    roster = pd.DataFrame(rows)
    roster.to_csv(ROSTER_PATH, index=False)
    return roster


def save_log(table: pd.DataFrame, name: str) -> PitchLog:
    """실제 사용과 똑같이 파일로 저장한 뒤 앱의 파일 읽기를 거친다."""
    path = LOG_DIR / f"{name}.csv"
    table.to_csv(path, index=False)
    return load_pitch_log(str(path))


def run_report(agent: ScoutingAgent, log: PitchLog, pitcher: str) -> tuple[Report, list[Step], float]:
    start = time.perf_counter()
    *steps, report = agent.run(log, pitcher)
    return report, steps, time.perf_counter() - start


# ---- 9월 이후에도 같은 방향인가 ----

def _drill_call(e: Evidence) -> tuple[str, dict]:
    if e.tool == "pitch_result":
        return e.tool, {"pitch_type": e.pitch_type}
    return e.tool, dict(p.split("=", 1) for p in e.condition.split("&"))


def _later(e: Evidence, later: ScoutingTools, log: PitchLog) -> tuple[int, float | None]:
    """같은 조건을 나중 기록에서 다시 계산한 (공 개수, 차이)."""
    if e.tool == "zone_tendency":  # 도구는 상위 3개 코스만 주므로 직접 센다
        df = log.df.dropna(subset=["zone"])
        hit = df["zone"] == int(e.condition.split("=")[1])
        mine = df["pitch_type"] == e.pitch_type
        stats = compare_share(int((hit & mine).sum()), int(mine.sum()), int((hit & ~mine).sum()), int((~mine).sum()))
        return stats["n"], stats["diff"]
    if e.tool in ("count_tendency", "platoon_split"):
        found = later.run_base()
    else:
        name, args = _drill_call(e)
        found = later.run(name, args)
    key = (e.tool, e.condition, e.metric)
    group = [x for x in found if (x.tool, x.condition, x.metric) == key]
    same = [x for x in group if x.pitch_type == e.pitch_type]
    if same:
        return same[0].n, same[0].diff
    return (group[0].n, 0.0) if group else (0, None)  # 그 뒤로 안 던진 구종


def persistence(e: Evidence, later: ScoutingTools, log: PitchLog) -> str:
    n, diff = _later(e, later, log)
    if n < MIN_N or diff is None:
        return "UNKNOWN"
    return "KEPT" if diff * e.diff > 0 else "REVERSED"


def comparable(items: list[Evidence]) -> list[Evidence]:
    """좌타자와 우타자 비교는 같은 내용을 뒤집은 것이라 구종마다 한 번만 센다."""
    once = {}
    for e in items:
        if e.diff and e.tool != "recent_change":  # 최근 변화는 "그 시점의 최근"이라 나중 기록으로 다시 볼 수 없다
            once.setdefault(e.pitch_type if e.tool == "platoon_split" else e.id, e)
    return list(once.values())


def glance_evidence(report: Report) -> list[Evidence]:
    ids = {i for s in report.sections.get(GLANCE, []) for i in s.evidence_ids}
    return [e for e in report.evidence if e.id in ids]


def count_kept(items: list[Evidence], later: ScoutingTools, log: PitchLog) -> dict[str, int]:
    results = [persistence(e, later, log) for e in comparable(items)]
    return ({name: results.count(name) for name in RESULT_COLUMNS}
            | {NOT_CHECKED: sum(e.tool == "recent_change" and bool(e.diff) for e in items)})


# ---- C 방식 (무료 한도 때문에 이어서 실행) ----

def _to_json(report: Report) -> dict:
    return {"sections": {k: [asdict(s) for s in v] for k, v in report.sections.items()},
            "evidence": [asdict(e) for e in report.evidence], "source": report.source, "notice": report.notice}


def _from_json(d: dict) -> Report:
    sections = {k: [Sentence(s["text"], tuple(s["evidence_ids"])) for s in v] for k, v in d["sections"].items()}
    return Report(sections, [Evidence(**e) for e in d["evidence"]], d["source"], d["notice"])


class QuotaWatch:
    """하루 한도로 실패한 리포트는 에이전트 실력이 아니므로 결과에 넣지 않고 멈추려고 본다."""

    def __init__(self, llm):
        self._llm = llm
        self.daily_limit = False
        self.calls = 0

    def chat(self, messages, tools=None, timeout=None):
        self.calls += 1
        try:
            return self._llm.chat(messages, tools, timeout)
        except LLMRateLimitError as exc:
            self.daily_limit |= exc.retry_after > 60
            raise


def run_agent_reports(logs: dict[str, PitchLog]) -> dict[str, dict]:
    cache = json.loads(AGENT_CACHE.read_text(encoding="utf-8")) if AGENT_CACHE.exists() else {}
    llm = groq_from_env()
    if llm is None:
        sys.exit("GROQ_API_KEY가 없어 C 방식을 평가할 수 없음")
    for pitcher, log in logs.items():
        if pitcher in cache:
            continue
        watch = QuotaWatch(llm)
        report, steps, seconds = run_report(ScoutingAgent(watch), log, pitcher)
        if watch.daily_limit:
            print(f"하루 한도가 찼음. {len(cache)}/{len(logs)}명까지 저장함. 한도가 풀린 뒤 다시 실행")
            break
        cache[pitcher] = {"report": _to_json(report), "steps": [s.message for s in steps], "seconds": seconds,
                          "calls": watch.calls}
        AGENT_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        print(f"C {pitcher} {report.source} {seconds:.0f}초 호출 {watch.calls}")
        time.sleep(60)  # 앞 투수가 쓴 분당 토큰이 다음 투수의 시간에 섞이지 않게 한다
    return cache


# ---- 결과 ----

def result_row(method: str, group: str, pitcher: str, report: Report, seconds: float,
               later: ScoutingTools, later_log: PitchLog) -> dict:
    picks = glance_evidence(report)
    return {"method": method, "group": group, "pitcher": pitcher, "source": report.source,
            "number_errors": len(find_number_errors(report)), "seconds": round(seconds, 2),
            "glance": len(picks), **count_kept(picks, later, later_log)}


def write_sheet(wb: Workbook, title: str, rows: list[dict]) -> None:
    sheet = wb.create_sheet(title)
    if rows:
        columns = list(dict.fromkeys(name for row in rows for name in row))
        sheet.append(columns)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append([row.get(name) for name in columns])


def kept_rate(rows: list[dict]) -> str:
    kept, reversed_, unknown = (sum(r[c] for r in rows) for c in RESULT_COLUMNS)
    total = kept + reversed_
    return f"{kept}/{total} ({kept / total:.1%}), 판단 불가 {unknown}" if total else f"없음, 판단 불가 {unknown}"


def _as_text(report: Report) -> str:
    parts = [f"[{name}]\n" + "\n".join(f"- {s.text}" for s in sentences)
             for name, sentences in report.sections.items() if sentences]
    return "\n\n".join(parts)


def write_blind_files(pairs: dict[str, tuple[Report, Report]]) -> None:
    """어느 쪽이 A인지 모르게 섞은 비교표와 정답을 따로 저장한다. 이미 있으면 채점 중일 수 있어 건드리지 않는다."""
    path = BLIND_DIR / "blind_compare.xlsx"
    if path.exists():
        return
    BLIND_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    order = rng.sample(list(pairs), len(pairs))
    sheet_wb, answer_wb = Workbook(), Workbook()
    sheet, answers = sheet_wb.active, answer_wb.active
    sheet.append(["번호", "리포트 1", "리포트 2", "더 나은 쪽 (1, 2, 같음)", "높다/낮다가 반대로 쓰인 문장", "메모"])
    answers.append(["번호", "투수", "리포트 1", "리포트 2"])
    for number, pitcher in enumerate(order, start=1):
        methods = rng.sample(["A", "C"], 2)
        reports = dict(zip("AC", pairs[pitcher]))
        sheet.append([number, *(_as_text(reports[m]) for m in methods)])
        answers.append([number, pitcher, *methods])
    for column, width in zip("ABCDEF", (6, 70, 70, 16, 40, 30)):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "A2"
    sheet_wb.save(path)
    answer_wb.save(BLIND_DIR / "blind_answers.xlsx")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent", action="store_true", help="에이전트(C)도 실행")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    table = to_pitch_log(load_raw()).sort_values(["날짜", "타석 번호", "공 순서"])
    roster = pick_pitchers(table)
    basic = ScoutingAgent(None)
    logs, later, a_reports = {}, {}, {}
    rows, level_rows, simple_rows, small_rows = [], [], [], []
    for _, (group, pitcher, *_rest) in roster.iterrows():
        mine = table[table["투수"] == pitcher]
        before, after = mine[mine["날짜"] <= SPLIT_DATE], mine[mine["날짜"] > SPLIT_DATE]
        logs[pitcher] = save_log(before, f"{pitcher}_before")
        after_log = save_log(after, f"{pitcher}_after")
        later[pitcher] = (ScoutingTools(after_log, pitcher), after_log)

        report, _, seconds = run_report(basic, logs[pitcher], pitcher)
        a_reports[pitcher] = report
        rows.append(result_row("A", group, pitcher, report, seconds, *later[pitcher]))
        for level in ("key", "normal"):
            found = [e for e in report.evidence if e.level == level]
            level_rows.append({"level": level, "group": group, "pitcher": pitcher, "evidence": len(found),
                               **count_kept(found, *later[pitcher])})

        simple, _, _ = run_report(basic, save_log(before[REQUIRED], f"{pitcher}_simple"), pitcher)
        simple_rows.append({"pitcher": pitcher, "number_errors": len(find_number_errors(simple)),
                            "sentences": sum(map(len, simple.sections.values()))})
        for size in SMALL_SIZES:
            small, _, _ = run_report(basic, save_log(before.tail(size), f"{pitcher}_{size}"), pitcher)
            keys = [e for e in small.evidence if e.level == "key"]
            small_rows.append({"size": size, "pitcher": pitcher, "number_errors": len(find_number_errors(small)),
                               "key": len(comparable(keys)), **count_kept(keys, *later[pitcher])})

    cache = run_agent_reports(logs) if args.agent else {}
    groups = dict(zip(roster["pitcher"], roster["group"]))
    for pitcher, item in cache.items():
        rows.append(result_row("C", groups[pitcher], pitcher, _from_json(item["report"]), item["seconds"],
                               *later[pitcher]) | {"calls": item["calls"]})

    summary = []
    for method in ("A", "C"):
        mine = [r for r in rows if r["method"] == method]
        if mine:
            times = [r["seconds"] for r in mine]
            summary += [
                {"항목": f"{method} 리포트 수", "결과": len(mine)},
                {"항목": f"{method} 숫자 오류", "결과": sum(r["number_errors"] for r in mine)},
                {"항목": f"{method} 한눈에 보기가 9월 이후에도 같은 방향", "결과": kept_rate(mine)},
                {"항목": f"{method} 시간(초) 중앙값 / 최대", "결과": f"{statistics.median(times):.2f} / {max(times):.2f}"}]
    if cache:
        fallback = sum(r["method"] == "C" and r["source"] == "basic" for r in rows)
        summary.append({"항목": "C가 기본 리포트로 바뀐 수", "결과": f"{fallback}/{len(cache)}"})
    for level, name in (("key", "핵심"), ("normal", "핵심이 아닌 것(비교용)")):
        summary.append({"항목": f"모든 근거 중 {name}의 유지", "결과": kept_rate([r for r in level_rows if r["level"] == level])})
    summary.append({"항목": "필수 6개 항목만: 리포트 수 / 숫자 오류",
                    "결과": f"{len(simple_rows)} / {sum(r['number_errors'] for r in simple_rows)}"})
    for size in SMALL_SIZES:
        mine = [r for r in small_rows if r["size"] == size]
        summary.append({"항목": f"최근 {size}구만: 투수당 핵심 중앙값, 유지",
                        "결과": f"{statistics.median(r['key'] for r in mine)}개, {kept_rate(mine)}"})

    wb = Workbook()
    wb.remove(wb.active)
    for title, data in (("summary", summary), ("reports", rows), ("levels", level_rows), ("required_only", simple_rows),
                        ("small_logs", small_rows)):
        write_sheet(wb, title, data)
    RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(RESULT_PATH)
    for line in summary:
        print(line["항목"], "=>", line["결과"])
    if len(cache) == len(roster):
        # 기본 리포트로 바뀐 C는 A와 같은 글이라 비교할 거리가 없어 뺀다
        agent_made = {p: _from_json(cache[p]["report"]) for p in cache}
        write_blind_files({p: (a_reports[p], r) for p, r in agent_made.items() if r.source == "agent"})


if __name__ == "__main__":
    main()
