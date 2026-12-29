[Defines]
  DSC_SPECIFICATION              = 0x0001001B
  PLATFORM_NAME                  = DandelionUartLibraryBuild
  PLATFORM_GUID                  = 9CE2E94A-A81F-4F47-B0D0-0F34C5F6A2C2
  PLATFORM_VERSION               = 0.1
  OUTPUT_DIRECTORY               = Build/DandelionUartLibraryBuild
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
  IoLib|MdePkg/Library/BaseIoLibIntrinsic/BaseIoLibIntrinsicArmVirt.inf
  RegisterFilterLib|MdePkg/Library/RegisterFilterLibNull/RegisterFilterLibNull.inf
  UefiBootServicesTableLib|MdePkg/Library/UefiBootServicesTableLib/UefiBootServicesTableLib.inf
  StackCheckLib|MdePkg/Library/StackCheckLibNull/StackCheckLibNull.inf
  UefiDriverEntryPoint|MdePkg/Library/UefiDriverEntryPoint/UefiDriverEntryPoint.inf
  SerialPortLib|DandelionPkg/Library/MtkUartSerialPortLib/MtkUartSerialPortLib.inf

[Components]
  DandelionPkg/Tests/UartLibraryBuildTest/UartLibraryBuildTest.inf
