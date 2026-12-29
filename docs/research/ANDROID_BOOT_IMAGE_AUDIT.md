# Android boot image format audit

Research snapshot: 2026-12-29

## Purpose

The dandelion project has a promising but unverified BootShim packaging lead: the public Redmi 9A Android device tree and the Nokia roo EDK2 reference use matching legacy boot-image parameters. Before any dandelion-specific payload is designed, the exact stock image must be inspected rather than relying on a device-tree build configuration.

This document defines the repository's host-side inspection method. It does not describe or authorize flashing.

## Format scope

Android boot image header versions 0, 1 and 2 use the legacy `ANDROID!` image layout. The parser in `tools/bootimg_inspect.py` reads the legacy header fields and calculates page-aligned component offsets.

- Version 0: kernel, ramdisk and optional second-stage component.
- Version 1: adds recovery DTBO metadata.
- Version 2: adds DTB size and load address fields.

Header versions 3 and 4 use a different layout and are deliberately rejected by this initial parser. A future extension must implement those structures separately rather than guessing based on legacy offsets.

## Tool

Run:

```sh
python3 tools/bootimg_inspect.py path/to/boot.img
python3 tools/bootimg_inspect.py path/to/boot.img --output boot-report.json
```

The report includes:

- header version and declared header size;
- page size and board name;
- kernel command line;
- load addresses;
- file offsets and sizes for components that exist;
- trailing bytes and validation errors.

The parser checks component bounds, page-size validity, supported header version and overlapping components. It never writes to the input image.

## Dandelion-specific caution

The public dandelion `BoardConfig.mk` indicates a legacy header-v2 build configuration, but this is not proof that the currently installed MIUI boot image uses the same header version or offsets. The exact target image is still required.

A parsed boot image also does not reveal the final memory map by itself. The bootloader may patch the DTB, reserve memory, choose overlays, or pass runtime state not represented in the stored image. A DTB extracted from the file must therefore be compared with the device's runtime evidence.

The matching Nokia roo and dandelion build parameters are a packaging clue only. They do not prove that the Nokia BootShim, EDK2 platform description, memory map, UART, framebuffer or drivers are compatible with Redmi 9A.

## Evidence required before a boot payload is considered

1. Exact device model and firmware build.
2. Read-only copy of the stock boot image and relevant DTB/DTBO artifacts.
3. Parser report including header version, page size and component bounds.
4. Comparison with the matching vendor device tree and kernel source.
5. Runtime memory and reserved-region evidence.
6. A verified, non-destructive recovery route.

Do not infer a bootable UEFI payload from a successful parser report. The parser validates file structure only; it does not emulate the vendor bootloader or verify execution.
