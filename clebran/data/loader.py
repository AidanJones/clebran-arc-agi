"""ARC-AGI-1 task loading.

Loading a task is the first place a grid enters the process, so it is
also the first place a grid can be refused. Every other guard in the
system defends against a *candidate* building a grid that is too large;
this one defends against the *data* being too large, which no later
guard can undo because by then the grid is already in memory.

The limits below are far above anything ARC-AGI-1 contains: across all
800 task files in ``third_party/ARC-AGI/data`` the largest grid is
30x30 (900 cells). The limit is 100x100, so no real task is affected
and a corrupt or hostile task file is refused at load time with a
message that says which file and which grid.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ARC_DATA = REPO_ROOT / "third_party" / "ARC-AGI" / "data"

Grid = tuple

# A grid wider or taller than this is refused. ARC-AGI-1's largest grid
# is 30x30, so this is more than three times the real maximum.
MAX_GRID_SIDE = 100

# A grid with more cells than this is refused. 100x100 = 10,000 cells is
# eleven times the largest real ARC grid.
MAX_GRID_CELLS = 100 * 100


class TaskDataError(ValueError):
    """A task file could not be turned into a task.

    Raised for a grid that is too large, for a ragged grid, and for an
    empty grid. All three mean the file cannot be trusted, and all three
    are refused rather than repaired: a repaired grid would silently
    change what a task asks for.
    """


def _to_grid(rows: list[list[int]], *, where: str) -> Grid:
    """Turn a list of rows into a grid, refusing one that cannot be used.

    ``where`` names the grid for the error message (e.g.
    "training/007bbfb7 train input").
    """
    if not isinstance(rows, list) or not rows:
        raise TaskDataError(f"{where}: grid is empty")
    width = None
    for index, row in enumerate(rows):
        if not isinstance(row, list) or not row:
            raise TaskDataError(f"{where}: row {index} is empty")
        if width is None:
            width = len(row)
        elif len(row) != width:
            raise TaskDataError(
                f"{where}: grid is ragged -- row {index} has {len(row)} "
                f"cells, expected {width}")
    height = len(rows)
    if height > MAX_GRID_SIDE or width > MAX_GRID_SIDE:
        raise TaskDataError(
            f"{where}: grid is {height}x{width}, over the "
            f"{MAX_GRID_SIDE}x{MAX_GRID_SIDE} limit "
            f"(an ARC-AGI-1 grid is at most 30x30)")
    if height * width > MAX_GRID_CELLS:
        raise TaskDataError(
            f"{where}: grid has {height * width} cells, over the "
            f"{MAX_GRID_CELLS} cell limit "
            f"(an ARC-AGI-1 grid has at most 900)")
    return tuple(tuple(row) for row in rows)


@dataclass(frozen=True)
class Task:
    task_id: str
    train: tuple[tuple[Grid, Grid], ...]  # demonstration (input, output) pairs
    test: tuple[tuple[Grid, Grid], ...]   # held-out pairs (output known in dataset)


def load_task(split: str, task_id: str) -> Task:
    path = ARC_DATA / split / f"{task_id}.json"
    raw = json.loads(path.read_text())
    where = f"{split}/{task_id}"
    return Task(
        task_id=task_id,
        train=tuple(
            (_to_grid(p["input"], where=f"{where} train input"),
             _to_grid(p["output"], where=f"{where} train output"))
            for p in raw["train"]
        ),
        test=tuple(
            (_to_grid(p["input"], where=f"{where} test input"),
             _to_grid(p["output"], where=f"{where} test output"))
            for p in raw["test"]
        ),
    )


def load_split(split: str) -> dict[str, Task]:
    tasks = {}
    for path in sorted((ARC_DATA / split).glob("*.json")):
        tasks[path.stem] = load_task(split, path.stem)
    return tasks
