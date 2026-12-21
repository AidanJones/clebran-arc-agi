"""Check that every local markdown link in the repository resolves.

The repo's house rule is that every cross-reference is a real path. This
walks the markdown files, extracts ``[label](target)`` pairs, skips URLs and
anchors, and reports the ones that do not resolve.

Code is not prose: fenced blocks and inline code spans are stripped before
scanning, so a program listing such as ``['abstr', 'b5-s3_a3'](I)`` or a
documented example like ``[§N](../05-results.md)`` is not mistaken for a
link.

Usage::

    uv run python scripts/check_links.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from _run_log import run_with_log

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP = re.compile(r"^(https?:|mailto:|#)")
FENCE = re.compile(r"^\s*(?:```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")


def strip_code(text: str) -> str:
    """Blank out fenced code blocks and inline code spans, line count intact."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else INLINE_CODE.sub(" ", line))
    return "\n".join(out)


def main() -> int:
    bad: list[str] = []
    checked = 0
    for md in sorted(ROOT.rglob("*.md")):
        if ".venv" in md.parts or ".git" in md.parts:
            continue
        text = strip_code(md.read_text(encoding="utf-8"))
        for target in LINK.findall(text):
            target = target.strip()
            if SKIP.match(target):
                continue
            checked += 1
            path = target.split("#", 1)[0]
            if not path:
                continue
            resolved = (md.parent / path).resolve()
            if not resolved.exists():
                bad.append(f"{md.relative_to(ROOT)} -> {target}")
    print(f"checked {checked} local links")
    if bad:
        print(f"BROKEN ({len(bad)}):")
        for b in bad:
            print(f"  {b}")
        return 1
    print("all local links resolve")
    return 0


if __name__ == "__main__":
    def _main():
        sys.exit(main())
    raise SystemExit(run_with_log("check_links", _main))
