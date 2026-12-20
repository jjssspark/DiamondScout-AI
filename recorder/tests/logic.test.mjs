import { test } from "node:test";
import assert from "node:assert/strict";
import {
  PITCHES, RESULTS, newGame, addEvent, undo, replay, toCsv, csvFileName,
} from "../logic.js";

const start = () => newGame({ id: "g1", date: "2026-05-03", pitcher: "Kim" });
const batter = (stand = "R") => ({ type: "batter", stand });
const pitch = (result, extra = {}) => ({ type: "pitch", code: "FF", result, zone: null, speed: null, ...extra });

function play(game, events) {
  return events.reduce((g, e) => addEvent(g, e), game);
}

function deepFreeze(value) {
  if (value && typeof value === "object") {
    Object.values(value).forEach(deepFreeze);
    Object.freeze(value);
  }
  return value;
}

test("ball four ends at-bat and next at-bat starts 0-0", () => {
  let g = play(start(), [batter(), pitch("볼"), pitch("볼"), pitch("볼"), pitch("볼")]);
  let { state } = replay(g);
  assert.equal(state.inAtBat, false);
  assert.equal(state.atBat, 1);
  assert.equal(state.outs, 0);
  g = addEvent(g, batter("R"));
  state = replay(g).state;
  assert.equal(state.atBat, 2);
  assert.equal(state.balls, 0);
  assert.equal(state.strikes, 0);
  assert.equal(state.pitchNo, 0);
});

test("rows record count before the pitch", () => {
  const g = play(start(), [batter(), pitch("볼"), pitch("루킹"), pitch("파울")]);
  const counts = replay(g).rows.map((r) => [r.balls, r.strikes]);
  assert.deepEqual(counts, [[0, 0], [1, 0], [1, 1]]);
  assert.deepEqual(replay(g).rows.map((r) => r.pitchNo), [1, 2, 3]);
});

test("foul with two strikes keeps count", () => {
  const g = play(start(), [batter(), pitch("루킹"), pitch("루킹"), pitch("파울")]);
  const { state } = replay(g);
  assert.equal(state.strikes, 2);
  assert.equal(state.inAtBat, true);
});

test("strikeout adds out, third out rolls inning", () => {
  const k = [batter(), pitch("루킹"), pitch("헛스윙"), pitch("헛스윙")];
  let g = play(start(), k);
  assert.equal(replay(g).state.outs, 1);
  g = play(g, [...k, ...k]);
  const { state, rows } = replay(g);
  assert.equal(state.inning, 2);
  assert.equal(state.outs, 0);
  assert.equal(rows.at(-1).inning, 1);
});

test("in-play out adds out; hit and HBP do not", () => {
  let g = play(start(), [batter(), pitch("아웃")]);
  assert.equal(replay(g).state.outs, 1);
  for (const result of ["안타", "장타", "사구"]) {
    g = play(g, [batter(), pitch(result)]);
    assert.equal(replay(g).state.outs, 1);
    assert.equal(replay(g).state.inAtBat, false);
  }
});

test("pitch before batter throws", () => {
  assert.throws(() => addEvent(start(), pitch("볼")), /타자 좌\/우를 먼저/);
  const walked = play(start(), [batter(), pitch("볼"), pitch("볼"), pitch("볼"), pitch("볼")]);
  assert.throws(() => addEvent(walked, pitch("볼")), /타자 좌\/우를 먼저/);
});

test("batter during at-bat throws", () => {
  const g = play(start(), [batter(), pitch("볼")]);
  assert.throws(() => addEvent(g, batter("L")), Error);
});

test("undo restores previous state exactly", () => {
  const events = [batter(), pitch("볼"), pitch("루킹"), pitch("아웃"), batter("L"),
    pitch("파울"), { type: "runners", value: "있음" }, pitch("안타"), batter(), pitch("볼")];
  const full = play(start(), events);
  const nine = play(start(), events.slice(0, 9));
  assert.deepEqual(replay(undo(full)), replay(nine));
});

test("undo never removes first pitcher event", () => {
  const g = start();
  assert.deepEqual(undo(g).events, g.events);
  assert.equal(undo(undo(addEvent(g, batter()))).events.length, 1);
});

test("pitcher change keeps outs and at-bat numbers", () => {
  const g = play(start(), [batter(), pitch("아웃"), { type: "pitcher", name: "Lee" },
    batter("L"), pitch("볼")]);
  const { state, rows } = replay(g);
  assert.equal(state.outs, 1);
  assert.equal(state.atBat, 2);
  assert.equal(state.pitcher, "Lee");
  assert.equal(rows.at(-1).pitcher, "Lee");
  assert.equal(rows.at(-1).atBat, 2);
  assert.equal(rows[0].pitcher, "Kim");
});

test("manual out correction rolls inning and undoes", () => {
  const two = play(start(), [batter(), pitch("아웃"), batter(), pitch("아웃")]);
  const rolled = addEvent(two, { type: "outs", delta: 1 });
  assert.equal(replay(rolled).state.inning, 2);
  assert.equal(replay(rolled).state.outs, 0);
  const back = replay(undo(rolled)).state;
  assert.equal(back.inning, 1);
  assert.equal(back.outs, 2);
});

test("outs delta cannot make outs negative", () => {
  assert.throws(() => addEvent(start(), { type: "outs", delta: -1 }), /아웃/);
});

test("speed and zone stay on their pitch only", () => {
  const g = play(start(), [batter(), pitch("볼", { zone: 0, speed: 145 }), pitch("볼")]);
  const { rows } = replay(g);
  assert.equal(rows[0].zone, 0);
  assert.equal(rows[0].speed, 145);
  assert.equal(rows[1].zone, null);
  assert.equal(rows[1].speed, null);
  const csvLines = toCsv(rows).split("\r\n");
  assert.equal(csvLines[1].split(",")[8], "0");
  assert.equal(csvLines[2].split(",")[8], "");
});

test("bad zone, speed, pitch code and result throw", () => {
  const g = play(start(), [batter()]);
  assert.throws(() => addEvent(g, pitch("볼", { zone: 10 })), /코스/);
  assert.throws(() => addEvent(g, pitch("볼", { speed: -3 })), /구속/);
  assert.throws(() => addEvent(g, pitch("볼", { code: "XX" })), /구종/);
  assert.throws(() => addEvent(g, pitch("홈런")), /결과/);
});

test("runners value applies to following pitches", () => {
  const g = play(start(), [batter(), pitch("볼"), { type: "runners", value: "있음" }, pitch("볼")]);
  assert.deepEqual(replay(g).rows.map((r) => r.runners), ["없음", "있음"]);
});

test("csv has bom, header order and crlf", () => {
  const g = play(start(), [batter("L"), pitch("헛스윙", { code: "SL", zone: 5, speed: 132.5 })]);
  const csv = toCsv(replay(g).rows);
  assert.ok(csv.startsWith("﻿날짜,투수,타자 좌우,볼,스트라이크,구종,타석 번호,공 순서,코스,결과,구속,이닝,주자\r\n"));
  assert.equal(csv.split("\r\n")[1], "2026-05-03,Kim,좌,0,0,슬라이더,1,1,5,헛스윙,132.5,1,없음");
  assert.equal(csvFileName("2026-05-03"), "투구기록_2026-05-03.csv");
});

test("csv escapes names", () => {
  const g1 = play(newGame({ id: "a", date: "2026-05-03", pitcher: "=SUM(A1)" }), [batter(), pitch("볼")]);
  assert.equal(toCsv(replay(g1).rows).split("\r\n")[1].split(",")[1], "'=SUM(A1)");
  const g2 = play(newGame({ id: "b", date: "2026-05-03", pitcher: 'Kim, "Ace"' }), [batter(), pitch("볼")]);
  assert.ok(toCsv(replay(g2).rows).split("\r\n")[1].startsWith('2026-05-03,"Kim, ""Ace""",'));
});

test("inputs are not mutated", () => {
  const g = deepFreeze(play(start(), [batter(), pitch("볼")]));
  const next = addEvent(g, pitch("볼"));
  assert.equal(next.events.length, 4);
  assert.equal(undo(g).events.length, 2);
  assert.equal(g.events.length, 3);
});

test("main pitches are the six", () => {
  const main = new Set(PITCHES.filter((p) => p.main).map((p) => p.code));
  assert.deepEqual(main, new Set(["FF", "SI", "SL", "CH", "FC", "CU"]));
  assert.equal(PITCHES.at(-1).code, "OTHER");
  assert.deepEqual(RESULTS, ["볼", "루킹", "헛스윙", "파울", "아웃", "안타", "장타", "사구"]);
});

test("start inning is used", () => {
  const g = newGame({ id: "x", date: "2026-05-03", pitcher: "Kim", startInning: 5 });
  assert.equal(replay(g).state.inning, 5);
});

test("out minus after inning roll returns to previous inning", () => {
  // 2아웃에서 삼진인데 낫아웃으로 타자가 살아남: 아웃 −1로 맞춘다
  const k = [batter(), pitch("루킹"), pitch("루킹"), pitch("루킹")];
  const rolled = play(start(), [batter(), pitch("아웃"), batter(), pitch("아웃"), ...k]);
  assert.equal(replay(rolled).state.inning, 2);
  const fixed = play(rolled, [{ type: "outs", delta: -1 }, batter("L"), pitch("볼")]);
  const { state, rows } = replay(fixed);
  assert.equal(state.inning, 1);
  assert.equal(state.outs, 2);
  assert.equal(rows.at(-1).inning, 1);
});

test("out minus cannot go before start inning", () => {
  const g = newGame({ id: "x", date: "2026-05-03", pitcher: "Kim", startInning: 3 });
  assert.throws(() => addEvent(g, { type: "outs", delta: -1 }), /아웃/);
});
