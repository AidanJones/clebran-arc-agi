"""The cost-axis analyzer must not compare arms across different subsets.

``evals_per_solve`` is ``evals / solved``, and the denominator depends
entirely on how hard the task subset is. The analyzer loads some arms from
frozen frontier summaries and others from raw ``logs/`` families, and it used
to put them in one table with no indication that the substrates differed —
which is how a stage-1 B5 row (12.45 solves) ended up next to frontier B0-B9
rows (1.5-2.25 solves) in paper 1's cost-axis table. See ``STATUS.md`` §M.

These tests pin the labelling and the mismatch detection; they touch no logs.
"""
from __future__ import annotations

from clebran.metrics.cost import (
    ArmSeed,
    mismatched_subsets,
    subset_label,
    subset_provenance,
)


def _seed(arm: str, pool_size=None, subset=None) -> ArmSeed:
    return ArmSeed(arm=arm, seed=1, evals=4_000_000, solved=3,
                   solved_evolution=1, pool_size=pool_size, subset=subset)


def test_pool_size_fingerprints_the_subset():
    assert subset_label(69) == "stage-1"
    assert subset_label(68) == "frontier"
    assert subset_label(89) == "frontier(pre-reweight)"
    assert subset_label(160) == "eval-split"
    assert subset_label(54) == "hard15"
    assert subset_label(44) == "random15"
    # an unrecognised pool is reported, never silently assumed
    assert subset_label(123) == "pool=123"
    assert subset_label(None) == "unrecorded"


def test_logged_subset_name_wins_over_the_pool_fingerprint():
    assert subset_label(69, "frontier_subset.json") == "frontier"


def test_a_matched_table_reports_no_mismatch():
    by_arm = {
        "B0": [_seed("B0", subset="frontier")],
        "B6": [_seed("B6", subset="frontier")],
    }
    assert mismatched_subsets(by_arm) is None
    assert subset_provenance(by_arm) == {"B0": "frontier", "B6": "frontier"}


def test_a_mixed_table_is_reported_per_arm():
    by_arm = {
        "B0": [_seed("B0", subset="frontier")],
        "B5-4M": [_seed("B5-4M", pool_size=69)],
    }
    prov = mismatched_subsets(by_arm)
    assert prov == {"B0": "frontier", "B5-4M": "stage-1"}


def test_an_arm_whose_seeds_disagree_is_flagged_as_mixed():
    by_arm = {"B5": [_seed("B5", pool_size=69), _seed("B5", pool_size=68)]}
    assert subset_provenance(by_arm) == {"B5": "mixed"}
    # one arm alone is not a cross-arm mismatch, but it is not hidden either
    assert mismatched_subsets(by_arm) is None
