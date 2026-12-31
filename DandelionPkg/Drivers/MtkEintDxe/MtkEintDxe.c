/** @file
  MT6765 AP EINT controller DXE driver.

  Register layout and AP-line limits are translated from the MT6765 Linux
  mtk-eint implementation. This publishes configuration/acknowledgement
  services only. Interrupt delivery is deliberately not enabled here because
  the platform's GICv3 ownership and DXE dispatch path are not validated.
**/
#include <Uefi.h>

#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/TimerLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiLib.h>

#include <Protocol/MtkEint.h>

#define EINT_REG_STAT       0x000U
#define EINT_REG_ACK        0x040U
#define EINT_REG_MASK       0x080U
#define EINT_REG_MASK_SET   0x0C0U
#define EINT_REG_MASK_CLR   0x100U
#define EINT_REG_SENS       0x140U
#define EINT_REG_SENS_SET   0x180U
#define EINT_REG_SENS_CLR   0x1C0U
#define EINT_REG_POL        0x300U
#define EINT_REG_POL_SET    0x340U
#define EINT_REG_POL_CLR    0x380U
#define EINT_REG_DOM_EN     0x400U
#define EINT_REG_DBNC_CTRL  0x500U
#define EINT_REG_DBNC_SET   0x600U
#define EINT_REG_DBNC_CLR   0x700U

STATIC EFI_HANDLE mEintHandle;
STATIC EFI_LOCK mEintLock;
STATIC MTK_EINT_PROTOCOL mEintProtocol;

STATIC CONST UINT32 mDebounceTimes[] = {
  500U, 1000U, 16000U, 32000U, 64000U, 128000U, 256000U
};

STATIC
EFI_STATUS
MtkEintValidate (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  if (This != &mEintProtocol || Line >= MTK_EINT_LINE_COUNT ||
      PcdGet64 (PcdMtkEintBaseAddress) == 0) {
    return EFI_INVALID_PARAMETER;
  }
  return EFI_SUCCESS;
}

STATIC
UINTN
MtkEintPortAddress (
  IN UINTN Line,
  IN UINTN RegisterOffset
  )
{
  return (UINTN)PcdGet64 (PcdMtkEintBaseAddress) +
         RegisterOffset + ((Line / 32U) * sizeof (UINT32));
}

STATIC
UINT32
MtkEintLineMask (
  IN UINTN Line
  )
{
  return (UINT32)1U << (Line % 32U);
}

STATIC
EFI_STATUS
EFIAPI
MtkEintMaskLine (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  EFI_STATUS Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_SET), MtkEintLineMask (Line));
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintUnmaskLine (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  EFI_STATUS Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_CLR), MtkEintLineMask (Line));
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintAcknowledgeLine (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  EFI_STATUS Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_ACK), MtkEintLineMask (Line));
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintGetPending (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  OUT BOOLEAN *Pending
  )
{
  EFI_STATUS Status;
  if (Pending == NULL) return EFI_INVALID_PARAMETER;
  Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  *Pending = (MmioRead32 (MtkEintPortAddress (Line, EINT_REG_STAT)) &
              MtkEintLineMask (Line)) != 0;
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintConfigure (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  IN MTK_EINT_TRIGGER Trigger
  )
{
  EFI_STATUS Status;
  UINTN Base;
  UINT32 Bit;
  BOOLEAN WasMasked;

  if (Trigger > MtkEintLevelHigh) return EFI_INVALID_PARAMETER;
  Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;

  Base = MtkEintPortAddress (Line, 0);
  Bit = MtkEintLineMask (Line);
  EfiAcquireLock (&mEintLock);

  WasMasked = (MmioRead32 (Base + EINT_REG_MASK) & Bit) != 0;
  MmioWrite32 (Base + EINT_REG_MASK_SET, Bit);

  /* Polarity: 0 = low/falling, 1 = high/rising. */
  if (Trigger == MtkEintEdgeFalling || Trigger == MtkEintLevelLow) {
    MmioWrite32 (Base + EINT_REG_POL_CLR, Bit);
  } else {
    MmioWrite32 (Base + EINT_REG_POL_SET, Bit);
  }

  /* Sensitivity: 0 = edge, 1 = level. */
  if (Trigger == MtkEintLevelLow || Trigger == MtkEintLevelHigh) {
    MmioWrite32 (Base + EINT_REG_SENS_SET, Bit);
  } else {
    MmioWrite32 (Base + EINT_REG_SENS_CLR, Bit);
  }

  MmioWrite32 (Base + EINT_REG_ACK, Bit);
  if (!WasMasked) {
    MmioWrite32 (Base + EINT_REG_MASK_CLR, Bit);
  }
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintSetDebounce (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  IN UINT32 Microseconds
  )
{
  EFI_STATUS Status;
  UINTN Base;
  UINTN Index;
  UINTN Shift;
  UINT32 ByteMask;
  UINT32 Encoded;
  UINT32 Sensitivity;
  UINT32 Bit;
  BOOLEAN WasMasked;

  Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  if (Line >= MTK_EINT_DEBOUNCE_LINE_COUNT) return EFI_UNSUPPORTED;

  Encoded = 0;
  if (Microseconds != 0) {
    for (Index = 0; Index < ARRAY_SIZE (mDebounceTimes); ++Index) {
      if (Microseconds <= mDebounceTimes[Index]) {
        Encoded = (UINT32)Index;
        break;
      }
    }
    if (Index == ARRAY_SIZE (mDebounceTimes)) return EFI_INVALID_PARAMETER;
  }

  Base = (UINTN)PcdGet64 (PcdMtkEintBaseAddress);
  Shift = (Line % 4U) * 8U;
  ByteMask = 0xFFU << Shift;
  Bit = MtkEintLineMask (Line);

  EfiAcquireLock (&mEintLock);
  Sensitivity = MmioRead32 (MtkEintPortAddress (Line, EINT_REG_SENS));
  if (Microseconds != 0 && (Sensitivity & Bit) == 0) {
    EfiReleaseLock (&mEintLock);
    return EFI_UNSUPPORTED;
  }
  WasMasked = (MmioRead32 (MtkEintPortAddress (Line, EINT_REG_MASK)) & Bit) != 0;
  if (!WasMasked) {
    MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_SET), Bit);
  }

  /* Clear the old debounce byte; zero disables debounce. */
  MmioWrite32 (Base + EINT_REG_DBNC_CLR + (Line / 4U) * 4U, ByteMask);
  if (Microseconds != 0) {
    /* Bit 0 enables, bits 4..6 select one of seven supported intervals.
       Bit 1 is the hardware reset strobe for the selected debounce cell. */
    MmioWrite32 (Base + EINT_REG_DBNC_SET + (Line / 4U) * 4U,
                 ((2U | (Encoded << 4) | 1U) << Shift));
    MicroSecondDelay (1);
  }
  if (!WasMasked) {
    MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_CLR), Bit);
  }
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

EFI_STATUS
EFIAPI
MtkEintDxeEntryPoint (
  IN EFI_HANDLE ImageHandle,
  IN EFI_SYSTEM_TABLE *SystemTable
  )
{
  EFI_STATUS Status;
  (VOID)ImageHandle;
  (VOID)SystemTable;

  if (PcdGet64 (PcdMtkEintBaseAddress) == 0) return EFI_UNSUPPORTED;

  EfiInitializeLock (&mEintLock, TPL_NOTIFY);

  /*
   * Match the MT6765 AP-domain initialization sequence: enable the AP EINT
   * domain and leave every AP line masked until a client explicitly configures
   * and unmasks it. The AP domain has 160 lines (five 32-bit ports).
   */
  {
    UINTN Line;
    UINTN Base = (UINTN)PcdGet64 (PcdMtkEintBaseAddress);
    for (Line = 0; Line < MTK_EINT_LINE_COUNT; Line += 32U) {
      MmioWrite32 (Base + EINT_REG_DOM_EN + ((Line / 32U) * sizeof (UINT32)), 0xFFFFFFFFU);
      MmioWrite32 (Base + EINT_REG_MASK_SET + ((Line / 32U) * sizeof (UINT32)), 0xFFFFFFFFU);
    }
  }

  mEintProtocol.Revision = 0x00010000U;
  mEintProtocol.Configure = MtkEintConfigure;
  mEintProtocol.Mask = MtkEintMaskLine;
  mEintProtocol.Unmask = MtkEintUnmaskLine;
  mEintProtocol.Acknowledge = MtkEintAcknowledgeLine;
  mEintProtocol.GetPending = MtkEintGetPending;
  mEintProtocol.SetDebounce = MtkEintSetDebounce;

  Status = gBS->InstallProtocolInterface (
                  &mEintHandle,
                  &gMtkEintProtocolGuid,
                  EFI_NATIVE_INTERFACE,
                  &mEintProtocol
                  );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_ERROR, "MtkEintDxe: protocol installation failed: %r\n", Status));
    return Status;
  }

  DEBUG ((DEBUG_INFO,
          "MtkEintDxe: AP EINT controller at 0x%lx, %u lines; dispatch disabled\n",
          PcdGet64 (PcdMtkEintBaseAddress), MTK_EINT_LINE_COUNT));
  return EFI_SUCCESS;
}
