// 화면만 맡는다. 계산은 logic.js, 저장은 storage.js가 한다.
// 사용자가 적은 글자는 textContent로만 넣는다 (innerHTML을 쓰지 않음).
import { PITCHES, RESULTS, newGame, addEvent, undo, replay, toCsv, csvFileName } from "./logic.js";
import { loadGames, saveGame, deleteGame, knownPitchers } from "./storage.js";

const root = document.getElementById("app");
const saveErrorBar = document.getElementById("save-error");
const STRIKE_RESULTS = new Set(["루킹", "헛스윙", "파울"]);
const PLAY_RESULTS = new Set(["아웃", "안타", "장타", "사구"]);
const LABEL = new Map(PITCHES.map((p) => [p.code, p.label]));
const RECENT_COUNT = 3;

function openStore() {
  try {
    const store = window.localStorage;
    store.getItem("ds-probe");
    return store;
  } catch {
    // 저장소를 못 쓰는 브라우저: 기록은 화면에만 남고 저장 실패 띠가 뜬다
    return { getItem: () => null, setItem: () => { throw new Error("no storage"); }, removeItem: () => {} };
  }
}
const store = openStore();

let ui = {
  screen: "list",
  game: null,
  pickedCode: null,
  zoneFor: null,
  showMore: false,
  speed: null,
  message: "",
  isError: false,
  confirmDelete: null,
  detailsOpen: false,
  draft: null,
  leaveWarning: false,
};

// 경기를 열거나 나갈 때 앞 경기에서 남은 입력 상태(구속, 더 보기 등)를 지운다
const FRESH_RECORD = {
  pickedCode: null, zoneFor: null, speed: null, showMore: false, detailsOpen: false, leaveWarning: false,
};

function setUi(patch) {
  ui = { ...ui, ...patch };
  render();
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key.startsWith("aria-") || key === "list" || key === "role") node.setAttribute(key, value);
    else node[key] = value;
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === "object" ? child : document.createTextNode(String(child)));
  }
  return node;
}

const button = (text, onclick, cls = "") => el("button", { type: "button", class: cls, onclick }, text);

function today() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function newId() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function persist(game) {
  saveErrorBar.hidden = saveGame(store, game);
}

function tryAdd(event, patch = {}) {
  try {
    const game = addEvent(ui.game, event);
    persist(game);
    setUi({ game, message: "", isError: false, ...patch });
    return true;
  } catch (error) {
    setUi({ message: error.message, isError: true });
    return false;
  }
}

function exportGame(game) {
  const { rows } = replay(game);
  if (rows.length === 0) {
    setUi({ message: "내보낼 공이 없습니다", isError: true });
    return;
  }
  const url = URL.createObjectURL(new Blob([toCsv(rows)], { type: "text/csv;charset=utf-8" }));
  const link = el("a", { href: url, download: csvFileName(game.date) });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  setUi({ message: `${rows.length}구를 파일로 내보냈습니다`, isError: false });
}

function pitchersOf(game) {
  return [...new Set(game.events.filter((e) => e.type === "pitcher").map((e) => e.name))];
}

function promptLine() {
  return el("p", { class: ui.isError ? "prompt error" : "prompt", role: ui.isError ? "alert" : null }, ui.message);
}

// ---- 경기 목록 ----

function gameCard(game) {
  let summary;
  try {
    const { rows, state } = replay(game);
    summary = `공 ${rows.length}개 · ${state.inning}회`;
  } catch {
    summary = "읽을 수 없는 기록";
  }
  const actions = ui.confirmDelete === game.id
    ? [
      el("p", {}, "이 경기를 지울까요? 내보내지 않은 기록은 되돌릴 수 없습니다."),
      el("div", { class: "row" },
        button("지우기", () => {
          saveErrorBar.hidden = deleteGame(store, game.id);
          setUi({ confirmDelete: null });
        }, "danger solid"),
        button("취소", () => setUi({ confirmDelete: null }), "quiet")),
    ]
    : el("div", { class: "row" },
      button("열기", () => setUi({ ...FRESH_RECORD, screen: "record", game, message: "", isError: false }), "primary"),
      button("내보내기", () => exportGame(game)),
      button("지우기", () => setUi({ confirmDelete: game.id }), "danger"));
  return el("div", { class: "game-card" },
    el("div", { class: "title" }, `${game.date} · ${pitchersOf(game).join(", ")}`),
    el("div", { class: "meta" }, summary),
    actions);
}

function renderList() {
  const games = [...loadGames(store)].sort((a, b) => String(b.date).localeCompare(String(a.date)));
  return [
    el("h1", {}, "투구 기록"),
    el("div", { class: "notes" },
      el("p", {}, "경기가 끝나면 꼭 내보내기"),
      el("p", {}, "아이폰은 홈 화면에 추가해서 쓰기"),
      el("p", { class: "hint" }, "기록은 이 기기에만 저장되고 어디로도 보내지 않습니다.")),
    button("새 경기", () => setUi({ screen: "setup", message: "", isError: false }), "primary"),
    promptLine(),
    el("h2", {}, "지난 경기"),
    games.length
      ? el("div", { class: "stack" }, games.map(gameCard))
      : el("p", { class: "empty" }, "아직 기록한 경기가 없습니다."),
  ];
}

// ---- 경기 시작 ----

function renderSetup() {
  // 오류로 다시 그려도 적던 값이 남도록 ui.draft에 둔다 (다시 그리지는 않음)
  const draft = ui.draft ?? { date: today(), name: "", inning: "1" };
  const keep = (field) => (e) => { ui = { ...ui, draft: { ...draft, ...ui.draft, [field]: e.target.value } }; };
  const dateInput = el("input", { type: "date", id: "game-date", value: draft.date, oninput: keep("date") });
  const nameInput = el("input", {
    type: "text", id: "pitcher-name", list: "pitcher-names", autocomplete: "off", value: draft.name, oninput: keep("name"),
  });
  const inningInput = el("input", {
    type: "number", id: "start-inning", min: 1, value: draft.inning, inputMode: "numeric", oninput: keep("inning"),
  });
  const names = el("datalist", { id: "pitcher-names" },
    knownPitchers(loadGames(store)).map((name) => el("option", { value: name })));
  const start = () => {
    if (!dateInput.value) {
      setUi({ message: "날짜를 고르세요", isError: true });
      return;
    }
    try {
      const game = newGame({
        id: newId(), date: dateInput.value, pitcher: nameInput.value, startInning: Number(inningInput.value),
      });
      persist(game);
      setUi({
        ...FRESH_RECORD, screen: "record", game, draft: null,
        message: "타자 좌/우를 고르세요", isError: false,
      });
    } catch (error) {
      setUi({ message: error.message, isError: true });
    }
  };
  return [
    el("h1", {}, "새 경기"),
    el("label", { htmlFor: "game-date" }, "날짜"), dateInput,
    el("label", { htmlFor: "pitcher-name" }, "투수 이름"), nameInput, names,
    el("label", { htmlFor: "start-inning" }, "시작 이닝"), inningInput,
    promptLine(),
    el("div", { class: "row" },
      button("시작", start, "primary"),
      button("취소", () => setUi({ screen: "list", draft: null, message: "", isError: false }), "quiet")),
  ];
}

// ---- 기록 ----

function scoreboard(state) {
  const cell = (k, v) => el("div", {}, el("div", { class: "k" }, k), el("div", { class: "v" }, v));
  const who = state.inAtBat
    ? `투수 ${state.pitcher} · ${state.atBat}번째 타석 · ${state.stand === "L" ? "좌타" : "우타"}`
    : `투수 ${state.pitcher} · 다음 타석 대기`;
  return el("div", { class: "scoreboard" },
    cell("이닝", `${state.inning}회`),
    cell("아웃", state.outs),
    cell("B-S", `${state.balls}-${state.strikes}`),
    cell("공", state.pitchCount),
    el("div", { class: "who" }, who));
}

function zonePanel() {
  const last = ui.game.events.at(-1);
  if (ui.zoneFor !== ui.game.events.length - 1 || last?.type !== "pitch") return null;
  const setZone = (zone) => {
    try {
      const game = addEvent(undo(ui.game), { ...last, zone });
      persist(game);
      setUi({ game, zoneFor: null, message: "", isError: false });
    } catch (error) {
      setUi({ message: error.message, isError: true });
    }
  };
  const cells = Array.from({ length: 9 }, (_, i) => button(String(i + 1), () => setZone(i + 1)));
  return el("section", { class: "panel", "aria-label": "코스" },
    el("div", { class: "panel-title" }, `방금 공 코스 (포수 시점) · ${LABEL.get(last.code)} ${last.result}`),
    el("div", { class: "zone" },
      el("div", { class: "grid cols-3" }, cells),
      el("div", { class: "row zone-out" },
        button("존 밖", () => setZone(0)),
        button("건너뛰기", () => setUi({ zoneFor: null }), "quiet"))));
}

function resultClass(result) {
  if (STRIKE_RESULTS.has(result)) return "result-strike";
  if (PLAY_RESULTS.has(result)) return "result-play";
  return "";
}

function actionPanel(state) {
  if (!state.inAtBat) {
    const pick = (stand) => tryAdd({ type: "batter", stand }, { zoneFor: null });
    return el("section", { class: "panel" },
      el("div", { class: "panel-title" }, "새 타석: 타자"),
      el("div", { class: "grid cols-2 stand" }, button("좌타", () => pick("L")), button("우타", () => pick("R"))));
  }
  if (ui.pickedCode) {
    const choose = (result) => {
      const event = { type: "pitch", code: ui.pickedCode, result, zone: null, speed: ui.speed };
      tryAdd(event, { pickedCode: null, speed: null, showMore: false, zoneFor: ui.game.events.length });
    };
    return el("section", { class: "panel" },
      el("div", { class: "panel-title" }, `결과 · ${LABEL.get(ui.pickedCode)}`),
      el("div", { class: "grid cols-4" }, RESULTS.map((r) => button(r, () => choose(r), resultClass(r)))),
      el("div", { class: "row", style: "margin-top:8px" },
        button("구종 다시 고르기", () => setUi({ pickedCode: null }), "quiet")));
  }
  const pick = (code) => setUi({ pickedCode: code, zoneFor: null, message: "", isError: false });
  const shown = PITCHES.filter((p) => p.main || ui.showMore);
  return el("section", { class: "panel" },
    el("div", { class: "panel-title" }, ui.speed ? `구종 · 다음 공 구속 ${ui.speed}` : "구종"),
    el("div", { class: "grid cols-3" }, shown.map((p) => button(p.label, () => pick(p.code)))),
    el("div", { class: "row", style: "margin-top:8px" },
      button(ui.showMore ? "접기" : "더 보기", () => setUi({ showMore: !ui.showMore }), "quiet")));
}

function recentList(rows) {
  if (rows.length === 0) return null;
  const items = rows.slice(-RECENT_COUNT).reverse().map((r) => el("li", {},
    `${r.atBat}타석 ${r.pitchNo}구 · ${r.pitchLabel} · ${r.result} · ${r.balls}-${r.strikes}`
      + (r.zone === null ? "" : ` · 코스 ${r.zone}`) + (r.speed === null ? "" : ` · ${r.speed}`)));
  return el("ol", { class: "recent", "aria-label": "최근 공" }, items);
}

function moreOptions(state) {
  const speedInput = el("input", {
    type: "number", id: "speed", inputMode: "decimal", min: 1, step: "0.1",
    value: ui.speed ?? "", placeholder: "예: 145",
    // 적는 동안 다시 그리지 않는다. 다시 그리면 바로 누른 구종 버튼이 사라져 첫 탭이 먹히지 않는다
    oninput: (e) => {
      const text = e.target.value.trim();
      const value = Number(text);
      ui = { ...ui, speed: text !== "" && Number.isFinite(value) && value > 0 ? value : null };
    },
    onchange: (e) => {
      const text = e.target.value.trim();
      if (text !== "" && ui.speed === null) setUi({ message: "구속은 0보다 큰 숫자여야 합니다", isError: true });
    },
  });
  const nameInput = el("input", { type: "text", id: "new-pitcher", list: "pitcher-names", autocomplete: "off" });
  const names = el("datalist", { id: "pitcher-names" },
    knownPitchers(loadGames(store)).map((name) => el("option", { value: name })));
  const runner = (value) => button(value, () => {
    if (state.runners !== value) tryAdd({ type: "runners", value });
  }, state.runners === value ? "on" : "quiet");
  return el("details", {
    open: ui.detailsOpen,
    ontoggle: (e) => { ui = { ...ui, detailsOpen: e.target.open }; },
  },
  el("summary", {}, "더 보기: 구속 · 주자 · 아웃 · 투수"),
  el("label", { htmlFor: "speed" }, "구속 (km/h)"), speedInput,
  el("p", { class: "hint" }, "다음 공 하나에만 붙습니다."),
  el("label", {}, "주자"), el("div", { class: "row" }, runner("없음"), runner("있음")),
  el("label", {}, `아웃 수 직접 고치기 (지금 ${state.outs})`),
  el("div", { class: "row" },
    button("아웃 −1", () => tryAdd({ type: "outs", delta: -1 }, { zoneFor: null })),
    button("아웃 +1", () => tryAdd({ type: "outs", delta: 1 }, { zoneFor: null }))),
  el("p", { class: "hint" }, "도루 실패, 병살, 낫아웃처럼 공으로 안 맞는 아웃을 고칩니다."),
  el("label", { htmlFor: "new-pitcher" }, "투수 바꾸기"), nameInput, names,
  el("div", { class: "row", style: "margin-top:8px" },
    button("이 투수로 바꾸기", () => {
      if (tryAdd({ type: "pitcher", name: nameInput.value })) {
        setUi({ message: `투수를 ${nameInput.value.trim()}(으)로 바꿨습니다`, isError: false });
      }
    })));
}

// 저장이 안 된 채 목록으로 가면 목록은 저장소에서 다시 읽으므로 기록이 사라진다. 나가기 전에 한 번 더 저장해 본다
function leaveRecord(force = false) {
  if (!force && !saveGame(store, ui.game)) {
    saveErrorBar.hidden = false;
    setUi({ leaveWarning: true });
    return;
  }
  saveErrorBar.hidden = true;
  setUi({ ...FRESH_RECORD, screen: "list", game: null, message: "", isError: false });
}

function leaveWarningPanel() {
  if (!ui.leaveWarning) return null;
  return el("section", { class: "panel", role: "alert" },
    el("p", { class: "prompt error" }, "저장되지 않은 기록이 있습니다. 목록으로 가면 사라집니다. 먼저 내보내기를 누르세요."),
    el("div", { class: "row" },
      button("내보내기", () => exportGame(ui.game), "primary"),
      button("계속 기록", () => setUi({ leaveWarning: false }), "quiet")),
    el("div", { class: "row", style: "margin-top:8px" },
      button("그래도 목록으로", () => leaveRecord(true), "danger")));
}

function onUndo() {
  if (ui.pickedCode) {
    setUi({ pickedCode: null, message: "구종 고르기를 취소했습니다", isError: false });
    return;
  }
  if (ui.game.events.length <= 1) {
    setUi({ message: "되돌릴 기록이 없습니다", isError: true });
    return;
  }
  const game = undo(ui.game);
  persist(game);
  setUi({ game, zoneFor: null, message: "마지막 기록 하나를 지웠습니다", isError: false });
}

function renderRecord() {
  const { rows, state } = replay(ui.game);
  return [
    scoreboard(state),
    leaveWarningPanel(),
    promptLine(),
    zonePanel(),
    actionPanel(state),
    recentList(rows),
    moreOptions(state),
    el("nav", { class: "bottom-bar", "aria-label": "기록 메뉴" },
      el("div", { class: "row" },
        button("되돌리기", onUndo, "danger"),
        button("내보내기", () => exportGame(ui.game)),
        button("목록", () => leaveRecord(), "quiet"))),
  ];
}

function render() {
  const screens = { list: renderList, setup: renderSetup, record: renderRecord };
  root.replaceChildren(...[screens[ui.screen]()].flat().filter(Boolean));
}

render();

// 한 번 열면 앱 파일을 저장해 두어 경기장에서 인터넷이 끊겨도 열린다
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").catch(() => {
    setUi({ message: "오프라인 준비를 못 했습니다. 인터넷이 될 때 한 번 더 열어 주세요", isError: true });
  });
}
