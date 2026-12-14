"""🔒 사용자 구역 — 평가 공통 (Harness Engineering, CLAUDE.md §7)."""
from __future__ import annotations

from pathlib import Path

from jdmatch.schemas import EvalRun


def load_extraction_labels(labels_dir: Path) -> dict[str, list[dict]]:
    """eval/labels/extraction/{posting_id}.yaml → {posting_id: [정답 요구 역량, ...]}

    TODO(user): 라벨 형식은 eval/labels/extraction/_template.yaml 참고
    """
    raise NotImplementedError


def load_matching_labels(path: Path) -> list[dict]:
    """eval/labels/matching.yaml → [{skill, verdict, experience_id?}, ...]"""
    raise NotImplementedError


def save_run(run: EvalRun, runs_dir: Path) -> Path:
    """eval/runs/{run_id}_{target}.json 으로 저장하고 경로를 돌려준다."""
    raise NotImplementedError


def compare_with_previous(run: EvalRun, runs_dir: Path) -> str:
    """같은 target 의 직전 실행과 지표를 비교한 표(문자열). 전후 비교를 DECISION.md 에 옮겨 적기 좋게."""
    raise NotImplementedError
