// 경기 목록을 브라우저 저장소(localStorage) 키 하나에 JSON 배열로 둔다.
// store는 getItem/setItem/removeItem을 가진 객체라 시험에서는 가짜 저장소를 넣는다.

export const STORAGE_KEY = "ds-recorder-games-v1";

export function loadGames(store) {
  try {
    const parsed = JSON.parse(store.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeGames(store, games) {
  try {
    store.setItem(STORAGE_KEY, JSON.stringify(games));
    return true;
  } catch {
    return false; // 공간 부족, 사생활 보호 모드
  }
}

export function saveGame(store, game) {
  const others = loadGames(store).filter((g) => g.id !== game.id);
  return writeGames(store, [...others, game]);
}

export function deleteGame(store, id) {
  return writeGames(store, loadGames(store).filter((g) => g.id !== id));
}

export function knownPitchers(games) {
  const recentFirst = [...games].sort((a, b) => String(b.date).localeCompare(String(a.date)));
  const names = recentFirst.flatMap((g) => g.events.filter((e) => e.type === "pitcher").map((e) => e.name));
  return [...new Set(names)];
}
