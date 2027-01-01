[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionSpi3DmaCoreBuild
  PLATFORM_GUID                  = 9E5E0F6D-0A14-4C27-9F1A-6765A0000013
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionSpi3DmaCoreBuild
  SUPPORTED_ARCHITECTURES        = AARCH64
  BUILD_TARGETS                  = DEBUG

[Packages]
  MdePkg/MdePkg.dec
  DandelionPkg/DandelionPkg.dec

[LibraryClasses]
  BaseLib|MdePkg/Library/BaseLib/BaseLib.inf
  BaseMemoryLib|MdePkg/Library/BaseMemoryLib/BaseMemoryLib.inf
  DebugLib|MdePkg/Library/BaseDebugLibNull/BaseDebugLibNull.inf
  PcdLib|MdePkg/Library/BasePcdLibNull/BasePcdLibNull.inf
  UefiBootServicesTableLib|MdePkg/Library/UefiBootServicesTableLib/UefiBootServicesTableLib.inf
  UefiDriverEntryPoint|MdePkg/Library/UefiDriverEntryPoint/UefiDriverEntryPoint.inf
  StackCheckLib|DandelionPkg/Library/StackCheckLib/StackCheckLib.inf
  MtkSpi3DmaCoreLib|DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCoreLib.inf

[Components]
  DandelionPkg/Tests/Spi3DmaCoreBuildTest/Spi3DmaCoreBuildTest.inf
