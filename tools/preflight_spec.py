#!/usr/bin/env python3
"""Spec preflight checker — catches CI gate findings before push.

Mirrors spec-evaluator's HYGIENE-PLACEHOLDER and REF-AMBIGUOUS regex but
WITHOUT the self-audit exemption (stricter than CI) to guarantee zero
new errors after push.

Known false-positive source: spec-evaluator's TBD regex (IGNORECASE, no
\\b) matches the substring "tBd" inside function names like GetBdImage.
This checker reports every match so you can rewrite around it.

Usage:
    python3 tools/preflight_spec.py <spec.md> [design.md ...]
    python3 tools/preflight_spec.py --changed
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HYGIENE_RE = re.compile(r"TODO|TBD|待定|待补充", re.IGNORECASE)
BARE_REF_RE = re.compile(r"(?<![/\w])([a-z_]+\.(?:h|cpp|ts|ets))(:\d+(?:-\d+)?)")


def check(path: str) -> list[str]:
    findings: list[str] = []
    p = Path(path)
    if not p.is_file():
        return [f"{path}: file not found"]
    in_mermaid = False
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```mermaid"):
            in_mermaid = True
            continue
        if in_mermaid and stripped == "```":
            in_mermaid = False
            continue
        if in_mermaid:
            continue
        m = HYGIENE_RE.search(line)
        if m:
            findings.append(
                f"{path}:{i}: HYGIENE-PLACEHOLDER match '{m.group()}' "
                f"(check for substring false positives like GetBdImage -> tBd)"
            )
        for ref in BARE_REF_RE.finditer(line):
            findings.append(
                f"{path}:{i}: REF-AMBIGUOUS bare reference '{ref.group(0)}' "
                f"— use full path like frameworks/.../{ref.group(1)}"
            )
    return findings


def changed_files() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", "--cached", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
    )
    return [
        f
        for f in result.stdout.strip().splitlines()
        if f.endswith(".md") and ("Feat-" in f or "design.md" in f)
    ]


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 tools/preflight_spec.py <spec.md> [design.md ...]")
        print("       python3 tools/preflight_spec.py --changed")
        return 2
    if args == ["--changed"]:
        paths = changed_files()
        if not paths:
            print("No changed spec/design files found.")
            return 0
        print(f"Scanning {len(paths)} changed file(s)...")
    else:
        paths = args
    all_findings: list[str] = []
    for p in paths:
        all_findings.extend(check(p))
    if all_findings:
        print(f"WARNING: {len(all_findings)} preflight finding(s) — fix before push:")
        for f in all_findings:
            print(f"  {f}")
        return 1
    print(f"preflight clean ({len(paths)} file(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
