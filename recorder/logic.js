// 경기는 이벤트 목록으로만 저장하고, 화면 상태와 CSV 줄은 매번 처음부터 다시 계산한다.
// 상태를 따로 저장하면 되돌리기와 어긋날 수 있기 때문이다.

// services/scouting_service.py의 PITCH_LABEL_KR과 같은 순서, 같은 이름 (계약 시험으로 확인)
const PITCH_LABELS = [
  ["FF", "포심 패스트볼"],
  ["SI", "싱커"],
  ["SL", "슬라이더"],
  ["CH", "체인지업"],
  ["ST", "스위퍼"],
  ["FC", "커터"],
  ["CU", "커브"],
  ["FS", "스플리터"],
  ["KC", "너클커브"],
  ["SV", "슬러브"],
  ["OTHER", "기타 구종"],
];
const MAIN_CODES = new Set(["FF", "SI", "SL", "CH", "FC", "CU"]);

export const PITCHES = PITCH_LABELS.map(([code, label]) => ({ code, label, main: MAIN_CODES.has(code) }));
export const RESULTS = ["볼", "루킹", "헛스윙", "파울", "아웃", "안타", "장타", "사구"];
export const RUNNER_VALUES = ["있음", "없음"];

const LABEL_BY_CODE = new Map(PITCH_LABELS);
const STAND_KR = { L: "좌", R: "우" };
const OUTS_PER_INNING = 3;
const CSV_HEADER = ["날짜", "투수", "타자 좌우", "볼", "스트라이크", "구종", "타석 번호", "공 순서",
  "코스", "결과", "구속", "이닝", "주자"];

export function newGame({ id, date, pitcher, startInning = 1 }) {
  const name = String(pitcher ?? "").trim();
  if (!name) throw new Error("투수 이름을 적어주세요");
  if (!Number.isInteger(startInning) || startInning < 1) throw new Error("시작 이닝은 1 이상이어야 합니다");
  return { id, date, startInning, events: [{ type: "pitcher", name }] };
}

export function addEvent(game, event) {
  const next = { ...game, events: [...game.events, event] };
  replay(next); // 규칙에 어긋나면 여기서 던진다
  return next;
}

export function undo(game) {
  if (game.events.length <= 1) return game;
  return { ...game, events: game.events.slice(0, -1) };
}

function initialState(game) {
  return {
    inning: game.startInning,
    outs: 0,
    balls: 0,
    strikes: 0,
    atBat: 0,
    pitchNo: 0,
    inAtBat: false,
    stand: null,
    pitcher: null,
    runners: "없음",
    pitchCount: 0,
  };
}

function endAtBat(state) {
  return { ...state, inAtBat: false, stand: null, balls: 0, strikes: 0 };
}

function addOuts(state, delta, startInning) {
  const outs = state.outs + delta;
  if (outs < 0) {
    // 낫아웃처럼 이닝이 넘어간 뒤에 아웃을 빼면 앞 이닝으로 돌아간다
    if (state.inning <= startInning || outs < -OUTS_PER_INNING) throw new Error("아웃은 0보다 작을 수 없습니다");
    return { ...state, inning: state.inning - 1, outs: OUTS_PER_INNING + outs };
  }
  if (outs < OUTS_PER_INNING) return { ...state, outs };
  // 이닝이 바뀌면 타석도 끝낸다. 같은 타자가 다음 이닝에 나오면 좌/우를 다시 누른다
  return endAtBat({ ...state, outs: 0, inning: state.inning + 1 });
}

function checkPitch(event) {
  if (!LABEL_BY_CODE.has(event.code)) throw new Error("모르는 구종입니다");
  if (!RESULTS.includes(event.result)) throw new Error("모르는 결과입니다");
  const zone = event.zone ?? null;
  if (zone !== null && !(Number.isInteger(zone) && zone >= 0 && zone <= 9)) {
    throw new Error("코스는 0~9 사이여야 합니다");
  }
  const speed = event.speed ?? null;
  if (speed !== null && !(typeof speed === "number" && Number.isFinite(speed) && speed > 0)) {
    throw new Error("구속은 0보다 큰 숫자여야 합니다");
  }
  return { zone, speed };
}

function applyResult(state, result) {
  if (result === "볼") {
    const balls = state.balls + 1;
    return balls >= 4 ? endAtBat(state) : { ...state, balls };
  }
  if (result === "루킹" || result === "헛스윙") {
    const strikes = state.strikes + 1;
    return strikes >= 3 ? addOuts(endAtBat(state), 1, Infinity) : { ...state, strikes };
  }
  if (result === "파울") {
    return { ...state, strikes: Math.min(state.strikes + 1, 2) };
  }
  if (result === "아웃") return addOuts(endAtBat(state), 1, Infinity);
  return endAtBat(state); // 안타, 장타, 사구
}

function step(state, event, game, rows) {
  switch (event.type) {
    case "pitcher": {
      const name = String(event.name ?? "").trim();
      if (!name) throw new Error("투수 이름을 적어주세요");
      return { ...state, pitcher: name };
    }
    case "batter":
      if (state.inAtBat) throw new Error("타석이 아직 끝나지 않았습니다. 잘못 눌렀다면 되돌리기를 누르세요");
      if (!(event.stand in STAND_KR)) throw new Error("타자 좌/우를 고르세요");
      return { ...state, inAtBat: true, stand: event.stand, atBat: state.atBat + 1, pitchNo: 0, balls: 0, strikes: 0 };
    case "pitch": {
      if (!state.inAtBat) throw new Error("타자 좌/우를 먼저 고르세요");
      const { zone, speed } = checkPitch(event);
      const pitchNo = state.pitchNo + 1;
      rows.push({
        date: game.date,
        pitcher: state.pitcher,
        stand: STAND_KR[state.stand],
        balls: state.balls,
        strikes: state.strikes,
        pitchLabel: LABEL_BY_CODE.get(event.code),
        atBat: state.atBat,
        pitchNo,
        zone,
        result: event.result,
        speed,
        inning: state.inning,
        runners: state.runners,
      });
      return applyResult({ ...state, pitchNo, pitchCount: state.pitchCount + 1 }, event.result);
    }
    case "outs":
      if (!Number.isInteger(event.delta)) throw new Error("아웃 고치기 값이 잘못됐습니다");
      return addOuts(state, event.delta, game.startInning);
    case "runners":
      if (!RUNNER_VALUES.includes(event.value)) throw new Error("주자는 있음 또는 없음입니다");
      return { ...state, runners: event.value };
    default:
      throw new Error("모르는 기록입니다");
  }
}

export function replay(game) {
  const rows = [];
  const state = game.events.reduce((s, event) => step(s, event, game, rows), initialState(game));
  return { rows, state };
}

function csvCell(value) {
  if (value === null || value === undefined) return "";
  let text = String(value);
  // 엑셀이 수식으로 실행하지 않게 한다
  if (typeof value === "string" && /^[=+\-@]/.test(text)) text = "'" + text;
  if (/[",\r\n]/.test(text)) text = '"' + text.replaceAll('"', '""') + '"';
  return text;
}

export function toCsv(rows) {
  const lines = rows.map((r) => [r.date, r.pitcher, r.stand, r.balls, r.strikes, r.pitchLabel, r.atBat,
    r.pitchNo, r.zone, r.result, r.speed, r.inning, r.runners].map(csvCell).join(","));
  return "﻿" + [CSV_HEADER.join(","), ...lines].map((line) => line + "\r\n").join("");
}

export function csvFileName(date) {
  return `투구기록_${date}.csv`;
}
