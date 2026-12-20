import { test } from "node:test";
import assert from "node:assert/strict";
import { STORAGE_KEY, loadGames, saveGame, deleteGame, knownPitchers } from "../storage.js";
import { newGame, addEvent } from "../logic.js";

function memoryStore() {
  const data = new Map();
  return {
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: (k) => data.delete(k),
  };
}

const game = (id, pitcher, date = "2026-05-03") => newGame({ id, date, pitcher });

test("round trip", () => {
  const store = memoryStore();
  const g = addEvent(game("a", "Kim"), { type: "batter", stand: "L" });
  assert.equal(saveGame(store, g), true);
  assert.deepEqual(loadGames(store), [g]);
});

test("replaces same id", () => {
  const store = memoryStore();
  saveGame(store, game("a", "Kim"));
  saveGame(store, game("b", "Lee"));
  const changed = addEvent(game("a", "Kim"), { type: "batter", stand: "R" });
  saveGame(store, changed);
  const games = loadGames(store);
  assert.equal(games.length, 2);
  assert.deepEqual(games.find((g) => g.id === "a"), changed);
});

test("broken json gives empty list", () => {
  const store = memoryStore();
  store.setItem(STORAGE_KEY, "{not json");
  assert.deepEqual(loadGames(store), []);
  store.setItem(STORAGE_KEY, '{"a":1}');
  assert.deepEqual(loadGames(store), []);
});

test("saveGame returns false when storage throws", () => {
  const store = { ...memoryStore(), setItem: () => { throw new Error("QuotaExceededError"); } };
  assert.equal(saveGame(store, game("a", "Kim")), false);
});

test("deleteGame", () => {
  const store = memoryStore();
  saveGame(store, game("a", "Kim"));
  saveGame(store, game("b", "Lee"));
  assert.equal(deleteGame(store, "a"), true);
  assert.deepEqual(loadGames(store).map((g) => g.id), ["b"]);
});

test("knownPitchers recent first unique", () => {
  let a = game("a", "Kim", "2026-05-01");
  a = addEvent(a, { type: "pitcher", name: "Park" });
  const b = game("b", "Lee", "2026-05-03");
  const c = game("c", "Kim", "2026-05-02");
  assert.deepEqual(knownPitchers([a, b, c]), ["Lee", "Kim", "Park"]);
});
