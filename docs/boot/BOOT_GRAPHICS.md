# Boot graphics: UEFI splash and Windows boot logo

## Scope

The project will investigate two separate visual stages:

1. **UEFI splash** — the image shown by the Dandelion EDK2 firmware before it starts Windows Boot Manager.
2. **Windows boot logo** — the image or animation shown later by the Windows Boot Environment.

The early MediaTek/LK vendor logo is outside this task.

A single artwork master may be used for both stages, but each stage has a different owner, format and lifecycle. A UEFI image does not automatically replace Windows-owned boot graphics.

## Stage A — UEFI splash

### Intended implementation

Use the EDK2 boot-logo path rather than drawing directly from arbitrary application code:

- Keep the artwork source in the repository's asset area.
- Convert a firmware copy to an uncompressed BMP format supported by the selected EDK2 image decoder.
- Display it through the Graphics Output Protocol (GOP) after a usable framebuffer is available.
- Use the EDK2 BootLogoLib / platform BDS boot-logo integration where supported by the selected EDK2 revision.
- Keep a text/serial fallback. The splash must not be a prerequisite for firmware progress or recovery diagnostics.
- Clear or transition the image before handing off to Windows Boot Manager, following the platform's chosen boot policy.

### Platform dependencies

This stage cannot be considered implemented until the platform has a working GOP implementation and the display pipeline is initialized. The target panel, display controller, clocks, power sequencing and framebuffer details remain unresolved. The reference MT6765 port's framebuffer implementation is not assumed to work on dandelion.

### Asset requirements

- Keep a high-quality PNG master for documentation and future edits.
- Produce a separate BMP for firmware use; do not make firmware depend on PNG decoding unless that decoder is explicitly included and validated.
- Generate resolution-specific assets only after the actual GOP mode and panel orientation are established.
- Preserve aspect ratio and use letterboxing rather than stretching.
- Do not hard-code a 720x1600 mode based only on product specifications; the active GOP mode must be measured.

## Stage B — Windows boot logo

Windows Boot Manager and the Windows Boot Environment own this later stage. EDK2 cannot simply keep drawing over the screen after it transfers control.

### First investigation: BGRT

The ACPI Boot Graphics Resource Table (BGRT) is a firmware-to-OS description of a boot image already displayed by firmware. It includes image location and presentation metadata. It is not a general Windows theme or logo-replacement API and does not guarantee that every Windows boot screen will display arbitrary firmware artwork.

The project should first determine whether the target Windows build consumes a valid BGRT and how it behaves when the firmware splash is handed off. Any BGRT implementation must publish a valid ACPI table and image buffer with correct lifetime, dimensions, pixel format and checksum.

### Native Windows graphics

Replacing Windows-owned boot resources is a separate, build-specific investigation. Do not patch Windows system binaries, boot resources or signed components as an assumed solution. Do not claim the Windows logo is replaceable until a documented, repeatable and supported mechanism is demonstrated on the exact ARM64 Windows build.

### Acceptance criteria

- Record which screen is produced by firmware and which by Windows.
- Confirm the actual Windows build and boot environment.
- Demonstrate BGRT discovery and validate its image metadata.
- Record whether Windows displays the firmware image, its own logo, or a transition between them.
- Keep any unsupported native-logo replacement explicitly marked as unresolved.

## Implementation order

1. Establish the EDK2 build and module integration baseline.
2. Establish the target GOP/display path; no splash code can be hardware-validated before this.
3. Add a minimal UEFI splash integration with a serial/text fallback.
4. Add and validate BGRT only after the image buffer and ACPI table lifecycle are defined.
5. Observe Windows boot behavior on the exact ARM64 build before deciding whether further Windows-side work is possible.

## Current status

**Research / planned.** No UEFI splash, GOP driver, BGRT producer or Windows boot-logo replacement is currently implemented or hardware-verified. The generated project artwork is a design master, not yet a firmware-ready asset.
