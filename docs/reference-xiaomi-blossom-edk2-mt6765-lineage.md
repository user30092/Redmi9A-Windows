# Lineage audit: xiaomi-blossom-dev/edk2-mt6765

**Audit date:** 2027-01-02  
**Repository:** https://github.com/xiaomi-blossom-dev/edk2-mt6765  
**Branch:** `master`  
**Audited HEAD:** `debee5b0ff6f504ff2264cee980f95c5293b4fa6`  
**Initial commit:** `b81ff3bf9678136f35a0c0dad16fa600d0c9a9f5`  
**Declared upstream/base:** https://github.com/sonic011gamer/edk2-exynos7885 (branch `main`, inspected HEAD `1a8a5395904389d4216e7c7201dc858d6a41e405`)

## 1. Answer: where this port started

The MT6765 repository's own README explicitly says:

> Credits: edk2-exynos7885 — I based this port on this tree.

This is corroborated by direct file comparison, not just the README:
- `MemoryInitPeiLib.c` is byte-for-byte identical to the Exynos7885 version.
- `AcpiTables/Dsdt.asl` is byte-for-byte identical.
- `PlatformBootManagerLib/PlatformBm.c` is byte-for-byte identical.
- Several package/build/PrePi/ACPI structures and source files have matching names and inherited implementation patterns.
- Other files, including `DeviceMemoryMap.h`, `PrePi.c`, `ModuleEntryPoint.S`, `SimpleFbDxe.c`, `BootShim.S` and `build.sh`, differ and therefore need individual diff review before attributing specific changes.

The MT6765 repository has only two commits in its visible history: an initial push and a README addition. The initial push has no parent commit in GitHub's commit graph. Therefore the exact source commit/branch from which it was copied is not recorded as Git ancestry. The README plus identical file blobs establish the Exynos7885 tree as the declared and strongly corroborated code base, but do not prove every file came from one exact Exynos commit.

## 2. Repository and build identity

- MT6765 repo HEAD: `debee5b0ff6f504ff2264cee980f95c5293b4fa6`.
- Exynos repo inspected HEAD: `1a8a5395904389d4216e7c7201dc858d6a41e405`.
- MT6765 package: `MT6765Pkg`.
- Active build profile: `MT6765Pkg/Devices/roo.dsc`.
- README reports boot to UEFI Shell, says SimpleFbDxe is broken on the MediaTek framebuffer, and says FrameBufferSerialLib works. These are maintainer statements, not independent hardware verification.
- The build uses EDK2 `edk2-stable202302`, edk2-platforms, BootShim, a repository DTB/initramfs and `mkbootimg` to produce `boot-uefi.img`.

The repository was initially pushed on 2023-09-26 (per commit metadata); the README was added shortly afterward. GitHub repository creation metadata is not used as the source-code origin date because it can differ from imported commit timestamps.

## 3. What the inheritance means

This is not a clean-room MT6765 platform implementation. It is an Exynos7885-derived EDK2 platform tree adapted for an MT6765 target. Inherited code is especially visible in PEI memory initialization and ACPI/boot-manager code.

Important examples:
- The complete `MemoryInitPeiLib.c` is identical to Exynos7885. Its static-map-to-HOB/MMU approach and error handling therefore need to be judged as inherited code, not as a Redmi 9A-specific design.
- The DSDT is identical to the Exynos7885 DSDT, including the inherited Juno/ARM platform identity and generic sample device model. It is not a device-specific Windows ACPI description for Redmi 9A.
- The PlatformBootManager implementation is identical. It is generic inherited boot-manager behavior, not evidence of working Redmi 9A storage or input devices.
- The MT6765 memory map differs from the Exynos version, so it is an adaptation and must be audited separately. It is not safe to infer its correctness from the upstream tree.
- The README itself flags the MTK framebuffer/GOP path as broken; the inherited framebuffer implementation is not proof of working display output.

## 4. Relationship to the other reviewed repositories

- `murat1987dom-sketch/edk2-mt6765` was found to have the same platform source/configuration as this xiaomi-blossom-dev repository at the compared upstream tip; its substantive delta was the GitHub Actions workflow.
- `kdetechy-mp4/edk2-mt6771` is a separate MT6771 platform tree. Its README also credits `edk2-exynos7885` as its base. This supports a common upstream lineage, but it is not the same target port and its hardware values must not be mixed with MT6765.
- Thus the common ancestor in the engineering sense is the Exynos7885 EDK2 tree, while the MT6765 repository is the device adaptation relevant to the Redmi 9A research.

## 5. Engineering decision for Redmi9A-Windows

Use the Exynos7885 repository as a provenance/reference source only:
1. Trace inherited algorithms and understand their original assumptions.
2. Compare each candidate file against both Exynos7885 and the MT6765 adaptation.
3. Validate all addresses, interrupts, clocks, memory reservations and device behavior against Redmi 9A Linux sources, the exact runtime DTB/DTBO and hardware observations.
4. Keep our existing stricter memory-map validation and propagate MMU configuration failures; do not copy inherited fail-open behavior.
5. Do not copy the inherited DSDT as a Windows device model. Build ACPI only from verified Redmi 9A resources and actual Windows driver requirements.

No source was copied into the target project. No build, CI run or physical-device validation was performed for this lineage audit.
