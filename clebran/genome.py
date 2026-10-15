"""Typed genetic operators over the linear program IR (§5.2).

All operators preserve the static-type discipline via registry.compatible:
an argument slot expecting type T only ever receives I/registers/constants
whose static type subsumes into T. A single `repair` pass underlies random
generation, crossover splicing, and (later) channel-fragment injection —
anything that can produce dangling or ill-typed register references.

Fragments (§5.3) are dependency-closed statement slices with internal refs
renumbered from 0 and external refs replaced by ("hole", type_name); repair
fills holes on injection.
"""
from __future__ import annotations

import random

from .dsl.program import Program, Statement, Arg, statement_return_type
from .dsl.registry import PRIMITIVES, CONSTANTS, compatible

Fragment = tuple  # tuple[Statement, ...] with holes

# A2 — within-mutation sub-operator registry. The base weights mirror
# the hard-coded probabilities in the legacy ``mutate`` method.
_SUB_OPS = ("swap_fn", "mut_arg", "mut_grow", "mut_insert", "mut_delete", "mut_const")
_SUB_OP_BASE_WEIGHTS = {
    "swap_fn": 0.25,
    "mut_arg": 0.25,
    "mut_grow": 0.20,
    "mut_insert": 0.10,
    "mut_delete": 0.10,
    "mut_const": 0.10,
}


class GenomeOps:
    def __init__(
        self,
        pool: list[str],
        rng: random.Random,
        max_len: int = 12,
        p_higher_order: float = 0.25,
        abstractions: dict | None = None,
        p_abstraction: float = 0.2,
        adaptive_sub_ops: bool = False,
    ):
        self.pool = [p for p in pool if p in PRIMITIVES]
        self.rng = rng
        self.max_len = max_len
        self.p_higher_order = p_higher_order
        self.fn_weights: dict[str, float] | None = None  # signal payload bias
        # per-lineage recovered vocabulary (shared dict, grows in place); a
        # statement may use an abstraction as its head (single ("abstr",name)
        # statement, one MDL unit), typed via its stored signature.
        self.abstractions: dict = abstractions if abstractions is not None else {}
        self.p_abstraction = p_abstraction
        # constants grouped by type for fast sampling
        self._consts_by_type: dict[str, list[str]] = {}
        for name, (_, t) in CONSTANTS.items():
            self._consts_by_type.setdefault(t, []).append(name)
        for v in self._consts_by_type.values():
            v.sort()
        # A2 — adaptive within-mutation sub-operator selection. When
        # enabled, the within-mutation choice among swap_fn / mut_arg /
        # mut_grow / mut_insert / mut_delete / mut_const is re-weighted
        # by an exponentially-decayed credit per sub-operator (the
        # fraction of recent children that matched or improved on their
        # parent), with a small floor so no sub-operator is starved. This
        # is the A2 ("operator self-modification") arm: the lineage
        # observes its own mutation history and re-weights the operators
        # that are working. See `mutate_with_op` and `sub_op_credit`.
        self.adaptive_sub_ops = adaptive_sub_ops
        # sub_op_w[op] = exponentially-decayed win count; sub_op_n[op] =
        # exponentially-decayed total count. Both are updated by
        # `sub_op_credit(win)` and read by `sub_op_weight(op)`.
        self.sub_op_w: dict[str, float] = {op: 0.0 for op in _SUB_OPS}
        self.sub_op_n: dict[str, float] = {op: 0.0 for op in _SUB_OPS}
        # Callback for shared credit (set by Lineage at
        # construction when share_sub_op_credit=True). When set,
        # ``sub_op_weight`` reads from the shared dict instead of
        # ``self.sub_op_{w,n}``. ``sub_op_credit`` always writes to
        # ``self.sub_op_{w,n}`` (per-task) — the Lineage also writes
        # to the shared dict in ``step_generation``.
        self._shared_credit_getter = None

    # ---------- callable-head resolution (primitive or abstraction) ----------

    def _srt(self, prog: Program, i: int) -> str:
        return statement_return_type(prog, i, self.abstractions)

    def _head_params(self, head: Arg) -> tuple:
        """Static parameter types of a ("prim"|"abstr", name) head; () for a
        register-valued or unknown head (repair then treats slots as Any)."""
        kind, name = head
        if kind == "prim":
            return PRIMITIVES[name].params
        if kind == "abstr" and name in self.abstractions:
            return self.abstractions[name].params
        return ()

    def _pick_head(self) -> Arg:
        if self.abstractions and self.rng.random() < self.p_abstraction:
            return ("abstr", self.rng.choice(list(self.abstractions)))
        return ("prim", self._pick_fn())

    # ---------- sources: what can fill an argument slot of type T ----------

    def _sources_for(
        self, prog_prefix: list[Statement], expected: str, prog: Program
    ) -> list[Arg]:
        out: list[Arg] = []
        if compatible("Grid", expected):
            out.append(("in", None))
        for i in range(len(prog_prefix)):
            rt = self._srt(prog,i) if i < len(prog.statements) else "Any"
            if compatible(rt, expected):
                out.append(("reg", i))
        for t, names in self._consts_by_type.items():
            if compatible(t, expected):
                out.extend(("const", n) for n in names)
        if compatible("Callable", expected):
            out.extend(("prim", n) for n in self.pool)
        return out

    def _random_arg(self, prog: Program, upto: int, expected: str) -> Arg | None:
        """Pick a random source of type `expected` from registers < upto,
        input, constants, or primitives."""
        cands: list[Arg] = []
        if compatible("Grid", expected):
            cands.append(("in", None))
        regs = [
            ("reg", i)
            for i in range(upto)
            if compatible(self._srt(prog,i), expected)
        ]
        cands.extend(regs)
        for t, names in self._consts_by_type.items():
            if compatible(t, expected):
                cands.extend(("const", n) for n in names)
        if compatible("Callable", expected):
            cands.extend(("prim", n) for n in self.pool)
        if not cands:
            return None
        # bias toward registers so programs actually compose
        if regs and self.rng.random() < 0.5:
            return self.rng.choice(regs)
        return self.rng.choice(cands)

    def _pick_fn(self) -> str:
        if self.fn_weights:
            return self.rng.choices(
                self.pool,
                weights=[self.fn_weights.get(p, 1.0) for p in self.pool],
                k=1,
            )[0]
        return self.rng.choice(self.pool)

    def _random_statement(self, prog: Program, pos: int) -> Statement | None:
        """A random well-typed statement usable at index pos — head is a
        primitive or (with prob p_abstraction) a discovered abstraction."""
        for _ in range(30):
            head = self._pick_head()
            args = []
            ok = True
            for pt in self._head_params(head):
                a = self._random_arg(prog, pos, pt)
                if a is None:
                    ok = False
                    break
                args.append(a)
            if ok:
                return Statement(head, tuple(args))
        return None

    # ---------- generation ----------

    def enumerate_depth1(self, max_per_fn: int = 400) -> list[Program]:
        """All single-statement programs over the pool whose args draw from
        {I} ∪ typed constants. Complete coverage of the depth-1-with-
        constants space (capped per fn), used once at first seeding so
        near-atomic tasks are found deterministically rather than sampled."""
        from itertools import product

        out: list[Program] = []
        for fn in sorted(self.pool):
            sig = PRIMITIVES[fn]
            if not compatible(sig.returns, "Grid") and sig.returns not in (
                "Any", "Element", "Piece"
            ):
                continue
            slots: list[list[Arg]] = []
            ok = True
            for pt in sig.params:
                cands: list[Arg] = []
                if compatible("Grid", pt):
                    cands.append(("in", None))
                for t, names in self._consts_by_type.items():
                    if compatible(t, pt):
                        cands.extend(("const", n) for n in names)
                if not cands:
                    ok = False
                    break
                slots.append(cands)
            if not ok:
                continue
            combos = list(product(*slots)) if slots else [()]
            if len(combos) > max_per_fn:
                combos = self.rng.sample(combos, max_per_fn)
            for combo in combos:
                # require I somewhere: constants-only programs ignore input
                if slots and not any(a == ("in", None) for a in combo):
                    continue
                out.append(Program([Statement(("prim", fn), tuple(combo))]))
        return out

    def enumerate_depth2(self, cap: int = 1500, per_skeleton: int = 2) -> list[Program]:
        """Depth-2 skeleton sweep: x0 = fn1(…); O = fn2(…, x0, …) over
        grid-pipeline primitives, with `per_skeleton` random constant
        assignments each (exact constants are the memetic sweep's job).
        With enumerate_depth1 this makes the D1 bucket (reference depth
        ≤ 2) a systematic search rather than a lottery."""
        out: list[Program] = []
        pipe1 = []  # fns whose args can come from {I, consts}
        for fn in sorted(self.pool):
            sig = PRIMITIVES[fn]
            if any(
                not (
                    compatible("Grid", pt)
                    or any(compatible(t, pt) for t in self._consts_by_type)
                )
                for pt in sig.params
            ):
                continue
            pipe1.append(fn)
        for fn1 in pipe1:
            sig1 = PRIMITIVES[fn1]
            for fn2 in sorted(self.pool):
                sig2 = PRIMITIVES[fn2]
                for _ in range(per_skeleton):
                    prog = Program([])
                    args1 = []
                    ok = True
                    for pt in sig1.params:
                        a = self._random_arg(prog, 0, pt)
                        if a is None:
                            ok = False
                            break
                        args1.append(a)
                    if not ok:
                        continue
                    prog.statements.append(
                        Statement(("prim", fn1), tuple(args1))
                    )
                    x0_t = self._srt(prog,0)
                    slots = [
                        k for k, pt in enumerate(sig2.params)
                        if compatible(x0_t, pt)
                    ]
                    if not slots:
                        break  # no wiring possible for this skeleton
                    use = self.rng.choice(slots)
                    args2 = []
                    for k, pt in enumerate(sig2.params):
                        if k == use:
                            args2.append(("reg", 0))
                            continue
                        a = self._random_arg(prog, 1, pt)
                        if a is None:
                            ok = False
                            break
                        args2.append(a)
                    if not ok:
                        continue
                    prog.statements.append(
                        Statement(("prim", fn2), tuple(args2))
                    )
                    if self._returns_grid(prog):
                        out.append(prog)
        if len(out) > cap:
            out = self.rng.sample(out, cap)
        return out

    def single_statement_program(self, fn: str) -> Program | None:
        """One statement `O = fn(args)` with random typed args — used by
        ramped init so every depth-1 head is sampled each seeding."""
        prog = Program([])
        st = None
        for _ in range(10):
            sig = PRIMITIVES[fn]
            args = []
            ok = True
            for pt in sig.params:
                a = self._random_arg(prog, 0, pt)
                if a is None:
                    ok = False
                    break
                args.append(a)
            if ok:
                st = Statement(("prim", fn), tuple(args))
                break
        if st is None:
            return None
        prog.statements.append(st)
        self._force_grid_output(prog)
        return prog if self._returns_grid(prog) else None

    def random_program(self, length: int | None = None) -> Program | None:
        n = length or self.rng.randint(1, self.max_len // 2)
        prog = Program([])
        for i in range(n):
            st = self._random_statement(prog, i)
            if st is None:
                return None
            prog.statements.append(st)
        self._force_grid_output(prog)
        return prog if self._returns_grid(prog) else None

    def _returns_grid(self, prog: Program) -> bool:
        if not prog.statements:
            return False
        rt = self._srt(prog,len(prog.statements) - 1)
        return compatible(rt, "Grid") or rt in ("Any", "Element", "Piece")

    def _force_grid_output(self, prog: Program) -> None:
        """If the final statement can't produce a grid, append one that can."""
        if self._returns_grid(prog) or len(prog.statements) >= self.max_len:
            return
        grid_prims = [
            p for p in self.pool if compatible(PRIMITIVES[p].returns, "Grid")
        ]
        self.rng.shuffle(grid_prims)
        pos = len(prog.statements)
        for fn in grid_prims:
            sig = PRIMITIVES[fn]
            args = []
            ok = True
            for pt in sig.params:
                a = self._random_arg(prog, pos, pt)
                if a is None:
                    ok = False
                    break
                args.append(a)
            if ok:
                prog.statements.append(Statement(("prim", fn), tuple(args)))
                return

    # ---------- repair (shared by crossover / injection / deletion) ----------

    def repair(self, prog: Program) -> Program | None:
        """Fix dangling ("reg", i>=pos), ill-typed refs, and ("hole", T) args."""
        for pos, st in enumerate(prog.statements):
            new_fn = st.fn
            if st.fn[0] == "hole" or (st.fn[0] == "reg" and st.fn[1] >= pos):
                # callee dangling: re-point to a callable register, or swap in
                # a random primitive of matching arity
                cands = [
                    i for i in range(pos)
                    if self._srt(prog,i) in ("Callable", "Any")
                ]
                if cands and self.rng.random() < 0.5:
                    new_fn = ("reg", self.rng.choice(cands))
                else:
                    prims = [
                        p for p in self.pool
                        if PRIMITIVES[p].arity == len(st.args)
                    ]
                    if not prims:
                        return None
                    new_fn = ("prim", self.rng.choice(prims))
            head_params = self._head_params(new_fn)
            new_args = []
            for k, a in enumerate(st.args):
                expected = head_params[k] if k < len(head_params) else "Any"
                kind, payload = a
                bad = (
                    kind == "hole"
                    or (kind == "reg" and payload >= pos)
                    or (
                        kind == "reg"
                        and not compatible(
                            self._srt(prog,payload), expected
                        )
                    )
                )
                if kind == "hole" and k >= len(head_params):
                    expected = payload  # head has no static type for this slot
                if bad:
                    repl = self._random_arg(prog, pos, expected)
                    if repl is None:
                        return None
                    new_args.append(repl)
                else:
                    new_args.append(a)
            prog.statements[pos] = Statement(new_fn, tuple(new_args))
        self._force_grid_output(prog)
        return prog if self._returns_grid(prog) else None

    # ---------- mutation ----------

    def mutate(self, parent: Program) -> Program | None:
        """Apply a single sub-operator to `parent`, return the child (or
        None on failure). The sub-operator is chosen at random from
        the base-weight distribution. For the adaptive variant (A2),
        use ``mutate_with_op`` instead, which returns the chosen
        sub-operator's name for credit assignment."""
        prog = Program(list(parent.statements))
        op = self.rng.random()
        if op < 0.25:
            ok = self._mut_swap_fn(prog)
        elif op < 0.50:
            ok = self._mut_arg(prog)
        elif op < 0.70 and len(prog.statements) < self.max_len:
            ok = self._mut_grow(prog)
        elif op < 0.80 and len(prog.statements) < self.max_len:
            ok = self._mut_insert(prog)
        elif op < 0.90 and len(prog.statements) > 1:
            ok = self._mut_delete(prog)
        else:
            ok = self._mut_const(prog)
        if not ok:
            return None
        return self.repair(prog)

    # ---------- A2: adaptive within-mutation sub-operators ----------

    def mutate_with_op(self, parent: Program) -> tuple[Program | None, str]:
        """Same as ``mutate`` but with adaptive sub-operator selection
        (A2 / roadmap §A2) and a return tuple of ``(child, sub_op)``.

        ``sub_op`` is the name of the sub-operator that was *attempted*
        (e.g. ``"swap_fn"``, ``"mut_grow"``). When the chosen sub-op is
        not applicable (e.g. ``mut_grow`` on a max-length program),
        the available set is built from the parent's state and one
        is picked. If the chosen sub-op fails (e.g. the parent has no
        eligible statement to mutate), the returned ``child`` is
        ``None`` and ``sub_op`` is the chosen one — the caller can
        still credit the operator (a *failure* is information: the
        operator doesn't work on this state).

        The sub-operator weights are exponentially-decayed win rates
        over recent children, floored at 2% so no operator is starved.
        On a cold start, the base weights (matching the hard-coded
        ones in ``mutate``) are used until each operator has at least
        5 samples.
        """
        prog = Program(list(parent.statements))
        # Build the set of *applicable* sub-operators from the parent's
        # state. Operators not in the set are skipped so we never
        # choose them (e.g. ``mut_grow`` on a max-length program).
        avail = ["swap_fn", "mut_arg", "mut_const"]
        if len(prog.statements) < self.max_len:
            avail.extend(["mut_grow", "mut_insert"])
        if len(prog.statements) > 1:
            avail.append("mut_delete")
        # Pick the sub-operator with adaptive weights (or uniform
        # random for the cold start, before enough samples).
        if self.adaptive_sub_ops:
            weights = [self.sub_op_weight(op) for op in avail]
        else:
            weights = [1.0] * len(avail)
        sub_op = self.rng.choices(avail, weights=weights, k=1)[0]
        # Map sub_op name → method on this class. The legacy
        # methods are named ``_mut_swap_fn``, ``_mut_arg``,
        # ``_mut_grow``, ``_mut_insert``, ``_mut_delete``,
        # ``_mut_const``. Most start with ``_mut_``; ``swap_fn``
        # is the odd one (it became a sub-op of ``mutate`` but
        # kept the ``_mut_swap_fn`` method name). Direct dispatch:
        method = {
            "swap_fn":   self._mut_swap_fn,
            "mut_arg":   self._mut_arg,
            "mut_grow":  self._mut_grow,
            "mut_insert": self._mut_insert,
            "mut_delete": self._mut_delete,
            "mut_const":  self._mut_const,
        }[sub_op]
        ok = method(prog)
        if not ok:
            return None, sub_op
        child = self.repair(prog)
        return child, sub_op

    def sub_op_weight(self, sub_op: str) -> float:
        """Adaptive weight for a within-mutation sub-operator. The
        weight is the operator's exponentially-decayed win rate
        (fraction of recent children that matched or improved on
        their parent) scaled by the operator's base weight and
        floored at 2% so no operator is starved.

        On a cold start (n < 5 samples), the base weight from
        ``_SUB_OP_BASE_WEIGHTS`` is returned unchanged.

        When the lineage has ``share_sub_op_credit=True``, the
        shared credit dict is used instead of the per-task one
        (via the ``_shared_credit_getter`` callback set by the
        Lineage at construction).
        """
        base = _SUB_OP_BASE_WEIGHTS[sub_op]
        # Read from the shared credit dict if sharing is enabled.
        if self._shared_credit_getter is not None:
            w, n = self._shared_credit_getter(sub_op)
        else:
            w, n = self.sub_op_w[sub_op], self.sub_op_n[sub_op]
        if n < 5:
            return base
        win_rate = w / n
        # Scale: when win_rate = 0.5 (random), weight = base. When
        # win_rate > 0.5, weight > base. When win_rate < 0.5, weight
        # < base (but floored at 0.02). This is the A2 "self-
        # modification" of the operator pool.
        return max(0.02, base * (1.0 + win_rate - 0.5))

    def sub_op_credit(self, sub_op: str, win: bool, decay: float = 0.99) -> None:
        """Update the exponentially-decayed credit for a within-
        mutation sub-operator. ``win`` is True iff the child
        matched or improved on its parent's fitness key. Decay
        defaults to 0.99 (so the lookback is ~100 samples)."""
        self.sub_op_n[sub_op] = self.sub_op_n[sub_op] * decay + 1.0
        self.sub_op_w[sub_op] = self.sub_op_w[sub_op] * decay + (1.0 if win else 0.0)

    def _mut_swap_fn(self, prog: Program) -> bool:
        pos = self.rng.randrange(len(prog.statements))
        st = prog.statements[pos]
        if st.fn[0] != "prim":
            return False
        old = PRIMITIVES[st.fn[1]]
        cands = [
            p
            for p in self.pool
            if p != st.fn[1]
            and PRIMITIVES[p].arity == old.arity
            and all(
                compatible(a, b)
                for a, b in zip(old.params, PRIMITIVES[p].params)
            )
        ]
        if not cands:
            return False
        prog.statements[pos] = Statement(("prim", self.rng.choice(cands)), st.args)
        return True

    def _mut_arg(self, prog: Program) -> bool:
        pos = self.rng.randrange(len(prog.statements))
        st = prog.statements[pos]
        if not st.args:
            return False
        k = self.rng.randrange(len(st.args))
        hp = self._head_params(st.fn)
        expected = hp[k] if k < len(hp) else "Any"
        a = self._random_arg(prog, pos, expected)
        if a is None:
            return False
        args = list(st.args)
        args[k] = a
        prog.statements[pos] = Statement(st.fn, tuple(args))
        return True

    def _mut_grow(self, prog: Program) -> bool:
        """Subtree replacement, linear-IR style (§5.2): insert a new random
        statement AND rewire a downstream argument to consume it, in one
        move — so composed structure can appear without surviving a neutral
        intermediate generation."""
        pos = self.rng.randrange(len(prog.statements) + 1)
        st = self._random_statement(prog, pos)
        if st is None:
            return False
        self._shift_refs(prog, pos, +1)
        prog.statements.insert(pos, st)
        new_type = self._srt(prog,pos)
        # find downstream arg slots that could consume the new register
        slots = []
        for j in range(pos + 1, len(prog.statements)):
            stj = prog.statements[j]
            hp = self._head_params(stj.fn)
            for k in range(len(stj.args)):
                expected = hp[k] if k < len(hp) else "Any"
                if compatible(new_type, expected):
                    slots.append((j, k))
        if not slots:
            return True  # plain insert; repair keeps it well-formed
        j, k = self.rng.choice(slots)
        stj = prog.statements[j]
        args = list(stj.args)
        args[k] = ("reg", pos)
        prog.statements[j] = Statement(stj.fn, tuple(args))
        return True

    def _mut_insert(self, prog: Program) -> bool:
        pos = self.rng.randrange(len(prog.statements) + 1)
        st = self._random_statement(prog, pos)
        if st is None:
            return False
        self._shift_refs(prog, pos, +1)
        prog.statements.insert(pos, st)
        return True

    def _mut_delete(self, prog: Program) -> bool:
        pos = self.rng.randrange(len(prog.statements) - 1)  # never the output
        self._shift_refs(prog, pos + 1, -1, deleted=pos)
        del prog.statements[pos]
        return True

    def _mut_const(self, prog: Program) -> bool:
        """Swap a constant for another of the same type, or tweak an
        integer / integer-tuple value by ±1 into literal space (§5.2
        "tweak an integer/colour literal")."""
        spots = [
            (i, k, a)
            for i, st in enumerate(prog.statements)
            for k, a in enumerate(st.args)
            if a[0] == "const" or (a[0] == "lit" and isinstance(a[1], (int, tuple)))
        ]
        if not spots:
            return False
        i, k, a = self.rng.choice(spots)
        value = CONSTANTS[a[1]][0] if a[0] == "const" else a[1]
        st = prog.statements[i]
        args = list(st.args)
        if self.rng.random() < 0.5:
            # value tweak, as a literal: mixture of a ±1 local step and a
            # uniform jump in 0..9 (jumps cross zero-gradient valleys that
            # defeat pure hill-climbing, e.g. grid offsets)
            def step(v: int) -> int:
                if self.rng.random() < 0.3:
                    return self.rng.randint(0, 9)
                return v + self.rng.choice((-1, 1))

            if isinstance(value, bool):
                args[k] = ("lit", not value)
            elif isinstance(value, int):
                args[k] = ("lit", step(value))
            elif isinstance(value, tuple) and len(value) == 2:
                args[k] = ("lit", (step(value[0]), value[1])
                           if self.rng.random() < 0.5
                           else (value[0], step(value[1])))
            else:
                return False
        else:
            t = (
                CONSTANTS[a[1]][1] if a[0] == "const"
                else ("Integer" if isinstance(value, int) else "IntegerTuple")
            )
            options = self._consts_by_type.get(t, [])
            if not options:
                return False
            args[k] = ("const", self.rng.choice(options))
        prog.statements[i] = Statement(st.fn, tuple(args))
        return True

    def _shift_refs(
        self, prog: Program, from_pos: int, delta: int, deleted: int | None = None
    ) -> None:
        """Renumber ("reg", i) refs in statements >= from_pos.

        Insert at index p:  call with (from_pos=p, delta=+1) *before*
        inserting — refs i >= p become i+1.
        Delete of index d:  call with (from_pos=d+1, delta=-1, deleted=d)
        *before* deleting — refs i == d become holes, refs i > d become i-1.
        """
        def fix(a: Arg) -> Arg:
            if a[0] != "reg":
                return a
            i = a[1]
            if deleted is not None:
                if i == deleted:
                    return ("hole", "Any")
                return ("reg", i - 1) if i > deleted else a
            return ("reg", i + 1) if i >= from_pos else a

        for j in range(from_pos, len(prog.statements)):
            st = prog.statements[j]
            prog.statements[j] = Statement(
                fix(st.fn) if st.fn[0] == "reg" else st.fn,
                tuple(fix(a) for a in st.args),
            )

    # ---------- crossover ----------

    def crossover(self, a: Program, b: Program) -> Program | None:
        """Linear two-segment crossover: prefix of a + suffix of b, then
        repair dangling refs in the suffix."""
        if not a.statements or not b.statements:
            return None
        ca = self.rng.randint(0, len(a.statements) - 1)
        cb = self.rng.randint(0, len(b.statements) - 1)
        stmts = list(a.statements[:ca]) + list(b.statements[cb:])
        if not stmts or len(stmts) > self.max_len:
            return None
        # suffix refs pointing into b's prefix are dangling relative to the
        # child; offset them into hole-space and let repair re-wire.
        offset = ca - cb
        child = Program([])
        for j, st in enumerate(stmts):
            if j < ca:
                child.statements.append(st)
                continue

            def remap(x: Arg) -> Arg:
                if x[0] == "reg":
                    ni = x[1] + offset
                    if 0 <= ni < j:
                        return ("reg", ni)
                    return ("hole", "Any")
                return x

            child.statements.append(
                Statement(
                    remap(st.fn) if st.fn[0] == "reg" else st.fn,
                    tuple(remap(x) for x in st.args),
                )
            )
        return self.repair(child)

    # ---------- fragments (§5.3) ----------

    def extract_fragment(self, prog: Program, max_size: int) -> Fragment | None:
        """Dependency-closed slice ending at a random register, ≤ max_size
        statements, internal refs renumbered, external refs -> holes."""
        if not prog.statements:
            return None
        end = self.rng.randrange(len(prog.statements))
        keep = {end}
        frontier = [end]
        while frontier and len(keep) < max_size:
            i = frontier.pop()
            st = prog.statements[i]
            for kind, payload in (st.fn, *st.args):
                if kind == "reg" and payload not in keep and len(keep) < max_size:
                    keep.add(payload)
                    frontier.append(payload)
        order = sorted(keep)
        index = {old: new for new, old in enumerate(order)}
        out = []
        for old in order:
            st = prog.statements[old]

            def remap(x: Arg) -> Arg:
                if x[0] == "reg":
                    return ("reg", index[x[1]]) if x[1] in index else ("hole", "Any")
                return x

            out.append(
                Statement(
                    remap(st.fn) if st.fn[0] == "reg" else st.fn,
                    tuple(remap(x) for x in st.args),
                )
            )
        return tuple(out)

    def inject_fragment(self, parent: Program, frag: Fragment) -> Program | None:
        """Splice a fragment at a random position and repair. This is both
        library-reuse mutation and channel-fragment injection."""
        if len(parent.statements) + len(frag) > self.max_len + 4:
            return None
        pos = self.rng.randint(0, len(parent.statements))
        prog = Program(list(parent.statements))
        for _ in range(len(frag)):
            self._shift_refs(prog, pos, +1)
        # renumber fragment-internal refs to absolute positions
        for j, st in enumerate(frag):
            def remap(x: Arg) -> Arg:
                if x[0] == "reg":
                    return ("reg", x[1] + pos)
                return x
            prog.statements.insert(
                pos + j,
                Statement(
                    remap(st.fn) if st.fn[0] == "reg" else st.fn,
                    tuple(remap(x) for x in st.args),
                ),
            )
        return self.repair(prog)
