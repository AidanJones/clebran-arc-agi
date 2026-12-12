"""The two adaptation mechanisms: witness-bound local repair, and joint context.

When the world changes, the agent's world model is wrong: the programs it
solved tasks with, and the abstractions it mined, no longer compute what
they used to. Two ways to respond, and the difference between them is the
experiment's subject.

**Local repair (arm B5+R).** Each artifact — a stored solution, or a
mined abstraction — is repaired *on its own*. The agent hill-climbs over
the relabelings of that artifact's primitive positions, maximising how
much of the artifact's own witness it reproduces. Nothing requires the
repaired artifacts to agree with each other, so the agent can end up with
an incoherent world model: two abstractions that now mean different
things, or one artifact that has been fitted to its witness in a way that
does not generalise.

**Joint context (arm B5+C).** One *global* relabeling `σ` is searched
for, shared by every artifact, maximising the total witness agreement.
This is the notes' adaptive context variable: the agent infers *which
world it is in* rather than patching each artefact separately. Because
`σ` must explain all the evidence at once, ambiguity in one artifact's
witness is resolved by the others — and the repaired model is coherent by
construction.

Both mechanisms are *inference*, not gradient descent: the agent
re-derives a model of the world from the mismatch pattern, and never
retrains from scratch. Both are charged the same currency: every probe
is a candidate-evaluation on the rig's compute unit.

The two mechanisms are deliberately matched on their search space — the
same relabelings of the same positions — so that the comparison isolates
*locality* (per-artifact) against *globality* (one shared context), and
not the size of the search.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Iterable, Sequence

from ..dsl.interpreter import run_abstraction
from ..dsl.program import Program, Statement

Grid = tuple

# A position in a program where a primitive *name* occurs: either the
# callee head of a statement, or a primitive passed as a value.
Position = tuple  # (statement_index, primitive_name, is_callee_head)


def primitive_positions(prog: Program) -> list[Position]:
    """Every position in ``prog`` where a primitive name occurs."""
    out: list[Position] = []
    for i, st in enumerate(prog.statements):
        if st.fn[0] == "prim":
            out.append((i, st.fn[1], True))
        for j, a in enumerate(st.args):
            if a[0] == "prim":
                out.append((i, a[1], False))
    return out


def body_positions(body: Sequence[Statement]) -> list[Position]:
    out: list[Position] = []
    for i, st in enumerate(body):
        if st.fn[0] == "prim":
            out.append((i, st.fn[1], True))
        for a in st.args:
            if a[0] == "prim":
                out.append((i, a[1], False))
    return out


def _replace_position(st: Statement, is_head: bool, name: str) -> Statement:
    if is_head:
        return Statement(("prim", name), st.args)
    args = tuple(("prim", name) if a[0] == "prim" else a for a in st.args)
    return Statement(st.fn, args)


def relabel_at(prog: Program, position: Position, name: str) -> Program:
    """A copy of ``prog`` with one primitive position relabelled."""
    i, _old, is_head = position
    stmts = list(prog.statements)
    stmts[i] = _replace_position(stmts[i], is_head, name)
    return Program(stmts)


def relabel_by_name(prog: Program, sigma: dict[str, str]) -> Program:
    """A copy of ``prog`` with every primitive position relabelled by ``sigma``."""
    stmts = []
    for st in prog.statements:
        fn = ("prim", sigma.get(st.fn[1], st.fn[1])) if st.fn[0] == "prim" else st.fn
        args = tuple(
            ("prim", sigma.get(a[1], a[1])) if a[0] == "prim" else a
            for a in st.args
        )
        stmts.append(Statement(fn, args))
    return Program(stmts)


def relabel_body_at(body: Sequence[Statement], position: Position, name: str) -> tuple[Statement, ...]:
    i, _old, is_head = position
    stmts = list(body)
    stmts[i] = _replace_position(stmts[i], is_head, name)
    return tuple(stmts)


def relabel_body_by_name(body: Sequence[Statement], sigma: dict[str, str]) -> tuple[Statement, ...]:
    stmts = []
    for st in body:
        fn = ("prim", sigma.get(st.fn[1], st.fn[1])) if st.fn[0] == "prim" else st.fn
        args = tuple(
            ("prim", sigma.get(a[1], a[1])) if a[0] == "prim" else a
            for a in st.args
        )
        stmts.append(Statement(fn, args))
    return tuple(stmts)


@dataclass
class Artifact:
    """One piece of the agent's world model that a world change can break.

    A *solution* (a stored program that solved a task) or an
    *abstraction* (a mined subroutine). Each carries its own witness:
    the demonstration pairs it used to reproduce, or the probe grid it
    used to compute.
    """

    kind: str                      # "solution" | "abstraction"
    key: str                       # task id, or abstraction name
    prog: Program | None = None
    abstr: object | None = None
    task: object | None = None     # the witness pairs (a Task)
    probe: tuple | None = None     # (grid, expected_output) for abstractions
    label: dict = field(default_factory=dict)   # position -> new name (local repair)

    def positions(self) -> list[Position]:
        if self.kind == "solution":
            return primitive_positions(self.prog)
        return body_positions(self.abstr.body)

    def with_label(self, position: Position, name: str) -> "Artifact":
        label = dict(self.label)
        label[position] = name
        return replace(self, label=label)

    def apply(self, sigma: dict[str, str] | None = None) -> "Artifact":
        """Return the artifact with its label (and optionally a global
        relabeling) applied.

        The label is *baked in*: the returned artifact's program (or
        abstraction body) is the effective one, and its label is cleared,
        so applying twice is a no-op and the result can be installed
        directly.
        """
        if self.kind == "solution":
            prog = self.prog
            for pos, name in self.label.items():
                prog = relabel_at(prog, pos, name)
            if sigma:
                prog = relabel_by_name(prog, sigma)
            return replace(self, prog=prog, label={})
        body = self.abstr.body
        for pos, name in self.label.items():
            body = relabel_body_at(body, pos, name)
        if sigma:
            body = relabel_body_by_name(body, sigma)
        return replace(self, abstr=replace(self.abstr, body=body), label={})


def candidate_names(name: str, name_to_group: dict[str, list[str]]) -> list[str]:
    """The primitives an agent may substitute for ``name``.

    Restricted to the same type signature. This restriction is *public
    information* — the DSL's signatures are part of the substrate, not of
    the injection — so it is not a leak of the permutation. It is also
    what makes the repair search cheap.
    """
    return list(name_to_group.get(name, [name]))


def agreement(a: Artifact, ev, abstractions: dict) -> float:
    """How much of the artifact's own witness it reproduces, in [0, 1].

    The artifact's *effective* program is the one with its relabelings
    applied — that is the candidate under test.

    Charged to the evaluator: a solution's agreement is measured by
    evaluating the (relabelled) program on the task's demonstration
    pairs, which is one candidate-evaluation. An abstraction's agreement
    is a single probe execution, charged the same way.
    """
    if a.kind == "solution":
        fit = ev.evaluate(a.apply().prog, a.task)
        return fit.solved_frac
    grid, expected = a.probe
    out = run_abstraction(a.apply().abstr, [grid], abstractions)
    ev.evaluations += 1
    return 1.0 if out == expected else 0.0


def _try_label(a: Artifact, pos: Position, name: str, ev, abstractions) -> float:
    trial = a.with_label(pos, name)
    return agreement(trial, ev, abstractions)


def local_repair(
    artifacts: Sequence[Artifact],
    name_to_group: dict[str, list[str]],
    ev,
    abstractions: dict,
    max_rounds: int = 4,
) -> dict:
    """Repair each artifact on its own, by hill-climbing on its witness.

    No constraint links the artifacts: two may end up repaired
    inconsistently. Returns the repaired artifacts and a stats dict.
    """
    repaired: list[Artifact] = []
    evals_before = ev.evaluations
    n_restored = 0
    for a in artifacts:
        positions = a.positions()
        current = a
        cur_score = agreement(current, ev, abstractions)
        for _ in range(max_rounds):
            best = None
            for pos in positions:
                for q in candidate_names(pos[1], name_to_group):
                    if q == pos[1]:
                        continue
                    score = _try_label(current, pos, q, ev, abstractions)
                    if best is None or score > best[0]:
                        best = (score, pos, q)
            if best is not None and best[0] > cur_score:
                cur_score = best[0]
                current = current.with_label(best[1], best[2])
            else:
                break
        final = agreement(current, ev, abstractions)
        if final >= 1.0:
            n_restored += 1
        repaired.append(current.apply())
    return {
        "artifacts": repaired,
        "n_restored": n_restored,
        "n_artifacts": len(artifacts),
        "evals": ev.evaluations - evals_before,
        "mechanism": "local_repair",
    }


def joint_context(
    artifacts: Sequence[Artifact],
    name_to_group: dict[str, list[str]],
    ev,
    abstractions: dict,
    max_rounds: int = 4,
) -> dict:
    """Infer one global context ``sigma`` shared by every artifact.

    Coordinate ascent on the *total* witness agreement over all
    artifacts. The true world change restores every artifact at once, so
    the objective has a clear maximum; a relabeling that helps one
    artifact while hurting another is rejected, which is precisely the
    discipline a per-artifact repair does not impose.
    """
    evals_before = ev.evaluations
    names: list[str] = []
    for a in artifacts:
        for _i, name, _h in a.positions():
            if name not in names:
                names.append(name)
    sigma: dict[str, str] = {}

    def total(sig: dict[str, str]) -> float:
        return sum(agreement(a.apply(sig), ev, abstractions) for a in artifacts)

    cur = total(sigma)
    for _ in range(max_rounds):
        improved = False
        for name in names:
            for q in candidate_names(name, name_to_group):
                if q == sigma.get(name, name):
                    continue
                trial = dict(sigma)
                trial[name] = q
                score = total(trial)
                if score > cur + 1e-9:
                    cur = score
                    sigma = trial
                    improved = True
        if not improved:
            break
    # Drop identity entries.
    sigma = {k: v for k, v in sigma.items() if k != v}
    final = total(sigma)
    n_restored = sum(
        1 for a in artifacts if agreement(a.apply(sigma), ev, abstractions) >= 1.0
    )
    return {
        "sigma": sigma,
        "artifacts": [a.apply(sigma) for a in artifacts],
        "n_restored": n_restored,
        "n_artifacts": len(artifacts),
        "evals": ev.evaluations - evals_before,
        "agreement": final,
        "mechanism": "joint_context",
    }
