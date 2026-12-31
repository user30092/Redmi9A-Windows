# Research references

This file is a source index, not an endorsement that any linked project supports this exact device or Windows. See POSTMARKET_RESEARCH.md for a dated evidence assessment.

## Device-specific Linux research

- [plmzaq2112/dandelion-4.19-purity](https://github.com/plmzaq2112/dandelion-4.19-purity/tree/4.19.325-purity) — maintained downstream Linux 4.19.325 source for Redmi 9A / dandelion (MT6765). Audited for MT6765 pinctrl/GPIO, EINT, MSDC0/MSDC1, GIC/sysirq, I2C and touchscreen DTS/driver candidates. It is a research reference, not the exact target stock kernel. See [Dandelion Linux driver porting audit](DANDELION_LINUX_DRIVER_PORT_AUDIT.md).

- [SheatNoisette/postmarket_redmi_9a](https://github.com/SheatNoisette/postmarket_redmi_9a) — device-specific PostmarketOS research. Inspected HEAD: df4da966000c9459a9e4bd51546a75d308263c67 (2023-09-02). Its README reports that the custom kernel does not boot.
- [SheatNoisette/linux-xiaomi-dandelion](https://github.com/SheatNoisette/linux-xiaomi-dandelion) — downstream kernel mirror. Kernel package revision: 8974b9164af90d94603900b229264ae879a83a83, branch dandelion-q-oss; Linux 4.9.190 package config. GitHub marks this mirror archived.
- [dandelion-dev/android_device_xiaomi_dandelion-1](https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1) — Android device tree for dandelion family; useful for Android board configuration, not Windows driver support.
- [Xiaomi Kernel OpenSource](https://github.com/MiCode/Xiaomi_Kernel_OpenSource) — vendor kernel source publication. Its listed dandelion-q-oss branch is Android Q / Linux 4.9.190; it does not match the target Android 11 / Linux 4.19.127 firmware. See KERNEL_SOURCE_AUDIT.md.
- [redmi-mt6765-dev/android_kernel_xiaomi_dandelion](https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion/tree/dandelion-q-oss) — inspectable dandelion Q kernel source mirror; Makefile identifies Linux 4.9.190.
- [redmi-mt6765-dev/redmi_dandelion_dump](https://github.com/redmi-mt6765-dev/redmi_dandelion_dump/tree/dandelion-user-11-RP1A.200720.011-V12.5.6.0.RCDMIXM-release-keys) — nearby Android 11 stock dump, V12.5.6.0.RCDMIXM, with 4.19.127 metadata; not the exact target V12.5.7.0 image.
- [Linux kernel documentation](https://docs.kernel.org/)


- [V12.5.7.0.RCDMIXM firmware metadata and linked kernel configuration](https://xmfirmwareupdater.com/miui/dandelion/stable/V12.5.7.0.RCDMIXM/) — release-associated metadata and .config artifact; the embedded config extracted from the uploaded boot.img has the same SHA-256 identifier.
- [Linux EFI Boot Stub documentation](https://docs.kernel.org/admin-guide/efi-stub.html) — explains how an arm64 Image can be a PE/COFF EFI application; does not establish that Redmi 9A firmware implements UEFI.
- [Linux arm64 Kconfig EFI description](https://kernel.googlesource.com/pub/scm/linux/kernel/git/dhowells/linux-fs/+/refs/heads/afs-dns/arch/arm64/Kconfig) — explains CONFIG_EFI and EFI_STUB dependencies.

## Firmware and UEFI

- [MT6765 downstream device tree (deadman96385)](https://github.com/deadman96385/android_kernel_zte_mt6761/blob/master/arch/arm64/boot/dts/mediatek/mt6765.dts) — corroborates the MT6765 GIC node's third register tuple as intpol and a separate mediatek,mt6577-sysirq node; reference source, not a matching Android 11 dandelion kernel.
- [Linux arm,gic-v3 binding](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/interrupt-controller/arm%2Cgic-v3.yaml) — defines standard GICD/GICR and optional GICC/GICH/GICV register ordering.
- [Linux arm,arch_timer binding](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/timer/arm%2Carch_timer.yaml) — documents ARMv8 timer interrupt ordering and clock-frequency semantics.
- [Linux PSCI binding](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/arm/psci.yaml) — documents PSCI 1.0, SMC/HVC conduit and CPU enable-method.


- [xiaomi-blossom-dev/edk2-mt6765](https://github.com/xiaomi-blossom-dev/edk2-mt6765) — reference MT6765 EDK2/BootShim repository; README claims UEFI Shell bring-up, but inspected roo platform map is 3 GiB, 720x1440 and single-core. See MT6765_EDK2_REFERENCE_AUDIT.md.

- [TianoCore EDK II](https://github.com/tianocore/edk2)
- [TianoCore ArmPlatformPkg AArch64 documentation](https://www.tianocore.org/tianocore-wiki.github.io/platforms-packages/core-packages/armplatformpkg_aarch64.html) — reference Foundation/Base FVP build instructions; not a dandelion board port.
- [UEFI specifications](https://uefi.org/specifications)
- [Android boot image documentation](https://source.android.com/docs/core/architecture/bootloader/boot-image-header)

## Windows platform requirements

- [Windows hardware driver documentation](https://learn.microsoft.com/windows-hardware/drivers/)

## Evidence log

For each new claim, record:
- source URL and revision/commit;
- exact device or board identifier;
- what the source demonstrates;
- what it does not demonstrate;
- confidence and unresolved questions.

Do not infer compatibility from a shared SoC family or codename alone.
