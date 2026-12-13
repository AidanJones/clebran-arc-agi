"""Pin the test-exact robustness re-score of paper 1's cost axis.

The reward counts a task as solved when a program reproduces every *train*
pair; ``Evaluator.test_exact`` asks the held-out question, whether it also
reproduces the *test* pair. On ARC-AGI those are different questions and the
second one is the one that counts as a solution.

``scripts/analyze_test_exact_robustness.py`` re-scores the frozen frontier
logs under both rules. It carries its own self-check (it must reproduce
``analysis_frontier.txt`` before printing anything), but a self-check inside
the script does not stop the script from drifting. These tests pin the
properties the re-score depends on:

1. the script reproduces the frozen table exactly;
2. the invariant the whole re-score rests on -- within every run, the
   held-out count never exceeds the train-fit count;
3. the two counts genuinely differ, i.e. the re-score is not a no-op;
4. the headline of the re-score -- that the first/second/worst arms are
   unchanged -- stays true.
"""
from __future__ import annotations

import importlib.util
import statistics as st
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyze_test_exact_robustness.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("analyze_test_exact_robustness", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mod():
    if not SCRIPT.exists():
        pytest.skip("scripts/analyze_test_exact_robustness.py not present")
    return _load_module()


@pytest.fixture(scope="module")
def frontier(mod):
    runs = mod.load_runs("frontier_b*_seed*.jsonl")
    if not runs:
        pytest.skip("frontier run logs not present")
    return runs


def test_script_reproduces_the_frozen_table(mod, frontier):
    """The script must regenerate the published table before it is trusted."""
    assert mod.selfcheck(frontier) is True


def test_frozen_table_values_are_unchanged(mod, frontier):
    """Spot-check the published numbers directly against the logs."""
    b0 = frontier["b0"]
    solved = [b0[s]["solved"] for s in sorted(b0)]
    assert round(st.mean(solved), 2) == 2.25
    b5 = frontier["b5"]
    eps = mod.evals_per_solve(frontier, "b5", "solved")
    assert round(st.mean(eps)) == 1_920_053


def test_held_out_count_never_exceeds_train_fit_count(frontier):
    """The invariant the re-score rests on: test-exact <= solved, per run."""
    for arm, seeds in frontier.items():
        for seed, rec in seeds.items():
            assert rec["test_exact"] <= rec["solved"], (
                f"{arm} seed {seed}: test_exact {rec['test_exact']} > "
                f"solved {rec['solved']}"
            )


def test_the_two_counts_actually_differ(frontier):
    """Otherwise the re-score would be a no-op and the record would be empty."""
    differing = sum(
        1
        for seeds in frontier.values()
        for rec in seeds.values()
        if rec["test_exact"] != rec["solved"]
    )
    assert differing > 0, "no run distinguishes train-fit from test-exact solves"


def test_headline_arms_survive_the_rescore(mod, frontier):
    """B5 first, B0 second, B1 last -- under both counting rules."""
    def order(key):
        costs = {}
        for arm in frontier:
            vals = mod.evals_per_solve(frontier, arm, key)
            if vals:
                costs[arm] = st.mean(vals)
        return [a for a, _ in sorted(costs.items(), key=lambda kv: kv[1])]

    train_fit = order("solved")
    test_exact = order("test_exact")
    for ranking in (train_fit, test_exact):
        assert ranking[0] == "b5"
        assert ranking[1] == "b0"
        assert ranking[-1] == "b1"
