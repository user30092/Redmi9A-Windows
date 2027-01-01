#!/usr/bin/env python3
"""Integrate Dandelion Setup HII into the pinned EDK2 source tree."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

FORMSET_GUID = "{ 0x8c1f3a72, 0x5d94, 0x4b61, { 0x91, 0x2e, 0x67, 0x65, 0xd0, 0x01, 0x00, 0x01 } }"
GOTO = f"""
    goto
      formsetguid = {FORMSET_GUID},
      formid      = 0x0001,
      question    = 0x0000,
      prompt      = STRING_TOKEN(STR_DANDELION_SETUP_GOTO),
      help        = STRING_TOKEN(STR_DANDELION_SETUP_GOTO_HELP);
"""

STRINGS = """
#string STR_DANDELION_SETUP_GOTO      #language en-US "Dandelion platform setup"
#string STR_DANDELION_SETUP_GOTO_HELP #language en-US "Open read-only Dandelion platform information."
"""


def patch_front_page(vfr: Path, uni: Path) -> None:
    source = vfr.read_text(encoding="utf-8")
    if "STR_DANDELION_SETUP_GOTO" not in source:
        marker = re.search(r"(?m)^\s*label\s+LABEL_FRONTPAGE_INFORMATION\s*;", source)
        if marker is None:
            marker = re.search(r"(?m)^\s*label\s+LABEL_FRANTPAGE_INFORMATION\s*;", source)
        if marker is None:
            raise RuntimeError(f"FrontPage VFR insertion label not found: {vfr}")
        source = source[:marker.start()] + GOTO + source[marker.start():]
        vfr.write_text(source, encoding="utf-8")

    strings = uni.read_text(encoding="utf-8")
    if "STR_DANDELION_SETUP_GOTO" not in strings:
        uni.write_text(strings.rstrip() + "\n" + STRINGS, encoding="utf-8")


def patch_fdf(fdf: Path) -> None:
    source = fdf.read_text(encoding="utf-8")
    module = "INF DandelionPkg/Drivers/DandelionSetupDxe/DandelionSetupDxe.inf"
    if module in source:
        return

    match = re.search(r"(?im)^\s*FV\.FvMain\s*\{", source)
    if match is None:
        match = re.search(r"(?im)^\s*FVMAIN\s*\{", source)
    if match is None:
        raise RuntimeError(f"FV.FvMain block not found: {fdf}")

    depth = 1
    index = match.end()
    while index < len(source) and depth:
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
        index += 1
    if depth != 0:
        raise RuntimeError(f"Unterminated FV.FvMain block: {fdf}")

    close = index - 1
    source = source[:close] + f"\n  {module}\n" + source[close:]
    fdf.write_text(source, encoding="utf-8")


def integrate(root: Path) -> None:
    ui = root / "MdeModulePkg" / "Application" / "UiApp"
    patch_front_page(ui / "FrontPageVfr.Vfr", ui / "FrontPageStrings.uni")
    patch_fdf(root / "MT6765Pkg" / "MT6765Pkg.fdf")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    args = parser.parse_args()
    root = args.edk2.resolve()
    integrate(root)
    print("Integrated Dandelion Setup external FormSet REF and FV module entry.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Setup integration failed: {error}", file=sys.stderr)
        raise SystemExit(2)
