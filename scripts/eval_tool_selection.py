"""LLM이 질문에 맞는 도구와 입력값을 고르는지 20문항으로 잰다.

사용: ./venv/bin/python scripts/eval_tool_selection.py --backend ollama --model llama3.2:3b
결과는 output/metrics/tool_selection_v2.xlsx에 모델별로 쌓인다(같은 모델을 다시 재면 덮어씀).
"""

import argparse
import os
import json
import statistics
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.scouting_agent.llm_client import LLMClient, LLMError  # noqa: E402
from services.scouting_agent.tool_specs import DRILL_TOOL_SPECS  # noqa: E402

# v1(tool_selection_questions.xlsx -> tool_selection.xlsx)은 기록으로 남기고 건드리지 않는다.
QUESTIONS_PATH = ROOT / "data" / "eval" / "tool_selection_questions_v2.xlsx"
RESULT_PATH = ROOT / "output" / "metrics" / "tool_selection_v2.xlsx"
EVAL_TIMEOUT_SECONDS = 180  # 첫 호출은 모델 적재 때문에 오래 걸릴 수 있음
GATE_ACCURACY = 0.8

# 모든 모델에 똑같이 주는 중립 프롬프트. 점수를 보고 고치지 않는다.
SYSTEM_PROMPT = (
    "You answer questions about one baseball pitcher. "
    "If a question can be answered with one of the provided tools, call exactly one tool. "
    "Otherwise answer briefly without calling a tool."
)
RESULT_HEADER = ["model", "question", "expected_tool", "expected_args",
                 "actual_tool", "actual_args", "correct", "latency_sec", "error"]


def load_questions(path: Path = QUESTIONS_PATH) -> list[dict]:
    rows = list(load_workbook(path).active.iter_rows(min_row=2, values_only=True))
    return [{"question": q, "expected_tool": t or "", "expected_args": json.loads(a or "{}")}
            for q, t, a in rows if q]


def is_correct(expected_tool: str, expected_args: dict, calls) -> bool:
    """도구 이름과 입력값이 모두 맞아야 정답. 도구가 필요 없는 문항은 호출이 없어야 정답."""
    if not expected_tool:
        return not calls
    return len(calls) == 1 and calls[0].name == expected_tool and calls[0].args == expected_args


def run_model(backend: str, model: str, questions: list[dict]) -> tuple[list[list], float | None]:
    client = LLMClient(backend, model, timeout=EVAL_TIMEOUT_SECONDS)
    warmup = None
    start = time.perf_counter()
    try:  # 모델 적재 시간을 따로 재려고 점수에 안 넣는 호출을 먼저 한다
        client.chat([{"role": "user", "content": "hi"}])
        warmup = round(time.perf_counter() - start, 2)
    except LLMError as exc:
        print(f"warmup 실패: {exc}")
    rows = []
    for item in questions:
        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": item["question"]}]
        start = time.perf_counter()
        actual_tool, actual_args, error, correct = "", {}, "", False
        try:
            reply = client.chat(messages, DRILL_TOOL_SPECS)
            correct = is_correct(item["expected_tool"], item["expected_args"], reply.tool_calls)
            if reply.tool_calls:
                actual_tool, actual_args = reply.tool_calls[0].name, reply.tool_calls[0].args
                if len(reply.tool_calls) > 1:
                    actual_tool += f" (+{len(reply.tool_calls) - 1})"
        except LLMError as exc:
            error = str(exc)
        latency = round(time.perf_counter() - start, 2)
        rows.append([f"{backend}:{model}", item["question"], item["expected_tool"],
                     json.dumps(item["expected_args"], ensure_ascii=False), actual_tool,
                     json.dumps(actual_args, ensure_ascii=False), int(correct), latency, error])
        print(f"{'O' if correct else 'X'} {latency:6.2f}s  {item['question']}  -> {actual_tool} {actual_args} {error}")
    return rows, warmup


def save_results(model_key: str, rows: list[list], warmup: float | None, path: Path = RESULT_PATH) -> None:
    results, warmups = {}, {}
    if path.exists():
        wb = load_workbook(path)
        for r in wb["results"].iter_rows(min_row=2, values_only=True):
            results.setdefault(r[0], []).append(list(r))
        for r in wb["summary"].iter_rows(min_row=2, values_only=True):
            warmups[r[0]] = r[5]
    results[model_key] = rows
    warmups[model_key] = warmup

    wb = Workbook()
    summary = wb.active
    summary.title = "summary"
    summary.append(["model", "correct", "total", "accuracy", "errors", "warmup_sec", "median_latency_sec", "gate_80"])
    for key, model_rows in results.items():
        correct = sum(r[6] for r in model_rows)
        ok_latencies = [r[7] for r in model_rows if not r[8]]
        accuracy = correct / len(model_rows)
        summary.append([key, correct, len(model_rows), round(accuracy, 3), sum(1 for r in model_rows if r[8]),
                        warmups.get(key), round(statistics.median(ok_latencies), 2) if ok_latencies else None,
                        "PASS" if accuracy >= GATE_ACCURACY else "FAIL"])
    detail = wb.create_sheet("results")
    detail.append(RESULT_HEADER)
    for model_rows in results.values():
        for r in model_rows:
            detail.append(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["ollama", "groq"], required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    load_dotenv()
    if args.backend == "groq" and not os.environ.get("GROQ_API_KEY"):
        # 키 없이 돌리면 전부 오류로 0% 파일이 남아 게이트 실패로 오해된다
        sys.exit("GROQ_API_KEY가 없어 시험을 시작하지 않음 (.env 또는 환경변수에 설정)")
    rows, warmup = run_model(args.backend, args.model, load_questions())
    save_results(f"{args.backend}:{args.model}", rows, warmup)
    correct = sum(r[6] for r in rows)
    print(f"\n{args.backend}:{args.model} 정답 {correct}/{len(rows)} ({correct / len(rows):.0%}), warmup {warmup}s")


if __name__ == "__main__":
    main()
