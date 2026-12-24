"""Adapter from the Day 1 cell (robot-demo-data-pipeline) to the eval harness.

Observations are built with Day 1's own `to_frame`, so keys, order, units and
dtypes match the recorded dataset exactly. One Cell (and its renderer) is reused
across episodes; `reset(seed)` re-randomizes the scene like Day 1 does.
"""
import numpy as np
from robot_demo_pipeline.cell import Cell
from robot_demo_pipeline.recorder import to_frame

_CELL: Cell | None = None
_NO_ACTION = np.zeros(8, dtype=np.float32)


def _cell() -> Cell:
    global _CELL
    if _CELL is None:
        _CELL = Cell()
    return _CELL


def _obs(raw: dict) -> dict[str, np.ndarray]:
    frame = to_frame(raw, _NO_ACTION)
    return {k: v for k, v in frame.items() if k.startswith("observation.")}


class GymCell:
    def __init__(self, seed: int):
        self.seed = seed
        self.cell = _cell()

    def reset(self) -> dict[str, np.ndarray]:
        return _obs(self.cell.reset(self.seed))

    def step(self, action: np.ndarray) -> dict[str, np.ndarray]:
        return _obs(self.cell.step(action))

    def is_success(self) -> bool:
        return self.cell.is_success()
