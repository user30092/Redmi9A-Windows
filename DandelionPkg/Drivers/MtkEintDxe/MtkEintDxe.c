/** @file
  MT6765 AP EINT DXE driver.

  Implements the 160-line AP EINT controller and routes its parent GIC SPI
  through EFI_HARDWARE_INTERRUPT_PROTOCOL. Register offsets and debounce
  behavior follow the dandelion MT6765 Linux EINT implementation.
**/
#include <Uefi.h>
#include <Protocol/HardwareInterrupt.h>
#include <Protocol/MtkEint.h>
#include <Protocol/MtkGpio.h>
#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/TimerLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiLib.h>

#define EINT_REG_STAT       0x000U
#define EINT_REG_ACK        0x040U
#define EINT_REG_MASK       0x080U
#define EINT_REG_MASK_SET   0x0C0U
#define EINT_REG_MASK_CLR   0x100U
#define EINT_REG_SENS       0x140U
#define EINT_REG_SENS_SET   0x180U
#define EINT_REG_SENS_CLR   0x1C0U
#define EINT_REG_SOFT_SET   0x240U
#define EINT_REG_SOFT_CLR   0x280U
#define EINT_REG_POL_SET    0x340U
#define EINT_REG_POL_CLR    0x380U
#define EINT_REG_DOM_EN     0x400U
#define EINT_REG_DBNC_CTRL  0x500U
#define EINT_REG_DBNC_SET   0x600U
#define EINT_REG_DBNC_CLR   0x700U

#define GPIO_DIN_OFFSET     0x200U
#define GPIO_BANK_STRIDE    0x010U
#define EINT_PORT_COUNT     (MTK_EINT_LINE_COUNT / 32U)
#define EINT_LINE_MASK(Line) ((UINT32)1U << ((Line) % 32U))

STATIC EFI_HANDLE mEintHandle;
STATIC EFI_LOCK mEintLock;
STATIC MTK_EINT_PROTOCOL mEintProtocol;
STATIC EFI_HARDWARE_INTERRUPT_PROTOCOL *mHardwareInterrupt;
STATIC MTK_GPIO_PROTOCOL *mGpioProtocol;
STATIC volatile BOOLEAN mEintEnabled[MTK_EINT_LINE_COUNT];
STATIC BOOLEAN mDualEdge[MTK_EINT_LINE_COUNT];
STATIC MTK_EINT_HANDLER mEintHandlers[MTK_EINT_LINE_COUNT];
STATIC VOID *mEintContexts[MTK_EINT_LINE_COUNT];

STATIC CONST UINT32 mDebounceTimes[] = {
  500U, 1000U, 16000U, 32000U, 64000U, 128000U, 256000U
};

STATIC
UINTN
MtkEintBase (
  VOID
  )
{
  return (UINTN)PcdGet64 (PcdMtkEintBaseAddress);
}

STATIC
UINTN
MtkEintPortAddress (
  IN UINTN Line,
  IN UINTN RegisterOffset
  )
{
  return MtkEintBase () + RegisterOffset + ((Line / 32U) * sizeof (UINT32));
}

STATIC
UINTN
MtkEintGpioPin (
  IN UINTN Line
  )
{
  if (Line <= 112U) return Line;
  switch (Line) {
    case 144U: return 180U;
    case 145U: return 181U;
    case 147U: return 182U;
    case 151U: return 179U;
    default: return MAX_UINTN;
  }
}

STATIC
EFI_STATUS
MtkEintValidate (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  if (This != &mEintProtocol || Line >= MTK_EINT_LINE_COUNT) {
    return EFI_INVALID_PARAMETER;
  }
  if (MtkEintGpioPin (Line) == MAX_UINTN) {
    return EFI_UNSUPPORTED;
  }
  if (MtkEintBase () == 0 || PcdGet64 (PcdMtkGpioBaseAddress) == 0) {
    return EFI_UNSUPPORTED;
  }
  return EFI_SUCCESS;
}

/* Read the GPIO input register directly: this helper is also used in IRQ context. */
STATIC
BOOLEAN
MtkEintReadGpioLevel (
  IN UINTN Line
  )
{
  UINTN Pin;
  UINTN Address;
  UINT32 Bit;

  Pin = MtkEintGpioPin (Line);
  if (Pin == MAX_UINTN) return FALSE;
  Address = (UINTN)PcdGet64 (PcdMtkGpioBaseAddress) +
            GPIO_DIN_OFFSET + ((Pin / 32U) * GPIO_BANK_STRIDE);
  Bit = (UINT32)1U << (Pin % 32U);
  return (MmioRead32 (Address) & Bit) != 0;
}

/*
 * MTK dual-edge emulation: program the polarity opposite to the current
 * level, then resample until stable. The bounded retry prevents a noisy or
 * floating input from trapping the CPU in interrupt context.
 */
STATIC
BOOLEAN
MtkEintFlipEdge (
  IN UINTN Line
  )
{
  UINTN Attempt;
  UINTN Port;
  UINT32 Bit;
  BOOLEAN StartLevel;
  BOOLEAN CurrentLevel;
  UINTN PolarityOffset;

  Port = MtkEintBase () + ((Line / 32U) * sizeof (UINT32));
  Bit = EINT_LINE_MASK (Line);
  CurrentLevel = MtkEintReadGpioLevel (Line);

  for (Attempt = 0; Attempt < 16U; ++Attempt) {
    StartLevel = CurrentLevel;
    PolarityOffset = StartLevel ? EINT_REG_POL_CLR : EINT_REG_POL_SET;
    MmioWrite32 (Port + PolarityOffset, Bit);
    CurrentLevel = MtkEintReadGpioLevel (Line);
    if (StartLevel == CurrentLevel) {
      return StartLevel;
    }
  }

  return CurrentLevel;
}

STATIC
VOID
MtkEintDebounceProcess (
  IN UINTN Line
  )
{
  UINTN Shift;
  UINTN Offset;
  UINT32 Control;
  UINT32 EnableBit;

  if (Line >= MTK_EINT_DEBOUNCE_LINE_COUNT) {
    return;
  }

  Shift = (Line % 4U) * 8U;
  Offset = (Line / 4U) * sizeof (UINT32);
  Control = MmioRead32 (MtkEintBase () + EINT_REG_DBNC_CTRL + Offset);
  EnableBit = 1U << Shift;
  if ((Control & EnableBit) != 0) {
    MmioWrite32 (MtkEintBase () + EINT_REG_DBNC_SET + Offset, 2U << Shift);
  }
}

STATIC
VOID
EFIAPI
MtkEintInterruptHandler (
  IN HARDWARE_INTERRUPT_SOURCE Source,
  IN EFI_SYSTEM_CONTEXT SystemContext
  )
{
  UINTN Port;
  UINTN BitIndex;
  UINTN Line;
  UINT32 Pending;
  UINT32 Bit;
  BOOLEAN StartLevel;
  BOOLEAN CurrentLevel;
  MTK_EINT_HANDLER Handler;
  VOID *Context;

  (VOID)SystemContext;
  if (Source != PcdGet32 (PcdMtkEintInterruptId)) {
    return;
  }

  for (Port = 0; Port < EINT_PORT_COUNT; ++Port) {
    Pending = MmioRead32 (MtkEintBase () + EINT_REG_STAT + (Port * sizeof (UINT32)));
    for (BitIndex = 0; BitIndex < 32U; ++BitIndex) {
      Bit = (UINT32)1U << BitIndex;
      if ((Pending & Bit) == 0) {
        continue;
      }

      Line = (Port * 32U) + BitIndex;
      if (Line >= MTK_EINT_LINE_COUNT || !mEintEnabled[Line]) {
        MmioWrite32 (MtkEintBase () + EINT_REG_ACK + (Port * sizeof (UINT32)), Bit);
        continue;
      }

      if (mDualEdge[Line]) {
        MmioWrite32 (MtkEintBase () + EINT_REG_SOFT_CLR + (Port * sizeof (UINT32)), Bit);
        StartLevel = MtkEintReadGpioLevel (Line);
      } else {
        StartLevel = FALSE;
      }

      /* Match the Linux flow: mask and acknowledge before dispatching the child. */
      MmioWrite32 (MtkEintBase () + EINT_REG_MASK_SET + (Port * sizeof (UINT32)), Bit);
      MmioWrite32 (MtkEintBase () + EINT_REG_ACK + (Port * sizeof (UINT32)), Bit);

      Handler = mEintHandlers[Line];
      Context = mEintContexts[Line];
      if (Handler != NULL) {
        Handler (Line, MtkEintReadGpioLevel (Line), Context);
      }

      MtkEintDebounceProcess (Line);

      if (mDualEdge[Line]) {
        CurrentLevel = MtkEintFlipEdge (Line);
        if (StartLevel != CurrentLevel) {
          MmioWrite32 (MtkEintBase () + EINT_REG_SOFT_SET + (Port * sizeof (UINT32)), Bit);
        }
      }

      if (mEintEnabled[Line]) {
        MmioWrite32 (MtkEintBase () + EINT_REG_MASK_CLR + (Port * sizeof (UINT32)), Bit);
        if (mDualEdge[Line]) {
          MtkEintFlipEdge (Line);
        }
      }
    }
  }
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
  mEintEnabled[Line] = FALSE;
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_SET), EINT_LINE_MASK (Line));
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
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_ACK), EINT_LINE_MASK (Line));
  mEintEnabled[Line] = TRUE;
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_CLR), EINT_LINE_MASK (Line));
  if (mDualEdge[Line]) {
    MtkEintFlipEdge (Line);
  }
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
  MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_ACK), EINT_LINE_MASK (Line));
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
              EINT_LINE_MASK (Line)) != 0;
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

  if (Trigger > MtkEintEdgeBoth) return EFI_INVALID_PARAMETER;
  Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;

  /* AP EINT line N is wired to GPIO N on this MT6765 pin table. */
  {
    UINTN Pin = MtkEintGpioPin (Line);
    /*
     * EINT 0..112 are GPIO0..112. EINT144/145/147/151 are the four
     * dedicated EINT-only pads GPIO180/181/182/179; those pads have no
     * general GPIO mux/IES fields in the MT6765 pinctrl table.
     */
    if (Pin < MTK_GPIO_PIN_COUNT) {
      Status = mGpioProtocol->SetMode (mGpioProtocol, Pin, 0);
      if (EFI_ERROR (Status)) return Status;
      Status = mGpioProtocol->SetDirection (mGpioProtocol, Pin, MtkGpioDirectionInput);
      if (EFI_ERROR (Status)) return Status;
      Status = mGpioProtocol->SetInputEnable (mGpioProtocol, Pin, TRUE);
      if (EFI_ERROR (Status)) return Status;
    }
  }

  Base = MtkEintPortAddress (Line, 0);
  Bit = EINT_LINE_MASK (Line);
  EfiAcquireLock (&mEintLock);

  WasMasked = (MmioRead32 (Base + EINT_REG_MASK) & Bit) != 0;
  MmioWrite32 (Base + EINT_REG_MASK_SET, Bit);

  if (Trigger == MtkEintLevelLow || Trigger == MtkEintEdgeFalling) {
    MmioWrite32 (Base + EINT_REG_POL_CLR, Bit);
  } else if (Trigger != MtkEintEdgeBoth) {
    MmioWrite32 (Base + EINT_REG_POL_SET, Bit);
  }

  if (Trigger == MtkEintLevelLow || Trigger == MtkEintLevelHigh) {
    MmioWrite32 (Base + EINT_REG_SENS_SET, Bit);
  } else {
    MmioWrite32 (Base + EINT_REG_SENS_CLR, Bit);
  }

  mDualEdge[Line] = (Trigger == MtkEintEdgeBoth);
  if (mDualEdge[Line]) {
    MtkEintFlipEdge (Line);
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
  UINTN Shift;
  UINTN Offset;
  UINTN Index;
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

  Shift = (Line % 4U) * 8U;
  Offset = (Line / 4U) * sizeof (UINT32);
  ByteMask = 0xFFU << Shift;
  Bit = EINT_LINE_MASK (Line);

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

  MmioWrite32 (MtkEintBase () + EINT_REG_DBNC_CLR + Offset, ByteMask);
  if (Microseconds != 0) {
    MmioWrite32 (MtkEintBase () + EINT_REG_DBNC_SET + Offset,
                 ((2U | (Encoded << 4) | 1U) << Shift));
    MicroSecondDelay (1);
  }

  if (!WasMasked) {
    MmioWrite32 (MtkEintPortAddress (Line, EINT_REG_MASK_CLR), Bit);
  }
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintRegisterHandler (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  IN MTK_EINT_HANDLER Handler,
  IN VOID *Context
  )
{
  EFI_STATUS Status;
  if (Handler == NULL) return EFI_INVALID_PARAMETER;
  Status = MtkEintValidate (This, Line);
  if (EFI_ERROR (Status)) return Status;
  Status = MtkEintMaskLine (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  mEintHandlers[Line] = Handler;
  mEintContexts[Line] = Context;
  EfiReleaseLock (&mEintLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkEintUnregisterHandler (
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  )
{
  EFI_STATUS Status = MtkEintMaskLine (This, Line);
  if (EFI_ERROR (Status)) return Status;
  EfiAcquireLock (&mEintLock);
  mEintHandlers[Line] = NULL;
  mEintContexts[Line] = NULL;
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
  UINTN Line;
  UINTN Base;
  HARDWARE_INTERRUPT_SOURCE InterruptId;

  (VOID)ImageHandle;
  (VOID)SystemTable;

  if (MtkEintBase () == 0 || PcdGet64 (PcdMtkGpioBaseAddress) == 0) {
    return EFI_UNSUPPORTED;
  }

  Status = gBS->LocateProtocol (&gHardwareInterruptProtocolGuid, NULL, (VOID **)&mHardwareInterrupt);
  if (EFI_ERROR (Status)) return Status;
  Status = gBS->LocateProtocol (&gMtkGpioProtocolGuid, NULL, (VOID **)&mGpioProtocol);
  if (EFI_ERROR (Status)) return Status;

  EfiInitializeLock (&mEintLock, TPL_NOTIFY);
  Base = MtkEintBase ();

  /* Enable AP EINT domain and leave every line masked until a client unmasks it. */
  for (Line = 0; Line < MTK_EINT_LINE_COUNT; Line += 32U) {
    MmioWrite32 (Base + EINT_REG_DOM_EN + ((Line / 32U) * sizeof (UINT32)), 0xFFFFFFFFU);
    MmioWrite32 (Base + EINT_REG_MASK_SET + ((Line / 32U) * sizeof (UINT32)), 0xFFFFFFFFU);
    MmioWrite32 (Base + EINT_REG_ACK + ((Line / 32U) * sizeof (UINT32)), 0xFFFFFFFFU);
  }

  mEintProtocol.Revision = 0x00020000U;
  mEintProtocol.Configure = MtkEintConfigure;
  mEintProtocol.Mask = MtkEintMaskLine;
  mEintProtocol.Unmask = MtkEintUnmaskLine;
  mEintProtocol.Acknowledge = MtkEintAcknowledgeLine;
  mEintProtocol.GetPending = MtkEintGetPending;
  mEintProtocol.SetDebounce = MtkEintSetDebounce;
  mEintProtocol.RegisterHandler = MtkEintRegisterHandler;
  mEintProtocol.UnregisterHandler = MtkEintUnregisterHandler;

  InterruptId = (HARDWARE_INTERRUPT_SOURCE)PcdGet32 (PcdMtkEintInterruptId);
  Status = mHardwareInterrupt->RegisterInterruptSource (
                                mHardwareInterrupt,
                                InterruptId,
                                MtkEintInterruptHandler
                                );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_ERROR, "MtkEintDxe: GIC handler registration failed: %r\n", Status));
    return Status;
  }

  Status = gBS->InstallProtocolInterface (
                  &mEintHandle,
                  &gMtkEintProtocolGuid,
                  EFI_NATIVE_INTERFACE,
                  &mEintProtocol
                  );
  if (EFI_ERROR (Status)) {
    mHardwareInterrupt->RegisterInterruptSource (mHardwareInterrupt, InterruptId, NULL);
    DEBUG ((DEBUG_ERROR, "MtkEintDxe: protocol installation failed: %r\n", Status));
    return Status;
  }

  Status = mHardwareInterrupt->EnableInterruptSource (mHardwareInterrupt, InterruptId);
  if (EFI_ERROR (Status)) {
    gBS->UninstallProtocolInterface (mEintHandle, &gMtkEintProtocolGuid, &mEintProtocol);
    mHardwareInterrupt->RegisterInterruptSource (mHardwareInterrupt, InterruptId, NULL);
    DEBUG ((DEBUG_ERROR, "MtkEintDxe: GIC source enable failed: %r\n", Status));
    return Status;
  }

  DEBUG ((DEBUG_INFO,
          "MtkEintDxe: AP EINT at 0x%lx, %u lines, GIC SPI %u enabled\n",
          (UINT64)Base, MTK_EINT_LINE_COUNT, (UINT32)InterruptId));
  return EFI_SUCCESS;
}
