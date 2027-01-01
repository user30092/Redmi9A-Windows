[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionPlatformAuditBuild
  PLATFORM_GUID                  = 9E5E0F6D-0A14-4C27-9F1A-6765A0000013
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionPlatformAuditBuild
  SUPPORTED_ARCHITECTURES        = AARCH64
  BUILD_TARGETS                  = DEBUG

[Packages]
  MdePkg/MdePkg.dec
  MdeModulePkg/MdeModulePkg.dec
  ArmPkg/ArmPkg.dec
  ArmPlatformPkg/ArmPlatformPkg.dec
  EmbeddedPkg/EmbeddedPkg.dec
  DandelionPkg/DandelionPkg.dec

[PcdsFixedAtBuild]
  gDandelionPkgTokenSpaceGuid.PcdMtkTimerExpectedFrequency|13000000
  gArmTokenSpaceGuid.PcdGicDistributorBase|0x0C000000
  gArmTokenSpaceGuid.PcdGicRedistributorsBase|0x0C100000
  gArmTokenSpaceGuid.PcdGicInterruptInterfaceBase|0x00000000
  gArmTokenSpaceGuid.PcdGicIrsConfigFrameBase|0x00000000
  gArmTokenSpaceGuid.PcdArmArchTimerSecIntrNum|0x1D
  gArmTokenSpaceGuid.PcdArmArchTimerIntrNum|0x1E
  gArmTokenSpaceGuid.PcdArmArchTimerVirtIntrNum|0x1B
  gArmTokenSpaceGuid.PcdArmArchTimerHypIntrNum|0x1A

[LibraryClasses]
  ArmLib|MdePkg/Library/ArmLib/ArmBaseLib.inf
  ArmGenericTimerCounterLib|ArmPkg/Library/ArmGenericTimerPhyCounterLib/ArmGenericTimerPhyCounterLib.inf
  TimerLib|ArmPkg/Library/ArmArchTimerLib/ArmArchTimerLib.inf
  BaseLib|MdePkg/Library/BaseLib/BaseLib.inf
  BaseMemoryLib|MdePkg/Library/BaseMemoryLib/BaseMemoryLib.inf
  DebugLib|MdePkg/Library/BaseDebugLibNull/BaseDebugLibNull.inf
  DevicePathLib|MdePkg/Library/UefiDevicePathLib/UefiDevicePathLib.inf
  IoLib|MdePkg/Library/BaseIoLibIntrinsic/BaseIoLibIntrinsic.inf
  MemoryAllocationLib|MdePkg/Library/UefiMemoryAllocationLib/UefiMemoryAllocationLib.inf
  PcdLib|MdePkg/Library/DxePcdLib/DxePcdLib.inf
  PrintLib|MdePkg/Library/BasePrintLib/BasePrintLib.inf
  RegisterFilterLib|MdePkg/Library/RegisterFilterLibNull/RegisterFilterLibNull.inf
  StackCheckLib|DandelionPkg/Library/StackCheckLib/StackCheckLib.inf
  UefiBootServicesTableLib|MdePkg/Library/UefiBootServicesTableLib/UefiBootServicesTableLib.inf
  UefiDriverEntryPoint|MdePkg/Library/UefiDriverEntryPoint/UefiDriverEntryPoint.inf
  UefiLib|MdePkg/Library/UefiLib/UefiLib.inf
  UefiRuntimeServicesTableLib|MdePkg/Library/UefiRuntimeServicesTableLib/UefiRuntimeServicesTableLib.inf

[Components]
  ArmPkg/Drivers/ArmGicDxe/ArmGicDxe.inf
  ArmPkg/Drivers/TimerDxe/TimerDxe.inf
  DandelionPkg/Drivers/DandelionGicAuditDxe/DandelionGicAuditDxe.inf
  DandelionPkg/Drivers/DandelionTimerAuditDxe/DandelionTimerAuditDxe.inf
