#!/usr/bin/env python3
"""Extract the embedded Linux IKCONFIG from a legacy Android boot image.

Read-only: this tool reads the boot image and kernel bytes, optionally writes
only the extracted text configuration to a separate caller-selected path, and
never modifies the input image or any device partition.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from tools.arm64_efi_audit import ImageAuditError, extract_kernel_image

IKCONFIG_START = b"IKCFG_ST"
IKCONFIG_END = b"IKCFG_ED"

SUMMARY_OPTIONS = (
    "CONFIG_ARM64", "CONFIG_MACH_MT6765", "CONFIG_MTK_PLATFORM",
    "CONFIG_ARCH_MTK_PROJECT", "CONFIG_EFI_STUB", "CONFIG_EFI",
    "CONFIG_EFI_ARMSTUB", "CONFIG_EFI_ARMSTUB_DTB_LOADER",
    "CONFIG_EFI_PARAMS_FROM_FDT", "CONFIG_EFI_RUNTIME_WRAPPERS",
    "CONFIG_EFI_VARS", "CONFIG_ARM_PSCI_FW", "CONFIG_CMDLINE_FROM_BOOTLOADER",
    "CONFIG_SERIAL_EARLYCON", "CONFIG_SERIAL_8250",
    "CONFIG_SERIAL_8250_CONSOLE", "CONFIG_SERIAL_8250_MT6577",
    "CONFIG_USB_MTK_HDRC", "CONFIG_MTK_MUSB_QMU_SUPPORT", "CONFIG_USB_MTK_OTG",
    "CONFIG_MMC_MTK_PRO", "CONFIG_MTK_EMMC_SUPPORT", "CONFIG_MTK_LCM",
    "CONFIG_MTK_FB", "CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT",
    "CONFIG_LCM_WIDTH", "CONFIG_LCM_HEIGHT", "CONFIG_TOUCHSCREEN_MTK",
    "CONFIG_TOUCHSCREEN_HIMAX_IC_HX83102", "CONFIG_TOUCHSCREEN_CHIPONE",
    "CONFIG_TOUCHSCREEN_FTS", "CONFIG_TOUCHSCREEN_NT36XXX_HOSTDL_SPI",
    "CONFIG_COMMON_CLK_MT6765", "CONFIG_MFD_MT6370_PMU",
    "CONFIG_MT6370_PMU_CHARGER", "CONFIG_OF_OVERLAY", "CONFIG_OF_RESERVED_MEM",
)


class KernelConfigError(ValueError):
    """Raised when no valid embedded IKCONFIG is present."""


def extract_ikconfig(kernel: bytes) -> bytes:
    marker = kernel.find(IKCONFIG_START)
    if marker < 0:
        raise KernelConfigError("IKCFG_ST marker is missing")
    if kernel.find(IKCONFIG_START, marker + len(IKCONFIG_START)) >= 0:
        raise KernelConfigError("multiple IKCFG_ST markers were found")
    start = marker + len(IKCONFIG_START)
    end = kernel.find(IKCONFIG_END, start)
    if end < 0:
        raise KernelConfigError("IKCFG_ED marker is missing")
    compressed = kernel[start:end]
    try:
        config = gzip.decompress(compressed)
    except (OSError, EOFError) as exc:
        raise KernelConfigError(f"embedded IKCONFIG gzip stream is invalid: {exc}") from exc
    if not config.startswith(b"#") or b"CONFIG_" not in config:
        raise KernelConfigError("decompressed IKCONFIG does not resemble a Linux .config")
    return config


def parse_config(config: bytes) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in config.decode("utf-8", errors="replace").splitlines():
        if raw_line.startswith("CONFIG_") and "=" in raw_line:
            name, value = raw_line.split("=", 1)
            parsed[name] = value
        elif raw_line.startswith("# CONFIG_") and raw_line.endswith(" is not set"):
            parsed[raw_line[2:-11]] = "n"
    return parsed


def inspect_boot_config(boot: bytes) -> tuple[dict[str, Any], bytes]:
    try:
        kernel, source = extract_kernel_image(boot)
    except ImageAuditError as exc:
        raise KernelConfigError(str(exc)) from exc
    config = extract_ikconfig(kernel)
    parsed = parse_config(config)
    selected = {name: parsed[name] for name in SUMMARY_OPTIONS if name in parsed}
    enabled = sum(1 for value in parsed.values() if value not in ("n", "0", '""'))
    report = {
        "format": "Linux embedded IKCONFIG",
        "kernel_source": source,
        "config_size": len(config),
        "config_sha256": hashlib.sha256(config).hexdigest(),
        "config_option_count": len(parsed),
        "non_disabled_option_count": enabled,
        "selected_options": selected,
        "notes": [
            "The configuration is extracted from the supplied kernel binary, not inferred from a related source tree.",
            "An enabled EFI stub means the Linux Image can expose an EFI application entry; it does not prove that the phone firmware implements UEFI.",
            "Enabled Linux drivers and panel alternatives do not identify which hardware variant is fitted or provide Windows drivers.",
        ],
    }
    return report, config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_image", type=Path, help="legacy Android boot.img containing a Linux kernel")
    parser.add_argument("--extract-config", type=Path, help="write extracted .config to a separate file")
    parser.add_argument("-o", "--output", type=Path, help="write JSON report")
    args = parser.parse_args(argv)
    try:
        report, config = inspect_boot_config(args.boot_image.read_bytes())
    except (OSError, KernelConfigError) as exc:
        print(f"kernel_config_extract: error: {exc}", file=sys.stderr)
        return 2
    if args.extract_config:
        args.extract_config.write_bytes(config)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
