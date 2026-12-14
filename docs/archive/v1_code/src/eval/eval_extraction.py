"""🔒 사용자 구역 — 추출 평가: 정밀도 / 재현율 / F1 (F7).

실행: 프로젝트 루트, venv, 추출 결과가 DB에 있어야 함
    python -m eval.eval_extraction --note "무엇을 바꿨는지"

"맞음" 기준 (PRD §6.3): 정규화 후 일치면 자동 정답, 애매한 쌍은 목록으로 보여주고 사람이 판단.
API 키워드만 있는 공고(priority=unknown)는 평가에서 제외 (D-018).
"""
from __future__ import annotations

import argparse


def normalize_name(name: str, synonyms: dict[str, list[str]]) -> str:
    """비교용 정규화 (대소문자·공백·동의어). TODO(user)"""
    raise NotImplementedError


def align(pred: list[str], gold: list[str], synonyms: dict[str, list[str]]) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    """(맞은 쌍, 오탐 pred, 놓친 gold). TODO(user)"""
    raise NotImplementedError


def score(tp: int, fp: int, fn: int) -> dict[str, float]:
    """precision, recall, f1. 분모 0 처리 주의. TODO(user)"""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--note", required=True, help="이번 실행에서 바꾼 것 한 줄")
    ap.parse_args(argv)
    # TODO(user): 라벨 로드 → DB 추출 결과 로드 → 공고별 align → 전체 지표 → save_run → 직전 실행과 비교 출력
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
