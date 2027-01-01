[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionFtsTouchCoreBuild
  PLATFORM_GUID                  = 2C2F08D8-AB7A-43B9-93D2-6765F7806002
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionFtsTouchCoreBuild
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
  FtsTouchCoreLib|DandelionPkg/Library/FtsTouchCoreLib/FtsTouchCoreLib.inf

[Components]
  DandelionPkg/Tests/FtsTouchCoreBuildTest/FtsTouchCoreBuildTest.inf
