# Discarded first sweep — invalid harness, kept for the record

**These logs are not the experiment's result. They are the record of a run
that was wrong.** They are kept so the discovery is auditable, not because
any number in them is usable.

Versioned here: the sweep summaries (`owl_sweep_*.json`), the sweep's stdout,
and this note. The raw per-run JSONL (36 files, ~25 MB) is **local-only**, as
with every other raw log in this repo — `logs/` is gitignored and these are
the same kind of artefact. Regenerate them with the sweep command in the
parent README if the raw record is ever needed.

## What was wrong

Two defects, both of which had to be fixed before the experiment could
measure what it claims.

### 1. The world leaked between runs

The injection is installed by swapping the interpreter's module-level
primitive registry. It was never uninstalled at the end of a run. A sweep
driver reuses its worker processes, so **the second and later jobs in each
worker started with the previous job's permuted world already installed**.
Those runs evolved their pre-switch programs against the wrong semantics.

Consequence: the arms did not face the same world. The pre-switch phase of
a run was not the pre-switch phase of the incumbent's, so the arms were
compared on *different* amounts of damage — and for some of them the world
change never bit at all.

### 2. The detecting arms perturbed the shared pre-switch phase

The detector polled the agent's stored solutions from the *start* of the run.
Each poll costs one candidate-evaluation, which shifts every later draw, so
the detecting arms diverged from the non-detecting ones before the switch.
Again: different worlds, different damage.

## How it was found

The first sweep finished and looked plausible. The **exposure analysis**
(`../analysis/exposure.py`) then showed that the arms' damage was wildly
inconsistent — the incumbent broke in 5 of 5 runs, the joint-context arm in
1 of 5 — for what should have been the same world change. The
trajectory diff (`../analysis/trajectory_diff.py`) traced it to the
pre-switch divergence, and the registry identity check traced that to the
leak.

## The fix

* `clebran/open_world/injection.py::restore_world()` — the canonical
  semantics are restored before and after every run.
* `clebran/open_world/arm.py` — the detector polls only *after* the switch,
  so all five arms run a bit-identical pre-switch phase from the same seed
  and reach the switch with the same lineage, the same stored programs and
  the same damage. The only thing that differs between arms is what each
  does about it.
* Two regression tests pin both properties:
  `test_a_run_restores_the_worlds_semantics` and
  `test_arms_share_an_identical_pre_switch_state`
  (`tests/test_open_world.py`).

The reported experiment is the corrected sweep, frozen in the parent
directory's `analysis/` and in `logs/owl_<arm>_1000000_seed<N>.jsonl`.
