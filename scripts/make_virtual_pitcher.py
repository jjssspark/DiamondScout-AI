"""화면 체험용 가상 투수 기록 600구를 만든다. 실제 선수와 관계없다.

사용: ./venv/bin/python scripts/make_virtual_pitcher.py
일부러 넣은 습관: 2스트라이크에서 슬라이더를 많이 던지고, 좌타자에게는 체인지업을 더 던진다.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "samples" / "virtual_pitcher.csv"
PITCHER = "가상 투수"
TOTAL = 600
SEED = 42
PITCHES_PER_GAME = 75
HEADER = ["날짜", "투수", "타자 좌우", "볼", "스트라이크", "구종", "타석 번호", "공 순서", "코스", "결과",
          "구속", "이닝", "주자"]
SPEEDS = {"직구": 145, "슬라이더": 132, "체인지업": 130, "커브": 118}
RESULTS = ["볼", "루킹", "헛스윙", "파울", "아웃", "안타", "장타"]


def _pitch_weights(stand: str, strikes: int) -> dict[str, int]:
    if strikes == 2:
        return {"직구": 22, "슬라이더": 60, "체인지업": 10, "커브": 8}
    if stand == "좌":
        return {"직구": 50, "슬라이더": 12, "체인지업": 28, "커브": 10}
    return {"직구": 55, "슬라이더": 25, "체인지업": 8, "커브": 12}


def _result_weights(pitch: str) -> list[int]:
    return [36, 14, 18, 14, 11, 5, 2] if pitch == "슬라이더" else [36, 18, 8, 18, 12, 6, 2]


def _pick(rng: random.Random, weights: dict[str, int]) -> str:
    return rng.choices(list(weights), list(weights.values()))[0]


def build_rows() -> list[list]:
    rng = random.Random(SEED)
    rows, at_bat = [], 0
    while len(rows) < TOTAL:
        at_bat += 1
        stand, runners = rng.choice("좌우"), rng.choice(["있음", "없음", "없음"])
        balls = strikes = order = 0
        while balls < 4 and strikes < 3 and len(rows) < TOTAL:
            order += 1
            game, thrown = divmod(len(rows), PITCHES_PER_GAME)
            pitch = _pick(rng, _pitch_weights(stand, strikes))
            result = rng.choices(RESULTS, _result_weights(pitch))[0]
            zone = 0 if result == "볼" else rng.randint(1, 9)
            speed = round(rng.gauss(SPEEDS[pitch], 1.5), 1)
            rows.append([(date(2026, 4, 5) + timedelta(days=7 * game)).isoformat(), PITCHER, stand, balls, strikes,
                         pitch, at_bat, order, zone, result, speed, thrown // 15 + 1, runners])
            if result == "볼":
                balls += 1
            elif result in ("루킹", "헛스윙"):
                strikes += 1
            elif result == "파울":
                strikes = min(2, strikes + 1)
            else:
                break
    return rows


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([HEADER, *build_rows()])


if __name__ == "__main__":
    main()
