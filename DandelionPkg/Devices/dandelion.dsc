[Defines]
  PLATFORM_NAME                  = DandelionPkg
  PLATFORM_GUID                  = 7a8a9d11-6765-4d4e-9a9a-9a9a6765d001
  PLATFORM_VERSION               = 0.1
  DSC_SPECIFICATION              = 0x00010019
  OUTPUT_DIRECTORY               = Build/$(PLATFORM_NAME)
  SUPPORTED_ARCHITECTURES        = AARCH64
  BUILD_TARGETS                  = DEBUG|RELEASE
  SKUID_IDENTIFIER               = DEFAULT
  FLASH_DEFINITION               = MT6765Pkg/MT6765Pkg.fdf

!include MT6765Pkg/MT6765Pkg.dsc

#
# Redmi 9A / dandelion profile.
# Values are carried over from ajejdsn/edk2-blossom's 2 GiB dandelion profile.
# Keep the initial port single-core until SMP/PSCI are validated. The selected
# ArmGicDxe includes GICv3 support; EINT parent routing is sourced from the
# uploaded target DTB and uses the standard HardwareInterrupt protocol.
#
[PcdsFixedAtBuild.common]
  gArmTokenSpaceGuid.PcdSystemMemoryBase|0x40000000
  gArmTokenSpaceGuid.PcdSystemMemorySize|0x80000000

  gEmbeddedTokenSpaceGuid.PcdPrePiStackBase|0x40C00000
  gEmbeddedTokenSpaceGuid.PcdPrePiStackSize|0x00040000
  gMT6765PkgTokenSpaceGuid.PcdUefiMemPoolBase|0x40D00000
  gMT6765PkgTokenSpaceGuid.PcdUefiMemPoolSize|0x03300000
  gArmTokenSpaceGuid.PcdCpuVectorBaseAddress|0x40C40000

  gArmPlatformTokenSpaceGuid.PcdCoreCount|1
  gArmPlatformTokenSpaceGuid.PcdClusterCount|1

  # GICv3 ranges from the dandelion DTB:
  # GICD = 0x0C000000 + 0x00040000
  # GICR = 0x0C100000 + 0x00200000 (one redistributor region)
  # The third DTB reg tuple (0x10200A80/0x50) is MediaTek sysirq/intpol,
  # not a GIC CPU-interface range.
  gArmTokenSpaceGuid.PcdGicDistributorBase|0x0C000000
  gArmTokenSpaceGuid.PcdGicRedistributorsBase|0x0C100000
  gArmTokenSpaceGuid.PcdGicInterruptInterfaceBase|0x00000000

  # ARMv8 generic timer PPIs from the dandelion DTB:
  # secure 29, non-secure physical 30, virtual 27, hypervisor 26.
  gArmTokenSpaceGuid.PcdArmArchTimerSecIntrNum|0x1D
  gArmTokenSpaceGuid.PcdArmArchTimerIntrNum|0x1E
  gArmTokenSpaceGuid.PcdArmArchTimerVirtIntrNum|0x1B
  gArmTokenSpaceGuid.PcdArmArchTimerHypIntrNum|0x1A

  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferAddress|0x7EC50000
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferWidth|720
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferHeight|1600
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferVisibleWidth|720
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferVisibleHeight|1600
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferPixelBpp|32
  gMT6765PkgTokenSpaceGuid.PcdMipiFrameBufferStride|2944
  gMT6765PkgTokenSpaceGuid.PcdMsdc0Base|0x11230000
  gDandelionPkgTokenSpaceGuid.PcdMtkGpioBaseAddress|0x10005000
  gDandelionPkgTokenSpaceGuid.PcdMtkEintBaseAddress|0x1000B000
  gDandelionPkgTokenSpaceGuid.PcdMtkEintInterruptId|171
  gDandelionPkgTokenSpaceGuid.PcdMtkTopckgenBaseAddress|0x10000000
  gDandelionPkgTokenSpaceGuid.PcdMtkInfraCfgAoBaseAddress|0x10001000
  gDandelionPkgTokenSpaceGuid.PcdMtkTimerExpectedFrequency|13000000
  gArmTokenSpaceGuid.PcdGicDistributorBase|0x0C000000
  gArmTokenSpaceGuid.PcdGicRedistributorsBase|0x0C100000
  gArmTokenSpaceGuid.PcdGicInterruptInterfaceBase|0x00000000


[LibraryClasses.common.SEC]
  MemoryInitPeiLib|DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.inf
  DandelionMemoryMapCoreLib|DandelionPkg/Library/DandelionMemoryMapCoreLib/DandelionMemoryMapCoreLib.inf

#
# The pinned upstream FDF leaves the GPIO section empty. The build integration
# helper inserts both Dandelion DXE modules into FV.FvMain; EDK2 also requires
# every FDF-listed module to be declared by the active DSC.
#
[Components.common]
  MdeModulePkg/Universal/Acpi/BootGraphicsResourceTableDxe/BootGraphicsResourceTableDxe.inf
  DandelionPkg/Drivers/MtkGpioDxe/MtkGpioDxe.inf
  DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf
  DandelionPkg/Drivers/DandelionClockDxe/DandelionClockDxe.inf
  DandelionPkg/Drivers/DandelionGicAuditDxe/DandelionGicAuditDxe.inf
  DandelionPkg/Drivers/DandelionTimerAuditDxe/DandelionTimerAuditDxe.inf
  DandelionPkg/Drivers/DandelionSetupDxe/DandelionSetupDxe.inf

[LibraryClasses.common.DXE_DRIVER]
  HiiLib|MdeModulePkg/Library/UefiHiiLib/UefiHiiLib.inf
  UefiHiiServicesLib|MdeModulePkg/Library/UefiHiiServicesLib/UefiHiiServicesLib.inf
  MtkPinctrlCoreLib|DandelionPkg/Library/MtkPinctrlCoreLib/MtkPinctrlCoreLib.inf
  MtkSpi3ClockCoreLib|DandelionPkg/Library/MtkSpi3ClockCoreLib/MtkSpi3ClockCoreLib.inf
  MtkSpi3DmaCoreLib|DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCoreLib.inf
