#include <Uefi.h>

#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiLib.h>

#include <Library/MtkSpi3ClockCore.h>
#include <Protocol/DandelionClock.h>

STATIC EFI_LOCK mClockLock;
STATIC UINTN mSpi3EnableCount;
STATIC MTK_SPI3_CLOCK_STATE mOriginalSpi3State;

STATIC
UINT32
EFIAPI
Spi3ClockRead32 (
  IN VOID   *Context,
  IN uint64_t Address
  )
{
  (VOID)Context;
  return MmioRead32 ((UINTN)Address);
}

STATIC
VOID
EFIAPI
Spi3ClockWrite32 (
  IN VOID   *Context,
  IN uint64_t Address,
  IN uint32_t Value
  )
{
  (VOID)Context;
  MmioWrite32 ((UINTN)Address, Value);
}

STATIC
VOID
BuildClockIo (
  OUT MTK_SPI3_CLOCK_IO *Io
  )
{
  Io->TopckgenBase = FixedPcdGet64 (PcdMtkTopckgenBaseAddress);
  Io->InfraCfgBase = FixedPcdGet64 (PcdMtkInfraCfgAoBaseAddress);
  Io->Context = NULL;
  Io->Read32 = Spi3ClockRead32;
  Io->Write32 = Spi3ClockWrite32;
}

STATIC
EFI_STATUS
MapClockStatus (
  IN MTK_SPI3_CLOCK_STATUS Status
  )
{
  switch (Status) {
    case MtkSpi3ClockStatusOk:
      return EFI_SUCCESS;
    case MtkSpi3ClockStatusInvalidArgument:
      return EFI_INVALID_PARAMETER;
    case MtkSpi3ClockStatusTimeout:
    case MtkSpi3ClockStatusReadbackMismatch:
    default:
      return EFI_DEVICE_ERROR;
  }
}

STATIC
EFI_STATUS
EFIAPI
ConfigureSpi3 (
  IN DANDELION_CLOCK_PROTOCOL *This
  )
{
  MTK_SPI3_CLOCK_IO Io;
  EFI_STATUS Status;

  if (This == NULL) {
    return EFI_INVALID_PARAMETER;
  }

  EfiAcquireLock (&mClockLock);
  if (mSpi3EnableCount != 0U) {
    EfiReleaseLock (&mClockLock);
    return EFI_ACCESS_DENIED;
  }

  BuildClockIo (&Io);
  Status = MapClockStatus (MtkSpi3ClockConfigure (&Io));
  EfiReleaseLock (&mClockLock);
  return Status;
}

STATIC
EFI_STATUS
EFIAPI
EnableSpi3 (
  IN DANDELION_CLOCK_PROTOCOL *This
  )
{
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATUS ClockStatus;

  if (This == NULL) {
    return EFI_INVALID_PARAMETER;
  }

  EfiAcquireLock (&mClockLock);
  if (mSpi3EnableCount == MAX_UINTN) {
    EfiReleaseLock (&mClockLock);
    return EFI_OUT_OF_RESOURCES;
  }

  BuildClockIo (&Io);
  if (mSpi3EnableCount == 0U) {
    ClockStatus = MtkSpi3ClockGetState (&Io, &mOriginalSpi3State);
    if (ClockStatus != MtkSpi3ClockStatusOk) {
      EfiReleaseLock (&mClockLock);
      return MapClockStatus (ClockStatus);
    }

    ClockStatus = MtkSpi3ClockSetEnabled (&Io, 1U);
    if (ClockStatus != MtkSpi3ClockStatusOk) {
      /* Restore the exact state observed before the failed enable attempt. */
      (VOID)MtkSpi3ClockRestoreState (&Io, &mOriginalSpi3State);
      EfiReleaseLock (&mClockLock);
      return MapClockStatus (ClockStatus);
    }
  }

  ++mSpi3EnableCount;
  EfiReleaseLock (&mClockLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
DisableSpi3 (
  IN DANDELION_CLOCK_PROTOCOL *This
  )
{
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATUS ClockStatus;

  if (This == NULL) {
    return EFI_INVALID_PARAMETER;
  }

  EfiAcquireLock (&mClockLock);
  if (mSpi3EnableCount == 0U) {
    EfiReleaseLock (&mClockLock);
    return EFI_NOT_READY;
  }

  if (mSpi3EnableCount > 1U) {
    --mSpi3EnableCount;
    EfiReleaseLock (&mClockLock);
    return EFI_SUCCESS;
  }

  BuildClockIo (&Io);
  ClockStatus = MtkSpi3ClockRestoreState (&Io, &mOriginalSpi3State);
  if (ClockStatus != MtkSpi3ClockStatusOk) {
    EfiReleaseLock (&mClockLock);
    return MapClockStatus (ClockStatus);
  }

  mSpi3EnableCount = 0U;
  EfiReleaseLock (&mClockLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
GetSpi3State (
  IN DANDELION_CLOCK_PROTOCOL       *This,
  OUT DANDELION_SPI3_CLOCK_STATE     *State
  )
{
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATE CoreState;
  MTK_SPI3_CLOCK_STATUS ClockStatus;

  if ((This == NULL) || (State == NULL)) {
    return EFI_INVALID_PARAMETER;
  }

  EfiAcquireLock (&mClockLock);
  BuildClockIo (&Io);
  ClockStatus = MtkSpi3ClockGetState (&Io, &CoreState);
  if (ClockStatus != MtkSpi3ClockStatusOk) {
    EfiReleaseLock (&mClockLock);
    return MapClockStatus (ClockStatus);
  }

  State->ParentIndex = CoreState.ParentIndex;
  State->MuxEnabled = (CoreState.MuxEnabled != 0U) ? TRUE : FALSE;
  State->GateEnabled = (CoreState.GateEnabled != 0U) ? TRUE : FALSE;
  EfiReleaseLock (&mClockLock);
  return EFI_SUCCESS;
}

STATIC DANDELION_CLOCK_PROTOCOL mDandelionClockProtocol = {
  DANDELION_CLOCK_PROTOCOL_REVISION,
  ConfigureSpi3,
  EnableSpi3,
  DisableSpi3,
  GetSpi3State
};

EFI_STATUS
EFIAPI
DandelionClockDxeEntryPoint (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_STATUS Status;

  (VOID)SystemTable;
  EfiInitializeLock (&mClockLock, TPL_NOTIFY);
  mSpi3EnableCount = 0U;

  Status = gBS->InstallProtocolInterface (
                  &ImageHandle,
                  &gDandelionClockProtocolGuid,
                  EFI_NATIVE_INTERFACE,
                  &mDandelionClockProtocol
                  );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_ERROR, "DandelionClockDxe: protocol install failed: %r\n", Status));
    return Status;
  }

  DEBUG ((DEBUG_INFO, "DandelionClockDxe: SPI3 clock service installed (no MMIO changes yet)\n"));
  return EFI_SUCCESS;
}
