"""Open-world adaptation: detecting that the world model is wrong.

The implementation of the direction specified in
``open-world-learning-spec.md`` (roadmap Strand E). The rig's substrate is
ARC program synthesis, where the "world" an open-world agent lives in has
two layers that can change mid-run:

* the **primitive layer** — what each DSL primitive *means* when the
  interpreter executes it;
* the **task layer** — the rules that define a task family.

This package injects a change to the primitive layer (a permutation of the
semantics within each signature class), detects the change from the
agent's side, and measures what adaptation costs. It is deliberately
pure-symbolic and additive: no existing module is modified, and the
injection is applied by swapping one module-level binding in
``clebran.dsl.interpreter`` (the registry the interpreter dispatches
through) inside a context manager.

Modules:

* :mod:`clebran.open_world.injection` — the world's change: signature
  classes, the permutation, the null (schedule-only) control.
* :mod:`clebran.open_world.detect` — the detection policy: the agent
  re-verifies its own stored solutions and notices when they stop working.
* :mod:`clebran.open_world.adapt` — the two adaptation mechanisms:
  witness-bound local repair and joint context inference.
* :mod:`clebran.open_world.metrics` — the SAIL-ON measures and the
  repo-native endpoints.
* :mod:`clebran.open_world.arm` — the arm runner (B5 control, B5+R,
  B5+C, B5-null).
* :mod:`clebran.open_world.gates` — the Stage-0 validity gates.
"""
from __future__ import annotations

from .injection import (
    Injection,
    NullInjection,
    PermutationInjection,
    behavioral_classes,
    choose_permutation,
    signature_groups,
)
from .metrics import owl_metrics, OwlMetrics
from .detect import Detector

__all__ = [
    "Injection",
    "NullInjection",
    "PermutationInjection",
    "behavioral_classes",
    "choose_permutation",
    "signature_groups",
    "owl_metrics",
    "OwlMetrics",
    "Detector",
]
