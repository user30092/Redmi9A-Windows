#!/usr/bin/env python3
"""Static compatibility audit for the external MT6765 MSDC0 DXE reference.

This tool does not compile, load, or execute the driver. It reports source-level
assumptions that must be resolved before a Dandelion port is considered.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable


RULES = (
    ("MSDC0_BASE", "high", "The controller MMIO base is compiled into the C source; Dandelion must obtain it from verified platform configuration."),
    ("FAKE_R1", "critical", "The driver synthesizes an R1 response for deferred data commands or suppressed CMD12. This is a protocol workaround, not a hardware response."),
    ("DEFERRED_DATA_COMMAND", "high", "SendCommand records data commands and returns before issuing them; correctness depends on the later ReadBlockData/WriteBlockData callback sequence."),
    ("DMA_32BIT_DESCRIPTORS", "high", "DMA descriptors and controller address registers use 32-bit addresses. A Dandelion port must prove every descriptor and buffer is addressable by this DMA engine."),
    ("LENGTH_TRUNCATION", "high", "The transfer length is narrowed to UINT32 without a visible upper-bound check; oversized requests may be truncated."),
    ("LBA_TRUNCATION", "high", "The 64-bit EFI_LBA is narrowed to a 32-bit command argument without an explicit range check."),
    ("FIXED_CLOCK_ASSUMPTION", "medium", "The MSDC source clock is a fixed compile-time assumption and must be checked against the target clock tree."),
    ("CARD_PRESENCE_ASSUMPTION", "medium", "Card-present and writable status are unconditional constants rather than detected properties."),
)


def _line_of(source: str, pattern: str) -> int | None:
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        return None
    return source.count("\n", 0, match.start()) + 1


def audit_source(source: str) -> dict:
    """Return deterministic findings with source line references."""
    checks: list[dict] = []

    def add(rule: str, pattern: str, detected: bool, evidence: str) -> None:
        severity = next(item[1] for item in RULES if item[0] == rule)
        explanation = next(item[2] for item in RULES if item[0] == rule)
        line = _line_of(source, pattern) if detected else None
        checks.append({
            "id": rule,
            "severity": severity,
            "detected": bool(detected),
            "line": line,
            "evidence": evidence if detected else None,
            "assessment": explanation,
        })

    add(
        "MSDC0_BASE",
        r"^[ \t]*#define\s+MSDC0_BASE\s+0x[0-9A-Fa-f]+",
        bool(re.search(r"^[ \t]*#define\s+MSDC0_BASE\s+0x[0-9A-Fa-f]+", source, re.MULTILINE)),
        "MSDC0_BASE is a numeric macro",
    )
    add(
        "FAKE_R1",
        r"MSDC_FAKE_R1_READY",
        "MSDC_FAKE_R1_READY" in source and "mCachedResp[0]" in source,
        "synthetic READY_FOR_DATA / TRAN state response",
    )
    add(
        "DEFERRED_DATA_COMMAND",
        r"mPendingValid\s*=\s*TRUE",
        bool(re.search(r"mPendingValid\s*=\s*TRUE", source)),
        "data command is queued for a later block-data callback",
    )
    add(
        "DMA_32BIT_DESCRIPTORS",
        r"UINT32\s+Ptr\s*;",
        bool(re.search(r"UINT32\s+Ptr\s*;", source)) and "MSDC_DMA_SA_HIGH" in source,
        "descriptor pointer fields are UINT32 and DMA high register is forced to zero",
    )
    add(
        "LENGTH_TRUNCATION",
        r"Remaining\s*=\s*\(UINT32\)\s*\(Length\s*/",
        bool(re.search(r"Remaining\s*=\s*\(UINT32\)\s*\(Length\s*/", source)),
        "UINTN Length is narrowed to UINT32 block count",
    )
    add(
        "LBA_TRUNCATION",
        r"Argument\s*=\s*\(UINT32\)Lba",
        bool(re.search(r"Argument\s*=\s*\(UINT32\)Lba", source)),
        "EFI_LBA is narrowed to a 32-bit MMC command argument",
    )
    add(
        "FIXED_CLOCK_ASSUMPTION",
        r"#define\s+MSDC_SRC_CLK_HZ\s+\d+U",
        bool(re.search(r"#define\s+MSDC_SRC_CLK_HZ\s+\d+U", source)),
        "MSDC source clock is a fixed numeric constant",
    )
    add(
        "CARD_PRESENCE_ASSUMPTION",
        r"MsdcIsCardPresent[\s\S]{0,180}?return\s+TRUE",
        bool(re.search(r"MsdcIsCardPresent[\s\S]{0,180}?return\s+TRUE", source))
        and bool(re.search(r"MsdcIsReadOnly[\s\S]{0,180}?return\s+FALSE", source)),
        "card-present always TRUE and read-only always FALSE",
    )

    detected = [item for item in checks if item["detected"]]
    return {
        "schema": "redmi9a-msdc0-reference-audit-v1",
        "source_bytes": len(source.encode("utf-8")),
        "finding_count": len(detected),
        "findings": checks,
        "port_decision": "REFERENCE_ONLY_BLOCKED",
        "decision_note": (
            "Do not include this driver in a target firmware build until each "
            "detected assumption is independently resolved for Dandelion."
        ),
    }


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="path to Msdc0ProbeDxe.c")
    parser.add_argument("--output", type=Path, help="write JSON report instead of stdout")
    args = parser.parse_args(argv)
    source = args.source.read_text(encoding="utf-8", errors="replace")
    report = audit_source(source)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
