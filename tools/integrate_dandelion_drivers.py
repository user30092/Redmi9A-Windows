#!/usr/bin/env python3
"""Ensure Dandelion GPIO, EINT, clock, GIC-audit and timer-audit drivers are in the active FV."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

REQUIRED = (
    "DandelionPkg/Drivers/MtkGpioDxe/MtkGpioDxe.inf",
    "DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf",
    "DandelionPkg/Drivers/DandelionClockDxe/DandelionClockDxe.inf",
    "DandelionPkg/Drivers/DandelionGicAuditDxe/DandelionGicAuditDxe.inf",
    "DandelionPkg/Drivers/DandelionTimerAuditDxe/DandelionTimerAuditDxe.inf",
)


def integrate(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?mi)^\s*\[FV\.FvMain\]\s*$", text)
    if match is None:
        raise ValueError(f"[FV.FvMain] section not found in {path}")
    next_section = re.search(r"(?mi)^\s*\[", text[match.end():])
    end = match.end() + next_section.start() if next_section else len(text)
    section = text[match.start():end]
    missing = [entry for entry in REQUIRED if not re.search(
        rf"(?mi)^\s*INF\s+{re.escape(entry)}\s*$", section)]
    if not missing:
        return False

    marker = re.search(r"(?mi)^\s*#\s*GPIO\s*$", section)
    if marker:
        insert_at = match.start() + marker.end()
        insertion = "".join(f"\n  INF {entry}" for entry in missing) + "\n"
        updated = text[:insert_at] + insertion + text[insert_at:]
    else:
        # Keep the modules in the main DXE FV, before the next section.
        insertion = "".join(f"  INF {entry}\n" for entry in missing) + "\n"
        updated = text[:end] + insertion + text[end:]

    path.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fdf", required=True, type=Path)
    args = parser.parse_args()
    if not args.fdf.is_file():
        print(f"FDF not found: {args.fdf}", file=sys.stderr)
        return 2
    try:
        changed = integrate(args.fdf)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(("Updated" if changed else "Already contains") +
          f" Dandelion platform DXE modules in {args.fdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
