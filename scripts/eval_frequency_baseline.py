"""모델 없이 "이 투수가 이 상황에서 자주 던진 구종"만 세어 찍으면 얼마나 맞는지 잰다.

모델과 같은 train으로 세고 같은 test로 채점한다. 모델이 단순 빈도표보다 얼마나 나은지 보기 위한 기준이다.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
OUT_PATH = ROOT / "output" / "metrics" / "frequency_baseline_2025.json"
STRENGTHS = [0, 1, 5, 10, 20, 50]
TARGET = "target_pitch_label_id"
BASELINES = {
    "리그 전체": [],
    "투수별": ["pitcher"],
    "투수 x 타자 좌우 x 카운트": ["pitcher", "stand_enc", "balls", "strikes"],
}


def frequency_scores(train: pd.DataFrame, target: pd.DataFrame, keys: list[str], labels: list,
                     strength: float = 0) -> np.ndarray:
    """조건별 구종 비율. 공이 적은 조건은 투수별 비율 쪽으로 당긴다(strength가 클수록 많이)."""
    scores = np.tile(train[TARGET].value_counts(normalize=True).reindex(labels, fill_value=0), (len(target), 1))
    for group in filter(None, dict.fromkeys((tuple(keys[:1]), tuple(keys)))):
        group = list(group)
        table = train.groupby([*group, TARGET]).size().unstack(fill_value=0).reindex(columns=labels, fill_value=0)
        counts = np.nan_to_num(target[group].merge(table, left_on=group, right_index=True, how="left")[labels].to_numpy())
        pull = strength if len(group) > 1 else 0
        total = counts.sum(axis=1, keepdims=True) + pull
        scores = np.where(total > 0, (counts + pull * scores) / np.maximum(total, 1), scores)
    return scores


def top_k(scores: np.ndarray, answers: np.ndarray, k: int) -> float:
    best = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    return float((best == answers[:, None]).any(axis=1).mean())


def main() -> None:
    columns = [*BASELINES["투수 x 타자 좌우 x 카운트"], TARGET]
    train, val, test = (pd.read_parquet(PROCESSED / f"enriched_{name}_2025.parquet", columns=columns)
                        for name in ("train", "val", "test"))
    labels = sorted(train[TARGET].unique())
    answers, val_answers = (df[TARGET].map({label: i for i, label in enumerate(labels)}).to_numpy() for df in (test, val))
    results = {}
    for name, keys in BASELINES.items():
        strengths = STRENGTHS if len(keys) > 1 else [0]
        # 보정 세기는 val로만 고르고 test는 고른 뒤 한 번만 본다
        strength = max(strengths, key=lambda s: top_k(frequency_scores(train, val, keys, labels, s), val_answers, 1))
        scores = frequency_scores(train, test, keys, labels, strength)
        results[name] = {"top1": top_k(scores, answers, 1), "top3": top_k(scores, answers, 3), "strength": strength}
        print(f"{name:20s} top1={results[name]['top1']:.4f} top3={results[name]['top3']:.4f}")
    OUT_PATH.write_text(json.dumps({"n_train": len(train), "n_test": len(test), "results": results},
                                   ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
