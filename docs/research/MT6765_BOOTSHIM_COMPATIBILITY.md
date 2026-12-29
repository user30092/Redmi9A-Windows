# MT6765 BootShim compatibility analysis

Research snapshot: 2026-12-29

## Executive conclusion

A second, more concrete MT6765 UEFI implementation has been inspected: the Nokia `roo` platform in `linux-mediatek/edk2-mtk`, plus the smaller `xiaomi-blossom-dev/edk2-mt6765` repository.

The implementation reports reaching the UEFI Shell. Its build flow uses a small AArch64 BootShim followed by an EDK2 firmware volume, gzip compression, and an Android boot image. Crucially, the Nokia `roo` build and Redmi 9A's Android device tree use the same Android boot-image base, offsets, header version and bootopt command line.

This makes the BootShim/boot.img route a credible engineering candidate for dandelion. It does **not** make the Nokia image usable on Redmi 9A. A dandelion-specific platform package and memory map are still required.

## 1. Exact source projects

### 1.1 Main MediaTek EDK2 port

https://github.com/linux-mediatek/edk2-mtk

The repository has a dedicated Nokia platform:
https://github.com/linux-mediatek/edk2-mtk/tree/next/Platform/Nokia/rooPkg

The Nokia package is explicitly named `roo`; the build script selects `rooPkg/roo.dsc`, and the embedded DTB is `mt6762-nokia-roo.dtb`. This is the Nokia 3.1 Plus platform, not the Redmi 9A.

### 1.2 MT6765-specific derivative

https://github.com/xiaomi-blossom-dev/edk2-mt6765

The inspected README reports:
- Boots to UEFI Shell.
- SimpleFbDxe is broken on the tested MediaTek framebuffer.
- FrameBufferSerialLib works.
- UART works after disabling FrameBufferSerialLib in the DSC.
- Build output is a `boot-uefi.img` assembled from BootShim, the UEFI firmware volume, a ramdisk and a DTB.

The repository's build script selects `MT6765Pkg/Devices/roo.dsc`. Its target is therefore the same Nokia `roo` device family, not dandelion. The reported UEFI Shell boot is useful proof that the MT6765-family EDK2/BootShim concept works on at least one device; it is not evidence of dandelion compatibility.

## 2. Boot image layout comparison

The following values were read directly from:
- `Platform/Nokia/rooPkg/PlatformBuild.py` in edk2-mtk.
- `BoardConfig.mk` in dandelion-dev/android_device_xiaomi_dandelion-1, branch `lineage-18.1`.

| Parameter | Nokia roo EDK2 build | Redmi 9A Android tree |
|---|---:|---:|
| boot image base | `0x40078000` | `0x40078000` |
| kernel offset | `0x00008000` | `0x00008000` |
| ramdisk offset | `0x11a88000` | `0x11a88000` |
| second offset | `0x00e88000` | `0x00e88000` |
| tags offset | `0x07808000` | `0x07808000` |
| DTB offset | `0x07808000` | `0x07808000` |
| page size | `2048` | `2048` |
| boot header | `2` | `2` |
| bootopt cmdline | `bootopt=64S3,32N2,64N2` | `bootopt=64S3,32N2,64N2` |

### Interpretation

This is a strong match in the Android boot-image convention and the load-offset contract expected by the vendor boot chain. It supports investigating the same *packaging and handoff strategy* for dandelion.

It does not prove:
- identical LK/preloader behavior or security checks;
- identical DRAM initialization, DRAM size or reserved-memory regions;
- identical UEFI entry assumptions, CPU exception level or PSCI state;
- identical panel/framebuffer hardware;
- that the dandelion bootloader will accept the exact same payload;
- that the UEFI binary can boot Windows.

Do not flash the Nokia image on dandelion.

## 3. Why the Nokia platform constants cannot be copied

The Nokia `roo.dsc` defines:
- System RAM base `0x40000000`, size `0xC0000000` (3 GiB).
- UEFI memory pool at `0x40C50000`, size `0x07130000`.
- Framebuffer width 736, height 1440, base `0x7BEE0000`.

Its PlatformMemoryMapLib additionally reserves regions for ATF, TEE, SSPM, SCP, UEFI FD, ramdisk and display. These are platform-specific physical addresses and must be treated as evidence about Nokia roo only.

The Redmi 9A unit in this project has 2 GiB RAM. Its panel is 720x1600 according to the device-tree specification. The Nokia memory map and framebuffer settings are therefore not suitable defaults for dandelion. A memory map must be reconstructed from the Redmi 9A's own DTB, bootloader handoff and read-only hardware evidence.

## 4. BootShim behavior

The inspected `BootShim/BootShim.S`:
1. Treats the incoming payload as an image following a Linux arm64 Image-style header.
2. Reads the configured UEFI destination base and image size.
3. Copies the appended UEFI payload to that destination when it is not already there.
4. Branches to the UEFI entry address.

The build script concatenates `BootShim.bin` and the UEFI firmware volume, compresses the combined payload, and places it in the Android boot image's kernel field. It also supplies a DTB and non-empty ramdisk.

This is a compact bridge around a vendor bootloader that expects an Android/Linux-style boot image. It is not a replacement for the SoC's BootROM, preloader, LK or trusted firmware. The exact dandelion bootloader behavior and the required payload placement still need to be established.

## 5. Device-tree flag caution

The Redmi 9A `BoardConfig.mk` includes `TARGET_USES_UEFI := true`. This is an Android build configuration variable. Its presence is a useful clue that the Android build configuration expects UEFI-related behavior, but the variable alone does not identify a firmware binary, prove that the stock boot chain enters UEFI, or demonstrate that Windows has ever booted on this handset.

The same BoardConfig also describes an Android userspace build with `TARGET_ARCH := arm`, `TARGET_ARCH_VARIANT := armv8-a` and 32-bit application ABIs. That is distinct from the AArch64 EDK2 build target. It does not imply that the Android userspace itself is 64-bit.

## 6. Current feasibility matrix

| Item | Finding | dandelion status |
|---|---|---|
| AArch64 EDK2 on MT6765-family device | UEFI Shell reported on Nokia roo | Proven on reference device only |
| BootShim approach | Source and build flow inspected | Strong candidate; untested on dandelion |
| Android boot image layout | All listed offsets/header/cmdline match | Strong compatibility clue |
| dandelion UEFI firmware | No verified binary found | Not available |
| dandelion DRAM/memory map | 2 GiB device; no validated UEFI map | Unknown |
| dandelion display in UEFI | Nokia framebuffer driver reported broken | Unknown; likely needs separate panel/framebuffer work |
| dandelion UART | Not verified from UEFI | Unknown |
| eMMC UEFI Block I/O | Not verified for dandelion | Unknown |
| Windows Boot Manager | No dandelion evidence | Not demonstrated |

## 7. Next work

1. Obtain and inspect the exact dandelion DTB and DTBO from the device tree / handset dump; identify RAM banks and reserved-memory nodes.
2. Compare the Nokia roo and dandelion DTBs structurally, especially memory, chosen, reserved-memory, GIC, timer, UART, framebuffer/display and storage nodes.
3. Trace the dandelion boot chain and verify the actual kernel/boot image header and handoff assumptions from a read-only stock image.
4. Create a dandelion-specific memory map only after reconciling DTB, bootloader reservations and the actual 2 GiB RAM layout.
5. Build a non-flashing host-side validation target first: check BootShim image format, firmware volume placement, compression, boot header fields and DTB consistency.
6. Only after a verified recovery route exists, plan a reversible boot test. Do not write to preloader, lk, tee, nvram or other critical partitions as an exploratory step.

## Sources

- Main MediaTek EDK2 project: https://github.com/linux-mediatek/edk2-mtk
- Nokia roo platform DSC: https://github.com/linux-mediatek/edk2-mtk/blob/next/Platform/Nokia/rooPkg/roo.dsc
- Nokia roo platform build: https://github.com/linux-mediatek/edk2-mtk/blob/next/Platform/Nokia/rooPkg/PlatformBuild.py
- Nokia roo memory map: https://github.com/linux-mediatek/edk2-mtk/blob/next/Platform/Nokia/rooPkg/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c
- MT6765 EDK2 derivative and UEFI Shell status: https://github.com/xiaomi-blossom-dev/edk2-mt6765
- Redmi 9A Android device tree: https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1
- Droidian dandelion notice: https://github.com/droidian-mt6765/droidian-images-dandelion


## 8. New dandelion DTB evidence

The public dandelion device tree's BoardConfig.mk was inspected directly. It declares:

- TARGET_PREBUILT_DTB := $(DEVICE_PATH)/prebuilt/dtb.
- BOARD_PREBUILT_DTBOIMAGE := $(DEVICE_PATH)/prebuilt/dtbo.img.
- TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/kernel.
- BOARD_INCLUDE_DTB_IN_BOOTIMG := true.
- TARGET_USES_UEFI := true.
- Android boot header version 2 and the same base/offset values recorded above.

The repository tree confirms that these are real tracked artifacts on branch lineage-18.1:

| Artifact | Repository path | Size |
|---|---|---:|
| Device tree blob | prebuilt/dtb | 97,249 bytes |
| Device tree overlay image | prebuilt/dtbo.img | 8,388,608 bytes |
| Prebuilt kernel | prebuilt/kernel | 9,929,860 bytes |

This is a significant improvement over having no public dandelion DTB candidate: we now have a concrete binary DTB to inspect offline. However, the device tree is a community Android build tree, not an authenticated dump from this exact handset's currently installed MIUI. The DTB may describe that build's kernel and device variant; it must not automatically be treated as the exact stock DTB or as a complete UEFI hardware description.

The DTBO image is a container of overlays, not a single plain DTB. It must be parsed as an Android DTBO image and each overlay considered separately. The base DTB and overlays should be compared against the target handset's own read-only boot image / DTB before any hardware constants are accepted.

### BoardConfig interpretation

The board config also states TARGET_ARCH := arm with TARGET_ARCH_VARIANT := armv8-a and 32-bit Android ABI lists. This describes the Android userspace build configuration; it does not contradict the CPU's AArch64 capability and does not provide an AArch64 UEFI firmware.

TARGET_USES_UEFI := true remains only a build-system flag. The inspected file does not itself point to a dandelion UEFI binary, a working UEFI boot target, or a tested Windows boot chain.

### Updated next steps

1. Download the community tree's tracked prebuilt/dtb and prebuilt/dtbo.img as research inputs only.
2. Parse the DTB and DTBO containers offline; record RAM banks, reserved-memory, GIC, timer, UART, storage and display nodes with provenance.
3. Compare those findings with the exact stock boot image and device read-only runtime evidence, if supplied.
4. Do not infer DRAM reservations or UEFI usable RAM from the Android DTB alone; reconcile bootloader/TEE reservations and the actual handoff.
5. Keep all extracted binary firmware/device-tree artifacts out of the public repository unless their licensing and redistribution status are clear.


## 9. Public dandelion DTB is not a final board memory map

A binary audit of the public dandelion device tree is documented in [Dandelion DT binary audit](DANDELION_DT_AUDIT.md).

Key corrections to the earlier compatibility assessment:

- prebuilt/dtb and prebuilt/dtbo.img are Android DT table containers, not raw FDT files.
- The embedded base tree identifies itself as generic MT6765 and declares only 512 MiB at 0x40000000.
- The public target handset is reported as a 2 GiB model. The mismatch is unresolved; the static public DTB cannot be used as the UEFI RAM map.
- The public display overlay comes from custom_common.dtsi, whose source comments explicitly describe an FPGA/no-LK configuration. It includes a 1080x1920 touch resolution, conflicting with the dandelion product configuration's 720x1600 display dimensions.
- The public kernel ZMC allocator bases its calculations on existing memblock memory. Its use of reserved-memory does not prove that the 512 MiB DTB node is expanded to 2 GiB.

The tree still provides useful IP-block leads: GICv3, ARMv8 timer, MediaTek UART-compatible nodes and reserved-memory clients. Those remain source-level candidates only. Their addresses, clocks, power state and access permissions must be validated against the exact target handoff.

**Decision:** do not create a fixed dandelion UEFI memory map or framebuffer configuration from these public prebuilt artifacts. First obtain the exact final DTB/DTBO used by the handset and reconcile it with runtime memory evidence.
