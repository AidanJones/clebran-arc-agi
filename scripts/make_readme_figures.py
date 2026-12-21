"""Generate the figures used by the root README.

Pure-stdlib SVG generation: no matplotlib, no network, no new dependencies.
Every number is transcribed from a frozen artifact under ``experiments/``
or from a paper's abstract / results table, and the source is named in the
figure's own footer line, so a figure can never drift from the data without
the drift being visible.

Usage::

    uv run python scripts/make_readme_figures.py
    uv run python scripts/make_readme_figures.py --out docs/figures

The SVGs are committed, so the README renders on GitHub without running
anything.
"""
from __future__ import annotations

import argparse
import html
import math
import sys
from pathlib import Path
from _run_log import run_with_log

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "docs" / "figures"

INK = "#1f2933"
MUTED = "#6b7280"
FAINT = "#94a3b8"
GRID = "#e5e7eb"
PANEL = "#f8fafc"
BLUE = "#2563eb"
TEAL = "#0d9488"
AMBER = "#d97706"
RED = "#dc2626"
GREEN = "#16a34a"
PURPLE = "#7c3aed"
SLATE = "#64748b"

FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


class Svg:
    """A tiny SVG canvas: enough primitives for schematic + chart figures."""

    def __init__(self, width: int, height: int, title: str, subtitle: str | None = None):
        self.w = width
        self.h = height
        self.title = title
        self.subtitle = subtitle
        self.parts: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" '
            f'aria-label="{html.escape(title)}">',
            f"<title>{html.escape(title)}</title>",
            f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
        ]
        # the title block is drawn here so every figure carries it
        self.text(32, 40, title, size=20, weight=700)
        if subtitle:
            self.text(32, 62, subtitle, size=13, fill=MUTED)

    # -- primitives ----------------------------------------------------
    def rect(self, x, y, w, h, fill=PANEL, stroke=None, rx=6, opacity=None, dash=None, sw=1.0):
        op = f' opacity="{opacity}"' if opacity is not None else ""
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}"{st}{da}{op}/>'
        )

    def line(self, x1, y1, x2, y2, stroke=GRID, width=1.0, dash=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}"{da}/>'
        )

    def circle(self, cx, cy, r, fill=BLUE, stroke=None, opacity=None):
        op = f' opacity="{opacity}"' if opacity is not None else ""
        st = f' stroke="{stroke}" stroke-width="1.2"' if stroke else ""
        self.parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}"{st}{op}/>'
        )

    def text(self, x, y, s, size=13, fill=INK, anchor="start", weight=400, opacity=None):
        op = f' opacity="{opacity}"' if opacity is not None else ""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{op}>'
            f"{html.escape(str(s))}</text>"
        )

    def arrow(self, x1, y1, x2, y2, color=INK, width=2.0, head=7.0):
        self.line(x1, y1, x2, y2, stroke=color, width=width)
        ang = math.atan2(y2 - y1, x2 - x1)
        for sign in (1, -1):
            a = ang + math.pi + sign * 0.45
            self.line(
                x2, y2, x2 + head * math.cos(a), y2 + head * math.sin(a),
                stroke=color, width=width,
            )

    def chip(self, x, y, label, fill, text_fill="#ffffff", size=11, pad=8, h=20):
        w = pad * 2 + len(label) * (size * 0.58)
        self.rect(x, y, w, h, fill=fill, rx=h / 2)
        self.text(x + w / 2, y + h / 2 + size * 0.36, label, size=size,
                  fill=text_fill, anchor="middle", weight=600)
        return w

    # -- chrome --------------------------------------------------------
    def header(self, x=32, y=40):
        """Content start y. The title block is already drawn by ``__init__``."""
        return y + 46 if self.subtitle else y + 26

    def footer(self, note):
        self.text(32, self.h - 16, note, size=11, fill=FAINT)

    def write(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(self.parts + ["</svg>\n"]), encoding="utf-8")


# ---------------------------------------------------------------------------
# shared chart helper
# ---------------------------------------------------------------------------

def bar_panel(svg, x, y, w, rows, vmax, *, row_h=30, label_w=92, value_w=150,
              ticks=4, tick_fmt="{:,.1f}", bar_h=16):
    """Horizontal bars with optional +-SD whiskers.

    ``rows`` items: dict(label, value, color, err, note, strong).
    Value labels are placed clear of the whisker, never on top of it.
    Returns the y coordinate below the panel.
    """
    bx = x + label_w
    bw = w - label_w - value_w
    top = y
    bottom = y + row_h * len(rows)

    for i in range(ticks + 1):
        v = vmax * i / ticks
        gx = bx + bw * i / ticks
        svg.line(gx, top - 4, gx, bottom, stroke=GRID, width=1)
        svg.text(gx, bottom + 14, tick_fmt.format(v), size=10, fill=FAINT, anchor="middle")

    for i, row in enumerate(rows):
        cy = top + row_h * i + row_h / 2
        svg.text(x, cy + 4, row["label"], size=12,
                 weight=700 if row.get("strong") else 400,
                 fill=INK if row.get("strong") else SLATE)
        length = max(1.0, bw * row["value"] / vmax)
        svg.rect(bx, cy - bar_h / 2, length, bar_h, fill=row["color"], rx=3)
        label_x = bx + length + 10
        if row.get("err"):
            ex = bw * row["err"] / vmax
            x0 = max(bx, bx + length - ex)
            x1 = min(bx + bw, bx + length + ex)
            svg.line(x0, cy, x1, cy, stroke=INK, width=1.4)
            for xx in (x0, x1):
                svg.line(xx, cy - 4, xx, cy + 4, stroke=INK, width=1.4)
            label_x = x1 + 10
        label = row.get("value_text") or f"{row['value']:,.2f}"
        if row.get("err"):
            label += " ± " + (row.get("err_text") or f"{row['err']:,.2f}")
        svg.text(label_x, cy + 4, label, size=11, fill=INK,
                 weight=600 if row.get("strong") else 400)
        if row.get("note"):
            svg.text(x + w, cy + 4, row["note"], size=10, fill=MUTED, anchor="end")
    return bottom + 24


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------

def fig_hero(out: Path):
    svg = Svg(900, 300, "clebran: divergent lineages, constrained gossip, one central library",
              "The design under test — and the control that keeps the library but drops the "
              "divergence")
    y = 70

    # three lineages
    for i, (cx, color, tag) in enumerate([(90, BLUE, "lineage A"), (90, TEAL, "lineage B"),
                                          (90, AMBER, "lineage C")]):
        cy = y + 30 + i * 62
        svg.rect(36, cy - 24, 190, 48, fill=PANEL, stroke=color, rx=10, sw=1.6)
        svg.text(50, cy - 4, tag, size=12, weight=700, fill=color)
        svg.text(50, cy + 14, "x0 = fn(...); x1 = fn(x0, ...)", size=10, fill=MUTED)
        svg.circle(205, cy, 7, fill=color, opacity=0.85)

    # channel
    svg.rect(300, y + 12, 150, 152, fill="#fff7ed", stroke=AMBER, rx=10, dash="5 4", sw=1.6)
    svg.text(375, y + 42, "channel", size=13, weight=700, fill=AMBER, anchor="middle")
    svg.text(375, y + 60, "CH-CONSTRAINED(K, M)", size=10, fill=MUTED, anchor="middle")
    svg.text(375, y + 78, "bandwidth-limited", size=10, fill=MUTED, anchor="middle")
    svg.text(375, y + 110, "fragment", size=11, fill=INK, anchor="middle")
    svg.text(375, y + 126, "signal", size=11, fill=INK, anchor="middle")
    svg.text(375, y + 142, "recovered primitive", size=11, fill=INK, anchor="middle")
    svg.text(375, y + 158, "curriculum", size=11, fill=INK, anchor="middle")

    for i in range(3):
        cy = y + 30 + i * 62
        svg.arrow(232, cy, 296, y + 88, color=FAINT, width=1.6)

    # central library
    svg.rect(520, y + 12, 170, 152, fill="#eff6ff", stroke=BLUE, rx=10, sw=1.6)
    svg.text(605, y + 42, "central library", size=13, weight=700, fill=BLUE, anchor="middle")
    svg.text(605, y + 60, "B5 — one population,", size=10, fill=MUTED, anchor="middle")
    svg.text(605, y + 74, "mined abstractions", size=10, fill=MUTED, anchor="middle")
    for i in range(4):
        svg.rect(545, y + 90 + i * 17, 120, 12, fill=BLUE, rx=3, opacity=0.25 + 0.18 * i)

    svg.arrow(456, y + 88, 514, y + 88, color=FAINT, width=1.6)

    # verdict
    svg.rect(730, y + 12, 140, 152, fill="#f0fdf4", stroke=GREEN, rx=10, sw=1.6)
    svg.text(800, y + 42, "verdict", size=13, weight=700, fill=GREEN, anchor="middle")
    svg.text(800, y + 66, "the control wins", size=11, fill=INK, anchor="middle", weight=600)
    svg.text(800, y + 86, "B5 − B6 = +0.85", size=11, fill=INK, anchor="middle")
    svg.text(800, y + 102, "(~2.2 se)", size=10, fill=MUTED, anchor="middle")
    svg.text(800, y + 128, "communication is", size=10, fill=MUTED, anchor="middle")
    svg.text(800, y + 142, "transport, not discovery", size=10, fill=MUTED, anchor="middle")

    svg.footer("Source: papers/01-communication-cost/paper.md (abstract, §3.3); "
               "experiments/2026-07-22_frontier_recovered_scaled/")
    svg.write(out / "01-hero.svg")


def fig_pipeline(out: Path):
    svg = Svg(900, 366, "The three-stage pipeline, and where it is stuck",
              "discover → share → learn: two stages are solved, the first one is the open problem")
    y = 84

    stages = [
        ("1 · discover", PURPLE, "#f5f3ff", "open — the bottleneck",
         ["a lineage finds a program", "that solves a task", "0-for-6 mechanisms", "expanded reach"]),
        ("2 · share", AMBER, "#fff7ed", "works mechanically, buys nothing",
         ["fragments / signals / curricula", "cross the channel", "peers really use them",
          "no gain on real tasks"]),
        ("3 · learn", BLUE, "#eff6ff", "works — and is the control",
         ["mine solutions into", "a growing abstraction library", "B5 tops every ranking",
          "B5D: 124× more reuse"]),
    ]
    for i, (name, color, bg, verdict, lines) in enumerate(stages):
        x = 32 + i * 290
        svg.rect(x, y, 268, 170, fill=bg, stroke=color, rx=12, sw=1.6)
        svg.text(x + 16, y + 28, name, size=15, weight=700, fill=color)
        svg.chip(x + 16, y + 40, verdict, color)
        for j, line in enumerate(lines):
            svg.text(x + 16, y + 88 + j * 18, line, size=11, fill=INK)
        if i < 2:
            svg.arrow(x + 272, y + 85, x + 286, y + 85, color=FAINT, width=2)

    svg.rect(32, y + 186, 836, 58, fill=PANEL, stroke=GRID, rx=8)
    svg.text(48, y + 208, "What the rig measures: candidate-evaluations, matched across arms to "
                          "≤ 0.27 % spread (0.10 % on the 20-seed headline sweep).", size=12, fill=INK)
    svg.text(48, y + 228, "Wall-clock never enters a comparison.", size=12, fill=MUTED)
    svg.footer("Source: STATUS.md §A/§F; FINDINGS.md (headline, verdicts); "
               "papers/04-discovery-bottleneck/paper.md")
    svg.write(out / "02-pipeline.svg")


def fig_rig(out: Path):
    svg = Svg(900, 384, "Why the nulls are trustworthy: a matched-compute rig",
              "Everything that could confound a comparison is fixed, metered, or frozen")
    y = 84

    svg.rect(32, y, 270, 200, fill=PANEL, stroke=GRID, rx=10)
    svg.text(48, y + 26, "Fixed", size=14, weight=700, fill=INK)
    for j, line in enumerate([
        "same DSL (Hodel's arc-dsl)",
        "same interpreter, same caps",
        "same pure-outcome fitness",
        "same 30-task subset",
        "same primitive pool",
    ]):
        svg.text(48, y + 52 + j * 20, "· " + line, size=12, fill=SLATE)

    svg.rect(316, y, 270, 200, fill=PANEL, stroke=GRID, rx=10)
    svg.text(332, y + 26, "Metered", size=14, weight=700, fill=INK)
    for j, line in enumerate([
        "compute unit = candidate-evals",
        "audited spread ≤ 0.27 %",
        "0.10 % on the headline sweep",
        "verification on a separate",
        "evaluator (never bills the agent)",
    ]):
        svg.text(332, y + 52 + j * 20, "· " + line, size=12, fill=SLATE)

    svg.rect(600, y, 268, 200, fill=PANEL, stroke=GRID, rx=10)
    svg.text(616, y + 26, "Frozen", size=14, weight=700, fill=INK)
    for j, line in enumerate([
        "per-experiment README",
        "raw per-arm-seed summaries",
        "gate output + commit hash",
        "every paper number traceable",
        "149 tests in the suite",
    ]):
        svg.text(616, y + 52 + j * 20, "· " + line, size=12, fill=SLATE)

    svg.rect(32, y + 214, 836, 48, fill="#eff6ff", stroke=BLUE, rx=8)
    svg.text(48, y + 234, "Subsets in play: stage-1 (30 tasks, 69 primitives — the rig default) · "
                          "frontier (30 tasks, 68 primitives)", size=11, fill=INK)
    svg.text(48, y + 252, "eval split (400 tasks, 160 primitives) · hard15 (54) · random15 (44) — "
                          "each run logs its pool size, so the subset is auditable.", size=11,
             fill=MUTED)
    svg.footer("Source: STATUS.md §A/§M; scripts/subset_provenance_audit.py; "
               "experiments/*/README.md")
    svg.write(out / "03-rig.svg")


def fig_arm_ranking(out: Path):
    svg = Svg(900, 488, "Headline ranking: a single learner with a library beats every gossiping arm",
              "Frontier subset · 20 seeds × 4M candidate-evaluations · evolution-phase solves / 30 "
              "(± SD)")
    rows = [
        {"label": "B5 library", "value": 2.65, "err": 1.31, "color": BLUE, "strong": True},
        {"label": "B0 single", "value": 2.25, "err": 1.07, "color": TEAL},
        {"label": "B7 unconstrained", "value": 1.85, "err": 1.04, "color": SLATE},
        {"label": "B6 constrained", "value": 1.80, "err": 1.06, "color": SLATE},
        {"label": "B9 unconstrained", "value": 1.65, "err": 0.75, "color": SLATE},
        {"label": "B8 constrained", "value": 1.60, "err": 0.75, "color": SLATE},
        {"label": "B2 constrained", "value": 1.60, "err": 0.99, "color": SLATE},
        {"label": "B1 isolated", "value": 1.45, "err": 0.94, "color": AMBER},
    ]
    y = bar_panel(svg, 32, 96, 836, rows, vmax=4.2, ticks=3, tick_fmt="{:,.1f}", value_w=180)
    svg.text(124, y + 8, "blue = central library · teal = one population, all compute · "
                         "grey = lineages + channel · amber = isolated floor (no channel)",
             size=10, fill=MUTED)

    svg.rect(32, y + 24, 836, 62, fill="#f0fdf4", stroke=GREEN, rx=8)
    svg.text(48, y + 48, "The only statistically significant comparison in the study: "
                         "B5 − B6 = +0.85 solves (~2.2 se).", size=13, weight=700, fill=GREEN)
    svg.text(48, y + 68, "H1 supported — lineages do diverge (pairwise primitive Jaccard 0.57 ± 0.10). "
                         "H2 and H3 null across all four payload types.", size=12, fill=INK)
    svg.footer("Source: experiments/2026-07-22_frontier_recovered_scaled/ and "
               "experiments/2026-07-22_b5_central_library/analysis.txt; paper 1 §3.3")
    svg.write(out / "04-arm-ranking.svg")


def fig_cost_axis(out: Path):
    svg = Svg(900, 472, "The cost axis: communication is a transport tax, not a discovery engine",
              "Same runs, re-scored as candidate-evaluations per solve (lower is better, ± SD)")
    rows = [
        {"label": "B5 library", "value": 1.920, "err": 1.014, "color": BLUE, "strong": True,
         "value_text": "1.92 M"},
        {"label": "B0 single", "value": 2.334, "err": 1.284, "color": TEAL,
         "value_text": "2.33 M"},
        {"label": "B7 unconstrained", "value": 2.579, "err": 1.276, "color": SLATE,
         "value_text": "2.58 M"},
        {"label": "B6 constrained", "value": 2.632, "err": 1.242, "color": SLATE,
         "value_text": "2.63 M"},
        {"label": "B9 unconstrained", "value": 2.649, "err": 1.091, "color": SLATE,
         "value_text": "2.65 M"},
        {"label": "B8 constrained", "value": 2.737, "err": 1.131, "color": SLATE,
         "value_text": "2.74 M"},
        {"label": "B2 constrained", "value": 2.748, "err": 1.194, "color": SLATE,
         "value_text": "2.75 M"},
        {"label": "B1 isolated", "value": 3.141, "err": 1.183, "color": AMBER,
         "value_text": "3.14 M"},
    ]
    for r in rows:
        r["err_text"] = f"{r['err']:.2f} M"
    y = bar_panel(svg, 32, 96, 836, rows, vmax=4.5, ticks=3, tick_fmt="{:,.1f} M", value_w=170)

    svg.rect(32, y + 2, 836, 74, fill="#eff6ff", stroke=BLUE, rx=8)
    svg.text(48, y + 26, "Matched frontier re-score: B5 is 1.2× cheaper per solve than B0 and "
                         "1.6× cheaper than the isolated floor.", size=13, weight=700, fill=BLUE)
    svg.text(48, y + 46, "Corrected 2026-12-09: the earlier table mixed stage-1 rows with frontier "
                         "rows and claimed 7–10×. That claim is withdrawn.", size=12, fill=INK)
    svg.text(48, y + 64, "The original analysis.txt is kept as the historical record.", size=11,
             fill=MUTED)
    svg.footer("Source: experiments/2026-08-29_cost_axis/analysis_frontier.txt "
               "(frozen re-score, no new runs); paper 1 §3.3")
    svg.write(out / "05-cost-axis.svg")


def fig_library(out: Path):
    svg = Svg(900, 404, "The library mechanism is real — it just does not expand the frontier",
              "Dreaming (B5D) vs the central library (B5) at 4M candidate-evaluations")
    y = 92
    panels = [
        ("library size", 8.5, 17.0, "abstractions", "{:.1f}"),
        ("library used", 6.6, 85.7, "% of the library", "{:.1f}%"),
        ("cross-task reuse", 0.1, 12.4, "reuses per abstraction", "{:.1f}"),
        ("solves / 30", 12.13, 12.33, "tied (± 1.06 / ± 1.12)", "{:.2f}"),
    ]
    for i, (name, b5, b5d, unit, fmt) in enumerate(panels):
        x = 32 + i * 212
        svg.rect(x, y, 196, 196, fill=PANEL, stroke=GRID, rx=10)
        svg.text(x + 16, y + 26, name, size=13, weight=700, fill=INK)
        svg.text(x + 16, y + 44, unit, size=10, fill=MUTED)
        top = max(b5, b5d) or 1.0
        for j, (val, color, tag) in enumerate([(b5, BLUE, "B5"), (b5d, PURPLE, "B5D")]):
            by = y + 66 + j * 56
            h = 38 * val / top
            svg.rect(x + 16, by + (38 - h), 44, h, fill=color, rx=3)
            svg.text(x + 68, by + 22, fmt.format(val), size=14, weight=700, fill=color)
            svg.text(x + 68, by + 36, tag, size=10, fill=MUTED)
        if i == 3:
            svg.chip(x + 16, y + 164, "no frontier gain", AMBER)

    svg.rect(32, y + 208, 836, 58, fill="#f5f3ff", stroke=PURPLE, rx=8)
    svg.text(48, y + 230, "B5D's library is 2× larger, 13× more used and 124× more cross-task-reused "
                          "than B5's —", size=12, fill=INK)
    svg.text(48, y + 250, "and it solves the same number of tasks. Transport is solved; discovery "
                          "is not.", size=12, fill=MUTED)
    svg.footer("Source: FINDINGS.md (dreaming 4M escalation, 2026-08-30); "
               "experiments/2026-08-30_b5d_4m/")
    svg.write(out / "06-library.svg")


def fig_process(out: Path):
    svg = Svg(900, 412, "Process beats content: the order of acquisition matters, the content does not",
              "Paper 2 — three matched-compute teach→test experiments, cost-to-solve as the endpoint")
    y = 92

    svg.rect(32, y, 400, 230, fill=PANEL, stroke=GRID, rx=10)
    svg.text(48, y + 26, "Content: taught concepts are acquired, not deployed", size=13, weight=700)
    svg.text(48, y + 46, "peers solve 70–78 % of the tasks they are taught", size=11, fill=MUTED)
    svg.rect(48, y + 62, 300, 22, fill=GREEN, rx=4)
    svg.text(356, y + 78, "70–78 %", size=12, weight=700, fill=GREEN)
    svg.text(48, y + 104, "gain on real tasks", size=11, fill=MUTED)
    svg.rect(48, y + 112, 300, 22, fill=PANEL, stroke=GRID, rx=4)
    svg.rect(48, y + 112, 4, 22, fill=RED, rx=2)
    svg.text(356, y + 128, "≈ 0", size=12, weight=700, fill=RED)
    svg.text(48, y + 162, "Relevant teaching is neutral (−986 evals, p = 0.97);", size=11, fill=INK)
    svg.text(48, y + 180, "irrelevant teaching is harmful — negative transfer.", size=11, fill=INK)
    svg.text(48, y + 206, "No number of students amortises a per-student loss.", size=11, fill=MUTED)

    svg.rect(452, y, 416, 230, fill=PANEL, stroke=GRID, rx=10)
    svg.text(468, y + 26, "Process: hold content fixed, vary only the order", size=13, weight=700)
    svg.text(468, y + 46, "target solve rate on the held-out task (n = 54 runs per arm)",
             size=11, fill=MUTED)
    bars = [("foundations-first", 48.1, GREEN), ("shuffled", 38.9, SLATE),
            ("foundations-last", 33.3, RED), ("cold (no teaching)", 29.6, FAINT)]
    for j, (label, val, color) in enumerate(bars):
        by = y + 62 + j * 30
        svg.text(468, by + 13, label, size=11, fill=INK)
        svg.rect(600, by, 170 * val / 60.0, 18, fill=color, rx=3)
        svg.text(600 + 170 * val / 60.0 + 8, by + 13, f"{val:.1f} %", size=11, weight=700, fill=color)
    svg.text(468, y + 194, "Curriculum actually acquired: forward 47 % vs reverse 23 % —", size=11,
             fill=INK)
    svg.text(468, y + 210, "a dependency-violating order halves it. McNemar 9 wins vs 1, p = 0.021.",
             size=11, fill=GREEN, weight=700)

    svg.rect(32, y + 244, 836, 42, fill="#fff7ed", stroke=AMBER, rx=8)
    svg.text(48, y + 270, "An apparent 2× teaching speedup reversed once the missing no-teaching "
                          "baseline was added: the effect was the harm done to a mis-targeted control.",
             size=12, fill=INK)
    svg.footer("Source: papers/02-how-you-learned-it/paper.md (abstract, §3); "
               "experiments/2026-07-24_order_process/analysis.txt; 2026-07-23_transfer_probe/")
    svg.write(out / "07-process.svg")


def fig_world_model(out: Path):
    svg = Svg(900, 404, "The world-model substrate: built, integrated, and budget-conditional",
              "L1 predictor → L2 planner → L3 evoker, and what the B5+planner arm does at each budget")
    y = 92

    layers = [
        ("L1 · predictor", BLUE, "built",
         ["the clebran interpreter is a", "perfect L1 oracle",
          "KnnL1 floor: 0 % OOD", "exact-match, 99 % coverage"]),
        ("L2 · simulator", TEAL, "built",
         ["multi-pair, lookahead,", "loop-avoiding planner",
          "35.9 % one-step improve", "over identity on traces"]),
        ("L3 · evoker", PURPLE, "open — bet #7",
         ["refine the model when", "reality contradicts it,", "then re-plan under the",
          "inferred context c_t"]),
    ]
    for i, (name, color, status, lines) in enumerate(layers):
        x = 32 + i * 212
        svg.rect(x, y, 196, 176, fill=PANEL, stroke=color, rx=10, sw=1.6)
        svg.text(x + 16, y + 28, name, size=14, weight=700, fill=color)
        svg.chip(x + 16, y + 40, status, color)
        for j, line in enumerate(lines):
            svg.text(x + 16, y + 84 + j * 17, line, size=11, fill=INK)
        if i < 2:
            svg.arrow(x + 200, y + 88, x + 208, y + 88, color=FAINT, width=2)

    svg.rect(668, y, 200, 176, fill="#f8fafc", stroke=GRID, rx=10)
    svg.text(684, y + 28, "trace dataset", size=13, weight=700)
    for j, line in enumerate([
        "16,149 (state, action,",
        "next_state) rows",
        "1,302 demo pairs",
        "from the 400 Hodel",
        "reference solvers",
        "6.3 MB, committed",
    ]):
        svg.text(684, y + 56 + j * 18, line, size=11, fill=SLATE)

    svg.rect(32, y + 190, 836, 84, fill="#eff6ff", stroke=BLUE, rx=8)
    svg.text(48, y + 214, "B5+planner (planner-seeded individual in every task's initial "
                          "population):", size=12, weight=700, fill=BLUE)
    svg.text(48, y + 236, "500K–1M (3 seeds): 10.00 vs 9.67 mean solves, +1 unique task — the only "
                          "positive comparison, scoped to a starved GP.", size=12, fill=INK)
    svg.text(48, y + 256, "4M (20 seeds): 12.45 ± 1.15 vs 12.35 ± 0.99, delta −0.10, t = 0.26 — a "
                          "clean null at scale.", size=12, fill=INK)
    svg.footer("Source: papers/03-world-modeling/paper.md; data/traces.jsonl; "
               "experiments/2026-10-07_a1_l1_proposer/, 2026-10-12_a3_l1_rollout_planner/")
    svg.write(out / "08-world-model.svg")


def fig_discovery_menu(out: Path):
    svg = Svg(900, 454, "The discovery menu: six pre-registered attacks, six nulls",
              "1M candidate-evaluations × 5 seeds each, matched on every other axis "
              "(stage-1 subset, 69-primitive pool)")
    y = 96
    rows = [
        ("#1", "failure-mode dreaming", "practice pool", "−1.60 (p = 0.007)", RED, "NULL"),
        ("#2", "heterogeneous fitness", "fitness signal", "−0.80", RED, "NULL"),
        ("#3", "task-subset specialization", "task pool", "0 test-exact on hard15", RED, "NULL"),
        ("#4", "novelty search", "objective", "2.00 vs 10.20 (degenerate)", RED, "NULL"),
        ("#5", "learned L1 as proposer", "new dimension", "−0.40 / −0.20", RED, "NULL"),
        ("#6", "operator self-modification", "new dimension", "+0.20 (within noise)", RED, "NULL"),
        ("#7", "L3 evoker", "world-model capstone", "not yet run", PURPLE, "OPEN"),
    ]
    svg.text(48, y - 8, "#", size=11, fill=MUTED)
    svg.text(88, y - 8, "mechanism", size=11, fill=MUTED)
    svg.text(330, y - 8, "axis varied", size=11, fill=MUTED)
    svg.text(500, y - 8, "result vs B5", size=11, fill=MUTED)
    svg.text(760, y - 8, "verdict", size=11, fill=MUTED)

    for i, (num, mech, axis, result, color, verdict) in enumerate(rows):
        ry = y + i * 36
        svg.rect(32, ry, 836, 30, fill=PANEL if i % 2 == 0 else "#ffffff",
                 stroke=GRID, rx=6)
        svg.text(48, ry + 20, num, size=12, weight=700, fill=color)
        svg.text(88, ry + 20, mech, size=12, fill=INK)
        svg.text(330, ry + 20, axis, size=11, fill=SLATE)
        svg.text(500, ry + 20, result, size=11, fill=INK)
        svg.chip(760, ry + 5, verdict, color)

    svg.rect(32, y + 262, 836, 62, fill="#fef2f2", stroke=RED, rx=8)
    svg.text(48, y + 286, "0-for-6 of 7: no mechanism inside the current DSL / interpreter / fitness "
                          "expands B5's reach at 1M, whichever axis you vary.", size=12,
             weight=700, fill=RED)
    svg.text(48, y + 306, "Adding a new dimension the lineage can search (a learned L1, a "
                          "self-modifying operator pool) does not help either.", size=12, fill=INK)
    svg.footer("Source: papers/04-discovery-bottleneck/paper.md; STATUS.md §F; "
               "experiments/2026-08-31_*, 2026-09-22_*, 2026-09-24_*, 2026-10-07_*, 2026-10-12_*, "
               "2026-10-14_*")
    svg.write(out / "09-discovery-menu.svg")


def fig_open_world(out: Path):
    svg = Svg(900, 452, "Open-world adaptation: the agent notices the world changed, and repairs its model",
              "Injection class 1 — primitive semantics permuted mid-run · 1M evals × 5 seeds, "
              "paired to the evaluation")
    y = 96

    # left: claimed vs verified
    svg.rect(32, y, 430, 244, fill=PANEL, stroke=GRID, rx=10)
    svg.text(48, y + 26, "Claimed vs verified solves / 30", size=13, weight=700)
    svg.text(48, y + 44, "the incumbent never notices its programs stopped working", size=10, fill=MUTED)
    arms = [("B5 incumbent", 10.20, 6.60), ("B5DET re-learn", 10.00, 6.40),
            ("B5R repair", 10.40, 10.40), ("B5C context", 10.40, 10.20),
            ("B5NULL control", 10.40, 10.40)]
    for j, (label, claimed, verified) in enumerate(arms):
        by = y + 62 + j * 32
        svg.text(48, by + 13, label, size=11, fill=INK)
        svg.rect(190, by, 150 * claimed / 11.0, 9, fill=FAINT, rx=2)
        svg.rect(190, by + 11, 150 * verified / 11.0, 9, fill=BLUE, rx=2)
        svg.text(190 + 150 * claimed / 11.0 + 6, by + 8, f"{claimed:.2f}", size=9, fill=MUTED)
        svg.text(190 + 150 * verified / 11.0 + 6, by + 20, f"{verified:.2f}", size=9,
                 fill=BLUE, weight=700)
    svg.text(48, y + 232, "grey = claimed · blue = verified by re-running the stored program",
             size=10, fill=MUTED)

    # right: evals to recover (log scale)
    svg.rect(482, y, 386, 244, fill=PANEL, stroke=GRID, rx=10)
    svg.text(498, y + 26, "Evaluations to recover (log scale)", size=13, weight=700)
    svg.text(498, y + 44, "lower is better — 20 of 49 verified tasks broke in every run", size=10,
             fill=MUTED)
    bars = [("B5R local repair", 315, GREEN, "315 ± 125"),
            ("B5C joint context", 667, TEAL, "667 ± 181"),
            ("cold re-learning", 427966, RED, "≥ 427,966 (censored)"),
            ("do nothing", 428043, RED, "≥ 428,043 (censored)")]
    lo, hi = 100.0, 1_000_000.0
    for j, (label, val, color, text) in enumerate(bars):
        by = y + 66 + j * 36
        svg.text(498, by + 13, label, size=11, fill=INK)
        frac = (math.log10(val) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
        svg.rect(630, by, max(3.0, 110 * frac), 16, fill=color, rx=3)
        svg.text(630 + max(3.0, 110 * frac) + 8, by + 12, text, size=10, fill=color, weight=700)
    svg.text(498, y + 232, "≥ 1,358× cheaper than re-learning (pre-registered threshold: 5×)",
             size=10, fill=MUTED)

    svg.rect(32, y + 258, 836, 62, fill="#f5f3ff", stroke=PURPLE, rx=8)
    svg.text(48, y + 282, "The global-context arm closes null with a mechanism, not by exhaustion: "
                          "it costs 2.12× more (paired −352 evals, p < 0.001)…", size=12,
             weight=700, fill=PURPLE)
    svg.text(48, y + 302, "…yet the relabeling it inferred is exactly right in 16 of 16 entries. "
                          "The context variable is identifiable; here its price is not worth paying.",
             size=12, fill=INK)
    svg.footer("Source: FINDINGS.md (class 1, 2026-12-08); papers/05-open-world/paper.md; "
               "experiments/2026-12-08_owl_class1_1m/")
    svg.write(out / "10-open-world.svg")


def fig_timeline(out: Path):
    svg = Svg(900, 430, "Five papers, one rig: how the work unfolded",
              "July → December 2026 — each paper is a self-contained directory with its own "
              "REPRODUCE.md and frozen data")
    y = 118
    x0, x1 = 70, 830
    svg.line(x0, y, x1, y, stroke=FAINT, width=2)

    months = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for i, m in enumerate(months):
        mx = x0 + (x1 - x0) * i / (len(months) - 1)
        svg.line(mx, y - 5, mx, y + 5, stroke=FAINT, width=2)
        svg.text(mx, y - 12, m + " 2026", size=10, fill=MUTED, anchor="middle")

    events = [
        (0.02, BLUE, "Paper 1", "frontier sweep, B5 wins", "falsification"),
        (0.17, TEAL, "Paper 2", "transfer probe, order effect", "reorientation"),
        (0.33, PURPLE, "Paper 3", "cost axis, dreaming, planner", "first integration"),
        (0.50, RED, "Paper 4", "menu #1–#6 all null", "discovery bottleneck"),
        (0.68, AMBER, "eval split", "B5 on all 400 held-out tasks", "generalisation pilot"),
        (0.95, GREEN, "Paper 5", "open-world class 1 + 2", "adaptation by inference"),
    ]
    for i, (frac, color, title, detail, tag) in enumerate(events):
        ex = x0 + (x1 - x0) * frac
        ty = y + 48 if i % 2 == 0 else y + 128
        svg.line(ex, y, ex, ty - 14, stroke=color, width=1.2, dash="3 3")
        svg.circle(ex, y, 5, fill=color)
        svg.text(ex, ty, title, size=12, weight=700, fill=color, anchor="middle")
        svg.text(ex, ty + 16, detail, size=10, fill=INK, anchor="middle")
        svg.text(ex, ty + 30, tag, size=10, fill=MUTED, anchor="middle")

    svg.rect(32, 320, 836, 60, fill=PANEL, stroke=GRID, rx=8)
    svg.text(48, 342, "26 frozen experiment directories · 6 papers, each with a PDF · 149 tests · "
                      "every paper number traceable through its REPRODUCE.md to an experiments/ folder.",
             size=12, fill=INK)
    svg.text(48, 362, "The subset each run used is auditable: every start record logs its pool "
                      "size (69 = stage-1, 68 = frontier).", size=11, fill=MUTED)
    svg.footer("Source: experiments/ directory index (STATUS.md §K); papers/README.md")
    svg.write(out / "11-timeline.svg")


FIGURES = [
    fig_hero, fig_pipeline, fig_rig, fig_arm_ranking, fig_cost_axis, fig_library,
    fig_process, fig_world_model, fig_discovery_menu, fig_open_world, fig_timeline,
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="output directory (default: docs/figures)")
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for fn in FIGURES:
        fn(out)
        print(f"wrote {fn.__name__.replace('fig_', '')}.svg")
    print(f"{len(FIGURES)} figures in {out}")
    return 0


if __name__ == "__main__":
    def _main():
        sys.exit(main())
    raise SystemExit(run_with_log("make_readme_figures", _main))
