"""The world's change: a permutation of primitive semantics.

ARC program synthesis has no sensorimotor perception and no physics, but
its *world* has a layer that can change mid-run: the **primitive layer** —
what each DSL primitive *means* when the interpreter executes it. This
module implements a change to that layer, in the way the open-world spec
requires:

* **The change is a permutation.** Name ``n`` now performs the
  implementation that ``perm[n]`` used to perform. Because the
  permutation is a bijection *within each type-signature class*, every
  task stays solvable: relabelling the reference solver's primitives by
  ``perm⁻¹`` gives a program that is still correct under the new
  semantics. Nothing becomes unsolvable; the old program simply becomes
  wrong. (Spec §4.2, gate G1.)

* **The change is observable.** Within a signature class, members that
  behave identically on the task grids are put in the same *behavioural
  class*, and only permutations that move every member into a different
  behavioural class are eligible. A permutation nobody can tell apart is
  not a novelty, it is noise. (Gate G2.)

* **The change is applied by the evaluator, not the agent.** The
  permutation is installed by swapping one module-level binding in
  ``clebran.dsl.interpreter`` — the registry the interpreter dispatches
  through — inside a context manager. The agent's code path is unchanged
  and receives no signal: it can only notice the change by observing that
  its own stored solutions stopped reproducing their outputs.

* **There is a null control.** :class:`NullInjection` applies the same
  schedule but changes nothing, so the false-positive rate of the
  detector can be measured. (Spec §4.6.)
"""
from __future__ import annotations

import itertools
import random
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterable, Iterator, Sequence

from ..dsl import interpreter as _interp
from ..dsl.registry import PRIMITIVES, Signature

Grid = tuple

# A signature class is a (params, returns) pair. Members of one class are
# interchangeable at the type level, which is what makes a permutation
# within the class well-typed *and* public information: an agent may
# restrict its repair candidates to same-signature primitives without
# having been told anything about the injection.
SigKey = tuple

# The registry the interpreter dispatches through, and the stack of
# installed permutations (so that nested or repeated installs restore in
# the right order).
_ORIGINAL_REGISTRY = PRIMITIVES
_INSTALLED: list[dict] = []


def signature_groups(pool: Sequence[str]) -> dict[SigKey, list[str]]:
    """Primitives of ``pool`` grouped by identical type signature."""
    groups: dict[SigKey, list[str]] = {}
    for name in sorted(pool):
        sig = PRIMITIVES[name]
        groups.setdefault((sig.params, sig.returns), []).append(name)
    return groups


def name_to_group_map(pool: Sequence[str]) -> dict[str, list[str]]:
    """``name -> the pool primitives with the same type signature``.

    This is the candidate set an agent may legitimately search when
    repairing a broken binding: same-signature substitutions are the only
    type-correct ones, and the signatures are public information about the
    DSL, not about the injection.
    """
    out: dict[str, list[str]] = {}
    for members in signature_groups(pool).values():
        for m in members:
            out[m] = list(members)
    return out


def _behaviour_fingerprint(name: str, grids: Sequence[Grid]) -> tuple:
    """How ``name`` behaves on the probe grids (repr of each output)."""
    fn = PRIMITIVES[name].fn
    out: list[str] = []
    for g in grids:
        try:
            out.append(repr(fn(g)))
        except Exception:  # noqa: BLE001 — a primitive may reject a grid
            out.append("<error>")
    return tuple(out)


def behavioral_classes(members: Sequence[str], grids: Sequence[Grid]) -> dict[str, tuple]:
    """Partition ``members`` into behavioural classes on the probe grids.

    Two members in the same class are indistinguishable *on these grids*;
    a permutation that swaps them would be unobservable, so such
    permutations are excluded by :func:`choose_permutation`.
    """
    fingerprints = {m: _behaviour_fingerprint(m, grids) for m in members}
    classes: dict[tuple, list[str]] = {}
    for m in members:
        classes.setdefault(fingerprints[m], []).append(m)
    out: dict[str, tuple] = {}
    for fp, ms in classes.items():
        for m in ms:
            out[m] = fp
    return out


def choose_permutation(
    rng: random.Random,
    pool: Sequence[str],
    grids: Sequence[Grid],
    max_group: int = 5,
) -> dict[str, str]:
    """Draw a semantics permutation for the primitives of ``pool``.

    Returns ``name -> the name whose implementation it now performs``.
    Names outside a multi-member signature class, and classes whose
    members are behaviourally indistinguishable, map to themselves.

    The permutation is drawn independently per signature class, so the
    agent's world model changes in many places at once — the point of the
    experiment. A single-class-only change would be a much smaller
    perturbation.
    """
    groups = signature_groups(pool)
    perm: dict[str, str] = {}
    for members in groups.values():
        if len(members) < 2:
            for m in members:
                perm[m] = m
            continue
        if len(members) > max_group:
            # Too many to enumerate; fall back to identity for the class
            # (an unpermuted class is simply not part of the novelty).
            for m in members:
                perm[m] = m
            continue
        classes = behavioral_classes(members, grids)
        eligible = []
        for cand in itertools.permutations(members):
            if all(cand[i] == members[i] for i in range(len(members))):
                continue  # identity
            if all(classes[cand[i]] != classes[members[i]] for i in range(len(members))):
                eligible.append(cand)
        if not eligible:
            for m in members:
                perm[m] = m
            continue
        chosen = rng.choice(eligible)
        for name, src in zip(members, chosen):
            perm[name] = src
    return perm


@dataclass
class PermutationInjection:
    """A change to the primitive layer: ``name`` performs ``perm[name]``."""

    perm: dict[str, str]
    label: str = "permutation"

    def changed_names(self) -> list[str]:
        return sorted(n for n, src in self.perm.items() if n != src)

    def _permuted_registry(self) -> dict[str, Signature]:
        out: dict[str, Signature] = {}
        for name, sig in PRIMITIVES.items():
            src = self.perm.get(name, name)
            out[name] = Signature(
                name=name, params=sig.params, returns=sig.returns,
                fn=PRIMITIVES[src].fn,
            )
        return out

    @contextmanager
    def active(self) -> Iterator[None]:
        """Install the changed semantics for the duration of the block."""
        self.install()
        try:
            yield
        finally:
            self.uninstall()

    def install(self) -> None:
        """Install the changed semantics permanently (the world has changed)."""
        global _INSTALLED
        _INSTALLED.append(self._permuted_registry())
        _interp.PRIMITIVES = _INSTALLED[-1]

    def uninstall(self) -> None:
        """Restore the original semantics."""
        global _INSTALLED
        if _INSTALLED:
            _INSTALLED.pop()
        _interp.PRIMITIVES = _INSTALLED[-1] if _INSTALLED else _ORIGINAL_REGISTRY

    def describe(self) -> dict:
        changed = self.changed_names()
        return {
            "kind": self.label,
            "n_changed": len(changed),
            "changed": changed,
            "perm": {k: v for k, v in sorted(self.perm.items()) if k != v},
        }


@dataclass
class NullInjection:
    """The schedule-only control: the same timeline, but nothing changes."""

    label: str = "null"

    def changed_names(self) -> list[str]:
        return []

    @contextmanager
    def active(self) -> Iterator[None]:
        yield

    def install(self) -> None:
        """The null control changes nothing, so there is nothing to install."""

    def uninstall(self) -> None:
        """The null control changes nothing, so there is nothing to undo."""

    def describe(self) -> dict:
        return {"kind": self.label, "n_changed": 0, "changed": [], "perm": {}}


def restore_world() -> None:
    """Put the canonical semantics back and forget every installed change.

    This must be called at the end of every run. The interpreter dispatches
    through a module-level registry, so a permutation that is installed and
    never uninstalled *leaks into the next run in the same process* — and a
    sweep driver reuses its worker processes, so the second job in a worker
    would silently start with the previous job's permuted world. The
    pre-switch phase of that run would then evolve programs against the
    wrong semantics, and the whole experiment would measure something else.

    Uninstalling is therefore not tidy-up: it is a correctness requirement,
    and the arms must be paired to the eval.
    """
    global _INSTALLED
    _INSTALLED.clear()
    _interp.PRIMITIVES = _ORIGINAL_REGISTRY


Injection = PermutationInjection | NullInjection


def probe_grids(tasks: dict, limit: int = 40) -> list[Grid]:
    """A sample of task input grids, used as the behavioural probe set.

    Drawn from the tasks the agent is working on — the same grids the
    agent can see, so the probe set is not privileged information.
    """
    grids: list[Grid] = []
    for tid in sorted(tasks):
        for inp, _out in tasks[tid].train:
            grids.append(inp)
            if len(grids) >= limit:
                return grids
    return grids
