[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionGpioCoreBuild
  PLATFORM_GUID                  = 9E5E0F6D-0A14-4C27-9F1A-6765A0000003
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionGpioCoreBuild
  SUPPORTED_ARCHITECTURES        = AARCH64
  BUILD_TARGETS                  = DEBUG

[Packages]
  MdePkg/MdePkg.dec
  DandelionPkg/DandelionPkg.dec

[LibraryClasses]
  UefiApplicationEntryPoint|MdePkg/Library/UefiApplicationEntryPoint/UefiApplicationEntryPoint.inf
  UefiLib|MdePkg/Library/UefiLib/UefiLib.inf
  BaseLib|MdePkg/Library/BaseLib/BaseLib.inf
  DebugLib|MdePkg/Library/BaseDebugLibNull/BaseDebugLibNull.inf

[Components]
  DandelionPkg/Tests/GpioCoreTest/GpioCoreTest.inf
