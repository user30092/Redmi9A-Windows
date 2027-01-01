[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionSpi3ClockBuild
  PLATFORM_GUID                  = 9E5E0F6D-0A14-4C27-9F1A-6765A0000012
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionSpi3ClockBuild
  SUPPORTED_ARCHITECTURES        = AARCH64
  BUILD_TARGETS                  = DEBUG

[Packages]
  MdePkg/MdePkg.dec
  MdeModulePkg/MdeModulePkg.dec
  DandelionPkg/DandelionPkg.dec

[PcdsFixedAtBuild]
  gDandelionPkgTokenSpaceGuid.PcdMtkTopckgenBaseAddress|0x10000000
  gDandelionPkgTokenSpaceGuid.PcdMtkInfraCfgAoBaseAddress|0x10001000

[LibraryClasses]
  BaseLib|MdePkg/Library/BaseLib/BaseLib.inf
  BaseMemoryLib|MdePkg/Library/BaseMemoryLib/BaseMemoryLib.inf
  DevicePathLib|MdePkg/Library/UefiDevicePathLib/UefiDevicePathLib.inf
  DebugLib|MdePkg/Library/BaseDebugLibNull/BaseDebugLibNull.inf
  PrintLib|MdePkg/Library/BasePrintLib/BasePrintLib.inf
  MemoryAllocationLib|MdePkg/Library/UefiMemoryAllocationLib/UefiMemoryAllocationLib.inf
  IoLib|MdePkg/Library/BaseIoLibIntrinsic/BaseIoLibIntrinsic.inf
  PcdLib|MdePkg/Library/DxePcdLib/DxePcdLib.inf
  RegisterFilterLib|MdePkg/Library/RegisterFilterLibNull/RegisterFilterLibNull.inf
  UefiBootServicesTableLib|MdePkg/Library/UefiBootServicesTableLib/UefiBootServicesTableLib.inf
  UefiRuntimeServicesTableLib|MdePkg/Library/UefiRuntimeServicesTableLib/UefiRuntimeServicesTableLib.inf
  UefiDriverEntryPoint|MdePkg/Library/UefiDriverEntryPoint/UefiDriverEntryPoint.inf
  StackCheckLib|DandelionPkg/Library/StackCheckLib/StackCheckLib.inf
  UefiLib|MdePkg/Library/UefiLib/UefiLib.inf
  MtkSpi3ClockCoreLib|DandelionPkg/Library/MtkSpi3ClockCoreLib/MtkSpi3ClockCoreLib.inf

[Components]
  DandelionPkg/Drivers/DandelionClockDxe/DandelionClockDxe.inf
