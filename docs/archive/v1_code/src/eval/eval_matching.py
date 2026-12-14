"""🔒 사용자 구역 — 매칭 평가: 판정 정확도 + 혼동 행렬 (F7).

실행: python -m eval.eval_matching --note "임계값 0.55 → 0.6"
"""
from __future__ import annotations

import argparse


def accuracy(pairs: list[tuple[str, str]]) -> float:
    """(예측, 정답) 쌍 → 정확도. TODO(user)"""
    raise NotImplementedError


def confusion(pairs: list[tuple[str, str]], labels: tuple[str, ...] = ("met", "partial", "unmet")) -> dict[str, dict[str, int]]:
    """혼동 행렬 {정답: {예측: 개수}}. TODO(user)"""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--note", required=True)
    ap.parse_args(argv)
    # TODO(user): 라벨 로드 → DB matches 와 skill 이름으로 맞춤 → 정확도·혼동 행렬 → save_run → 비교 출력
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
