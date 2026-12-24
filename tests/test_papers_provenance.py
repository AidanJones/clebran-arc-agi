"""The papers must not mislabel a substrate or a finished experiment.

Two classes of drift bit this repo and neither was caught by the test suite,
because nothing pinned the *prose*:

* **Substrate labels.** Paper 4's six attacks ran on *stage-1* (69-primitive
  pool) while its abstract, §4 and ``REPRODUCE.md`` said "frontier" (68). The
  2026-12-09 audit relabelled the papers but missed paper 4's ``REPRODUCE.md``
  entirely — so its reproduction commands would have run the *wrong* pool.
  See ``STATUS.md`` §M, item 2.
* **Status lines.** The eval-split sweep was described as "in flight" in five
  documents for two months after it finished, and the combined paper's
  ``meta.json`` still said the discovery menu was "0-for-4" (it closed
  0-for-6 of 7 on 2026-10-16). See ``STATUS.md`` §V.

These tests are deliberately blunt: they pin a list of phrases that must never
come back, plus the structural invariants that make drift visible without
mtime archaeology (``meta.json`` carries a ``revised`` stamp, and every PDF is
newer than the markdown it is built from).

They touch no logs and run no experiments.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PAPERS = REPO / "papers"
PAPER_DIRS = sorted(d for d in PAPERS.iterdir()
                    if d.is_dir() and (d / "paper.md").exists() and (d / "meta.json").exists())


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _paper_texts() -> list[tuple[str, str]]:
    """(label, text) for every paper body, its REPRODUCE.md, and the tree's index."""
    out: list[tuple[str, str]] = [("papers/README.md", _read(PAPERS / "README.md"))]
    for d in PAPER_DIRS:
        out.append((f"{d.name}/paper.md", _read(d / "paper.md")))
        repro = d / "REPRODUCE.md"
        if repro.exists():
            out.append((f"{d.name}/REPRODUCE.md", _read(repro)))
    return out


def _current_docs() -> list[tuple[str, str]]:
    """(label, text) for the always-current artifacts named in papers/README.md."""
    out: list[tuple[str, str]] = []
    for name in ("README.md", "FINDINGS.md", "STATUS.md", "roadmap.md"):
        path = REPO / name
        if path.exists():
            out.append((name, _read(path)))
    return out


# --------------------------------------------------------------------------
# Substrate labels: stage-1 runs must never be called "frontier"
# --------------------------------------------------------------------------

# Each entry is (label, regex, why). The regex is matched against every paper
# body and REPRODUCE.md.
BAD_SUBSTRATE_LABELS: list[tuple[str, str, str]] = [
    ("paper4-abstract",
     r"DSL, interpreter, or fitness on this frontier will expand",
     "paper 4's attacks ran on stage-1, not frontier (STATUS.md §M item 2)"),
    ("paper4-saturation",
     r"saturation point on this frontier at 1M",
     "paper 4's attacks ran on stage-1, not frontier (STATUS.md §M item 2)"),
    ("combined-planner-ceiling",
     r"frontier-subset ceiling",
     "paper 3's planner runs were stage-1 (STATUS.md §M item 1)"),
    ("combined-in-flight",
     r"sweep at 13M evaluations per run is in flight",
     "the eval-split sweep finished on 2026-12-22 (STATUS.md §U)"),
    ("paper1-in-flight",
     r"multi-seed B0-vs-B5 sweep is in flight",
     "the eval-split sweep finished on 2026-12-22 (STATUS.md §U)"),
    ("paper2-in-flight",
     r"multi-seed sweep in flight",
     "the eval-split sweep finished on 2026-12-22 (STATUS.md §U)"),
    ("papers-readme-in-flight",
     r"sweep on the eval split is in flight",
     "the eval-split sweep finished on 2026-12-22 (STATUS.md §U)"),
    ("combined-running-background",
     r"currently running in the background \(6 of 30",
     "the 20-seed B5+planner sweep finished and is a null (paper 3 §5)"),
    ("paper3-reproduce-self-contradiction",
     r"not the stage-1 subset \(25 D2 \+ 5 D3, 68 primitives\)",
     "paper 3's REPRODUCE.md should say 'not the *frontier* subset'"),
]


@pytest.mark.parametrize("label,pattern,why", BAD_SUBSTRATE_LABELS,
                         ids=[e[0] for e in BAD_SUBSTRATE_LABELS])
def test_no_paper_reintroduces_a_known_bad_label(label: str, pattern: str, why: str) -> None:
    hits = [name for name, text in _paper_texts() if re.search(pattern, text)]
    assert not hits, f"{label}: {why} — found in {hits}"


def test_paper4_reproduce_commands_do_not_select_the_frontier() -> None:
    """Paper 4's attacks ran on stage-1; ``--subset frontier`` would not
    reproduce them (it runs the 68-primitive pool, not the frozen 69)."""
    text = _read(PAPERS / "04-discovery-bottleneck" / "REPRODUCE.md")
    commands = [ln for ln in text.splitlines()
                if ln.strip().startswith("uv run python -m clebran.arms.run")]
    assert commands, "paper 4's REPRODUCE.md lost its reproduction commands"
    for cmd in commands:
        # hard15 / random15 are their own 15-task subsets; everything else ran
        # on the default stage-1 subset.
        if "--subset hard15" in cmd or "--subset random15" in cmd:
            continue
        assert "--subset frontier" not in cmd, (
            f"paper 4's frozen attacks were stage-1; this command would run the "
            f"frontier pool instead: {cmd.strip()}")


def test_the_frontier_subset_is_still_named_as_frontier_in_paper1() -> None:
    """The correction must not over-correct: paper 1's headline *was* frontier."""
    text = _read(PAPERS / "01-communication-cost" / "paper.md")
    assert "30-task frontier subset" in text
    assert "## 3.3 The frontier ranking and the central-library control" in text


# --------------------------------------------------------------------------
# Status lines: finished work must not be described as running
# --------------------------------------------------------------------------

def test_papers_do_not_describe_the_eval_split_sweep_as_running() -> None:
    stale = re.compile(
        r"(eval[- ]split[^.]*\bsweep\b[^.]*\b(is|was)\s+in\s+flight)"
        r"|(\bmulti-seed sweep in flight\b)"
        r"|(\bsweep at 13M evaluations per run is in flight\b)",
        re.IGNORECASE,
    )
    for name, text in _paper_texts():
        m = stale.search(text)
        assert not m, f"{name} still describes the finished sweep as in flight: {m.group(0)!r}"


def test_the_discovery_menu_tally_is_not_stale() -> None:
    """The menu closed 0-for-6 of 7 on 2026-10-16; '0-for-4' was the tally
    on 2026-09-24."""
    meta = json.loads(_read(PAPERS / "00-combined" / "meta.json"))
    assert "0-for-4" not in meta["subtitle"], meta["subtitle"]
    assert "0-for-6 of 7" in meta["subtitle"], meta["subtitle"]


def test_the_combined_paper_points_at_the_focused_papers_that_exist() -> None:
    """There are five focused papers; the combined paper summarises three and
    must not imply there are only four."""
    meta = json.loads(_read(PAPERS / "00-combined" / "meta.json"))
    assert "four focused papers" not in meta["footnote"]
    for slug in ("01-communication-cost", "02-how-you-learned-it",
                 "03-world-modeling", "04-discovery-bottleneck",
                 "05-open-world"):
        assert (PAPERS / slug).is_dir()


# --------------------------------------------------------------------------
# Drift is visible without mtime archaeology
# --------------------------------------------------------------------------

def test_every_paper_meta_carries_a_revised_stamp() -> None:
    for d in PAPER_DIRS:
        meta = json.loads(_read(d / "meta.json"))
        assert meta.get("revised"), f"{d.name}/meta.json has no 'revised' stamp"


def test_every_paper_pdf_is_newer_than_its_markdown() -> None:
    """``build_pdf.py`` embeds no build timestamp, so freshness could only be
    judged by mtime. The 'Revised' stamp on the title page now carries it,
    but the file itself must still be current."""
    for d in PAPER_DIRS:
        pdf = d / "paper.pdf"
        assert pdf.exists(), f"{d.name}/paper.pdf is missing — rebuild it"
        md_mtime = (d / "paper.md").stat().st_mtime
        assert pdf.stat().st_mtime >= md_mtime, (
            f"{d.name}/paper.pdf is older than paper.md — rebuild it "
            f"(uv run python papers/build_pdf.py {d.name})")


def test_the_revised_stamp_is_printed_on_the_title_page() -> None:
    builder = _read(PAPERS / "build_pdf.py")
    assert "meta['revised']" in builder
    assert "Revised " in builder


# --------------------------------------------------------------------------
# The completed results are actually cited
# --------------------------------------------------------------------------

def test_the_papers_cite_the_completed_sweep_and_the_stage1_replication() -> None:
    paper1 = _read(PAPERS / "01-communication-cost" / "paper.md")
    assert "2026-12-22_eval_split_sweep" in paper1
    assert "2026-12-13_b3_stage1_replication" in paper1
    assert "substrate-bound" in paper1

    combined = _read(PAPERS / "00-combined" / "paper.md")
    assert "## 5.6 Postscript" in combined
    assert "2026-12-22_eval_split_sweep" in combined
    assert "2026-12-13_b3_stage1_replication" in combined


def test_the_frozen_b3_analysis_is_committed() -> None:
    """The §B3 numbers had no frozen artefact — the weakest link in the chain."""
    analysis = REPO / "experiments" / "2026-12-13_b3_stage1_replication" / "analysis.txt"
    assert analysis.exists(), "the B3 analysis.txt is not frozen"
    text = _read(analysis)
    assert "B5-B6 = +1.60" in text
    assert "B5-B0 = +0.00" in text


# --------------------------------------------------------------------------
# The always-current documents carry the same scoping
# --------------------------------------------------------------------------

def test_the_current_docs_do_not_describe_finished_work_as_running() -> None:
    stale = re.compile(
        r"(eval[- ]split[^.]*\bsweep\b[^.]*\b(is|was)\s+in\s+flight)"
        r"|(\bmulti-seed sweep in flight\b)"
        r"|(\bcurrently running in the background\b)",
        re.IGNORECASE,
    )
    for name, text in _current_docs():
        m = stale.search(text)
        assert not m, f"{name} still describes finished work as running: {m.group(0)!r}"


def _section(text: str, heading: str) -> str:
    """The text of one '## X.' section, up to the next '## ' heading."""
    start = text.index(heading)
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt]


def test_status_records_the_b3_verdict_where_it_belongs() -> None:
    """STATUS §N is the section for the stage-1 replication; §V records the
    audit. Both must exist, and §N must state the result."""
    status = _read(REPO / "STATUS.md")
    assert "## N." in status
    assert "## V." in status
    section_n = _section(status, "## N.")
    assert "B5 − B0" in section_n
    assert "+0.00" in section_n
    assert "p = 1.000" in section_n
    assert "B5 − B6" in section_n
    assert "+1.60" in section_n
    assert "p = 0.000" in section_n
    # and the section must not still call the replication "queued"
    assert "B3 is built and queued" not in section_n
