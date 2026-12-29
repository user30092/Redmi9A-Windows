# Windows 10 ARM64 image sourcing

Research snapshot: 2026-12-29

## Decision

Do not choose or bundle a Windows image yet. The project needs an ARM64 Windows payload, but a public, current, generic Windows 10 ARM64 ISO is not offered through the ordinary Microsoft Windows 10 download page.

Microsoft's standard Windows 10 download page provides the normal PC media flow and states that Windows 10 reached end of support on 2025-10-14. That page is not evidence of a downloadable Windows 10 ARM64 ISO.

Historically, Windows 10 ARM64 images were distributed through OEM and Insider channels. Community UUP tooling can assemble an ISO from Microsoft-hosted update packages when a suitable ARM64 build is still available, but the tool/site is third-party and does not make an obsolete Insider build supported or production-safe. Microsoft Q&A material from the Windows 10 ARM64 Insider era refers to build 21390 as the last Windows 10 ARM64 Dev build; that build is expired and is not a suitable target for a usable daily system.

## Candidate sources and their status

| Source | What it provides | Project decision |
|---|---|---|
| Microsoft Windows 10 download page | Standard Windows 10 PC media | Not ARM64 media; do not use for this target |
| Historical Windows 10 ARM64 Insider/UUP packages | Potentially reconstructable ARM64 ISO for a specific old build | Research-only; expired Insider builds are not a viable deployment target |
| OEM recovery media | Device-specific factory image for a supported OEM device | Not suitable for Redmi 9A; OEM image is not a generic phone image |
| Windows 11 ARM64 | Current ARM64 Windows distribution path | Separate future option; not a substitute for the agreed Windows 10 target without an explicit project decision |

## Required image properties

Before selecting any payload, record:

- exact Windows product, edition and build;
- architecture confirmed as ARM64 / AArch64, not x64 or 32-bit ARM;
- source and download provenance;
- SHA-256 hash of every downloaded source artifact;
- whether the payload is install media (ISO/ESD) or an applied image (WIM/FFU/VHDX);
- licensing and activation assumptions;
- whether the build supports the required UEFI/ACPI or device-tree boot environment.

A Windows ISO is only the operating-system payload. It does not provide the Redmi 9A UEFI, SoC initialization, ACPI tables, storage driver, display driver, touch driver, or other platform support.

## Practical project policy

1. Do not download random prebuilt Windows images from file-sharing sites.
2. Do not put a copyrighted Windows ISO/ESD/WIM in this public GitHub repository.
3. Keep image acquisition separate from firmware development.
4. Prefer Microsoft-origin files and verify hashes; treat third-party UUP tooling only as a packaging mechanism, not as the publisher.
5. Do not attempt installation on the handset until the project has a proven device-specific boot chain, storage plan and recovery path.
6. If no suitable supported Windows 10 ARM64 build can be obtained, record that as a project blocker rather than silently switching to Windows 11 or an expired preview.

## References

- Microsoft Windows 10 download page: https://www.microsoft.com/software-download/windows10
- Microsoft Windows 10 ISO page: https://www.microsoft.com/software-download/windows10ISO
- Microsoft Learn: Windows app package architecture table (ARM64 distinction): https://learn.microsoft.com/en-us/windows/msix/package/device-architecture
- Windows 10 ARM64 Insider history / build 21390 context: https://learn.microsoft.com/en-us/answers/questions/2350989/windows-10-arm-iso-file
- Windows on R image acquisition guide (describes UUP-based image reconstruction; third-party documentation): https://worproject.com/guides/getting-windows-images

## Current status

**No Windows image has been selected, downloaded, or validated for this project.** The current blocker is not ISO packaging; it is establishing a viable and supportable Windows 10 ARM64 build source, followed by device-specific UEFI and drivers.
