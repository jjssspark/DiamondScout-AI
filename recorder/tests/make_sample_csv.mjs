// 예시 경기 하나를 이벤트로 만들어 CSV로 쓴다. 분석 탭과의 계약 시험(tests/test_recorder_contract.py)이 부른다.
// 사용: node make_sample_csv.mjs <출력 경로>  → 공 수를 출력
//       node make_sample_csv.mjs --labels    → 구종 [[code, label], ...] JSON 출력
import { writeFileSync } from "node:fs";
import { PITCHES, newGame, addEvent, replay, toCsv } from "../logic.js";

const arg = process.argv[2];
if (arg === "--labels") {
  process.stdout.write(JSON.stringify(PITCHES.map((p) => [p.code, p.label])));
  process.exit(0);
}
if (!arg) {
  process.stderr.write("출력 경로를 주세요\n");
  process.exit(1);
}

const p = (code, result, zone = null, speed = null) => ({ type: "pitch", code, result, zone, speed });
const events = [
  { type: "batter", stand: "R" },                       // 볼넷
  p("FF", "볼", 0, 146), p("SL", "볼", 0), p("FF", "루킹", 5), p("CH", "볼", 0), p("FF", "볼", 0),
  { type: "runners", value: "있음" },
  { type: "batter", stand: "L" },                       // 삼진
  p("SL", "헛스윙", 9), p("FF", "파울", 2), p("SL", "파울"), p("CU", "헛스윙", 8),
  { type: "outs", delta: 1 },                           // 도루 실패
  { type: "pitcher", name: "Lee" },
  { type: "runners", value: "없음" },
  { type: "batter", stand: "R" },                       // 범타로 이닝 끝
  p("SI", "아웃", 7, 141.5),
  { type: "batter", stand: "L" },
  p("FC", "안타", 4),
];

const game = events.reduce(
  (g, e) => addEvent(g, e),
  newGame({ id: "sample", date: "2026-05-03", pitcher: '=Kim, "Ace"' }),
);
const { rows } = replay(game);
writeFileSync(arg, toCsv(rows), "utf8");
process.stdout.write(String(rows.length));
