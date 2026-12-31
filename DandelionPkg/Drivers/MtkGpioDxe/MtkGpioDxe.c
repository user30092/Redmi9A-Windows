/** @file
  MT6765 GPIO DXE driver.

  Implements GPIO input/output, direction, pin mux and MT6765 IOCFG
  input-enable, Schmitt, bias and raw drive-strength configuration.
  EINT remains a separate controller and is not published by this driver.
**/
#include <Uefi.h>

#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiLib.h>

#include <Protocol/MtkGpio.h>
#include <Library/MtkPinctrlCoreLib.h>

#define GPIO_DIR_OFFSET       0x0000U
#define GPIO_DOUT_OFFSET      0x0100U
#define GPIO_DIN_OFFSET       0x0200U
#define GPIO_MODE_OFFSET      0x0300U
#define GPIO_BANK_STRIDE      0x0010U

STATIC EFI_HANDLE mGpioHandle = NULL;
STATIC EFI_LOCK   mGpioLock;
STATIC MTK_GPIO_PROTOCOL mGpioProtocol;

STATIC
EFI_STATUS
MtkGpioValidatePin (
  IN UINTN Pin
  )
{
  return (Pin < MTK_GPIO_PIN_COUNT) ? EFI_SUCCESS : EFI_INVALID_PARAMETER;
}


STATIC
UINTN
MtkIocfgBaseAddress (
  IN UINT8 Base
  )
{
  switch (Base) {
    case 1: return (UINTN)PcdGet64 (PcdMtkIocfgLtBaseAddress);
    case 2: return (UINTN)PcdGet64 (PcdMtkIocfgLmBaseAddress);
    case 3: return (UINTN)PcdGet64 (PcdMtkIocfgLbBaseAddress);
    case 4: return (UINTN)PcdGet64 (PcdMtkIocfgBlBaseAddress);
    case 5: return (UINTN)PcdGet64 (PcdMtkIocfgRrBaseAddress);
    case 6: return (UINTN)PcdGet64 (PcdMtkIocfgRbBaseAddress);
    case 7: return (UINTN)PcdGet64 (PcdMtkIocfgRtBaseAddress);
    default: return 0;
  }
}

STATIC
EFI_STATUS
MtkPinctrlReadField (
  IN UINTN Pin,
  IN MTK_PINCTRL_FIELD Field,
  OUT UINT32 *Value
  )
{
  MTK_PINCTRL_REGISTER_FIELD RegisterField;
  UINTN Base;
  UINT32 Mask;

  if (Value == NULL) return EFI_INVALID_PARAMETER;
  if (MtkPinctrlResolveField ((UINT32)Pin, Field, &RegisterField) != 0) return EFI_UNSUPPORTED;
  Base = MtkIocfgBaseAddress (RegisterField.Base);
  if (Base == 0) return EFI_UNSUPPORTED;
  Mask = ((1U << RegisterField.Width) - 1U) << RegisterField.Bit;
  EfiAcquireLock (&mGpioLock);
  *Value = (MmioRead32 (Base + RegisterField.Offset) & Mask) >> RegisterField.Bit;
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
MtkPinctrlWriteField (
  IN UINTN Pin,
  IN MTK_PINCTRL_FIELD Field,
  IN UINT32 Value
  )
{
  MTK_PINCTRL_REGISTER_FIELD RegisterField;
  UINTN Base;
  UINT32 Mask;
  UINT32 Register;

  if (MtkPinctrlResolveField ((UINT32)Pin, Field, &RegisterField) != 0) return EFI_UNSUPPORTED;
  if (Value >= (1U << RegisterField.Width)) return EFI_INVALID_PARAMETER;
  Base = MtkIocfgBaseAddress (RegisterField.Base);
  if (Base == 0) return EFI_UNSUPPORTED;
  Mask = ((1U << RegisterField.Width) - 1U) << RegisterField.Bit;
  EfiAcquireLock (&mGpioLock);
  Register = MmioRead32 (Base + RegisterField.Offset);
  Register = (Register & ~Mask) | ((Value << RegisterField.Bit) & Mask);
  MmioWrite32 (Base + RegisterField.Offset, Register);
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetInputEnable (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, OUT BOOLEAN *Enabled
  )
{
  UINT32 Value;
  EFI_STATUS Status;
  if (This != &mGpioProtocol || Enabled == NULL || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldIes, &Value);
  if (!EFI_ERROR (Status)) *Enabled = (Value != 0);
  return Status;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetInputEnable (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, IN BOOLEAN Enabled
  )
{
  if (This != &mGpioProtocol || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  return MtkPinctrlWriteField (Pin, MtkPinFieldIes, Enabled ? 1U : 0U);
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetSchmitt (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, OUT BOOLEAN *Enabled
  )
{
  UINT32 Value;
  EFI_STATUS Status;
  if (This != &mGpioProtocol || Enabled == NULL || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldSmt, &Value);
  if (!EFI_ERROR (Status)) *Enabled = (Value != 0);
  return Status;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetSchmitt (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, IN BOOLEAN Enabled
  )
{
  if (This != &mGpioProtocol || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  return MtkPinctrlWriteField (Pin, MtkPinFieldSmt, Enabled ? 1U : 0U);
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetDriveStrengthRaw (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, OUT UINT8 *Value
  )
{
  UINT32 FieldValue;
  EFI_STATUS Status;
  if (This != &mGpioProtocol || Value == NULL || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldDrive, &FieldValue);
  if (!EFI_ERROR (Status)) *Value = (UINT8)FieldValue;
  return Status;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetDriveStrengthRaw (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin, IN UINT8 Value
  )
{
  if (This != &mGpioProtocol || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  return MtkPinctrlWriteField (Pin, MtkPinFieldDrive, Value);
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetBias (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin,
  OUT MTK_GPIO_BIAS *Bias, OUT UINT8 *Resistance
  )
{
  UINT32 Pu, Pd, Pupd, R0, R1;
  EFI_STATUS Status;
  if (This != &mGpioProtocol || Bias == NULL || Resistance == NULL || EFI_ERROR (MtkGpioValidatePin (Pin))) return EFI_INVALID_PARAMETER;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldPu, &Pu);
  if (!EFI_ERROR (Status)) {
    Status = MtkPinctrlReadField (Pin, MtkPinFieldPd, &Pd);
    if (EFI_ERROR (Status)) return Status;
    if (Pu && Pd) return EFI_COMPROMISED_DATA;
    *Bias = Pu ? MtkGpioBiasPullUp : (Pd ? MtkGpioBiasPullDown : MtkGpioBiasDisabled);
    *Resistance = 0;
    return EFI_SUCCESS;
  }
  Status = MtkPinctrlReadField (Pin, MtkPinFieldPupd, &Pupd);
  if (EFI_ERROR (Status)) return Status;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldR0, &R0);
  if (EFI_ERROR (Status)) return Status;
  Status = MtkPinctrlReadField (Pin, MtkPinFieldR1, &R1);
  if (EFI_ERROR (Status)) return Status;
  *Bias = ((R0 | R1) == 0) ? MtkGpioBiasDisabled : (Pupd ? MtkGpioBiasPullDown : MtkGpioBiasPullUp);
  *Resistance = (UINT8)(R0 | (R1 << 1));
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetBias (
  IN MTK_GPIO_PROTOCOL *This, IN UINTN Pin,
  IN MTK_GPIO_BIAS Bias, IN UINT8 Resistance
  )
{
  EFI_STATUS Status;
  MTK_PINCTRL_REGISTER_FIELD Field;
  if (This != &mGpioProtocol || EFI_ERROR (MtkGpioValidatePin (Pin)) ||
      (Bias != MtkGpioBiasDisabled && Bias != MtkGpioBiasPullUp && Bias != MtkGpioBiasPullDown) ||
      Resistance > 3U) return EFI_INVALID_PARAMETER;
  if (MtkPinctrlResolveField ((UINT32)Pin, MtkPinFieldPu, &Field) == 0 &&
      MtkPinctrlResolveField ((UINT32)Pin, MtkPinFieldPd, &Field) == 0) {
    Status = MtkPinctrlWriteField (Pin, MtkPinFieldPu, 0U);
    if (EFI_ERROR (Status)) return Status;
    Status = MtkPinctrlWriteField (Pin, MtkPinFieldPd, 0U);
    if (EFI_ERROR (Status)) return Status;
    if (Bias == MtkGpioBiasPullUp) return MtkPinctrlWriteField (Pin, MtkPinFieldPu, 1U);
    if (Bias == MtkGpioBiasPullDown) return MtkPinctrlWriteField (Pin, MtkPinFieldPd, 1U);
    return EFI_SUCCESS;
  }
  if (MtkPinctrlResolveField ((UINT32)Pin, MtkPinFieldPupd, &Field) != 0 ||
      MtkPinctrlResolveField ((UINT32)Pin, MtkPinFieldR0, &Field) != 0 ||
      MtkPinctrlResolveField ((UINT32)Pin, MtkPinFieldR1, &Field) != 0) return EFI_UNSUPPORTED;
  if (Bias != MtkGpioBiasDisabled && Resistance == 0U) return EFI_INVALID_PARAMETER;
  Status = MtkPinctrlWriteField (Pin, MtkPinFieldR0, 0U);
  if (EFI_ERROR (Status)) return Status;
  Status = MtkPinctrlWriteField (Pin, MtkPinFieldR1, 0U);
  if (EFI_ERROR (Status)) return Status;
  Status = MtkPinctrlWriteField (Pin, MtkPinFieldPupd, Bias == MtkGpioBiasPullDown ? 1U : 0U);
  if (EFI_ERROR (Status) || Bias == MtkGpioBiasDisabled) return Status;
  Status = MtkPinctrlWriteField (Pin, MtkPinFieldR0, Resistance & 1U);
  if (EFI_ERROR (Status)) return Status;
  return MtkPinctrlWriteField (Pin, MtkPinFieldR1, (Resistance >> 1) & 1U);
}


STATIC
UINTN
MtkGpioRegisterAddress (
  IN UINTN Offset
  )
{
  return (UINTN)PcdGet64 (PcdMtkGpioBaseAddress) + Offset;
}

STATIC
UINT32
MtkGpioReadField (
  IN UINTN Address,
  IN UINT32 Mask,
  IN UINTN Shift
  )
{
  return (MmioRead32 (Address) & Mask) >> Shift;
}

STATIC
VOID
MtkGpioWriteField (
  IN UINTN Address,
  IN UINT32 Mask,
  IN UINTN Shift,
  IN UINT32 Value
  )
{
  UINT32 Register;

  Register = MmioRead32 (Address);
  Register = (Register & ~Mask) | ((Value << Shift) & Mask);
  MmioWrite32 (Address, Register);
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGet (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT BOOLEAN *Value
  )
{
  UINTN Address;
  UINT32 Bit;

  if ((This != &mGpioProtocol) || (Value == NULL)) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_DIN_OFFSET + (Pin / 32U) * GPIO_BANK_STRIDE);
  Bit = (UINT32)1U << (Pin % 32U);
  EfiAcquireLock (&mGpioLock);
  *Value = (MmioRead32 (Address) & Bit) != 0;
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSet (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN BOOLEAN Value
  )
{
  UINTN Address;
  UINT32 Bit;

  if (This != &mGpioProtocol) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_DOUT_OFFSET + (Pin / 32U) * GPIO_BANK_STRIDE);
  Bit = (UINT32)1U << (Pin % 32U);
  EfiAcquireLock (&mGpioLock);
  MtkGpioWriteField (Address, Bit, Pin % 32U, Value ? 1U : 0U);
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetDirection (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT MTK_GPIO_DIRECTION *Direction
  )
{
  UINTN Address;
  UINT32 Bit;

  if ((This != &mGpioProtocol) || (Direction == NULL)) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_DIR_OFFSET + (Pin / 32U) * GPIO_BANK_STRIDE);
  Bit = (UINT32)1U << (Pin % 32U);
  EfiAcquireLock (&mGpioLock);
  *Direction = ((MmioRead32 (Address) & Bit) != 0)
                 ? MtkGpioDirectionOutput : MtkGpioDirectionInput;
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetDirection (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN MTK_GPIO_DIRECTION Direction
  )
{
  UINTN Address;
  UINT32 Bit;

  if ((This != &mGpioProtocol) ||
      (Direction != MtkGpioDirectionInput && Direction != MtkGpioDirectionOutput)) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_DIR_OFFSET + (Pin / 32U) * GPIO_BANK_STRIDE);
  Bit = (UINT32)1U << (Pin % 32U);
  EfiAcquireLock (&mGpioLock);
  MtkGpioWriteField (Address, Bit, Pin % 32U,
                     Direction == MtkGpioDirectionOutput ? 1U : 0U);
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioGetMode (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT UINT8 *Mode
  )
{
  UINTN Address;
  UINTN Shift;
  UINT32 Mask;

  if ((This != &mGpioProtocol) || (Mode == NULL)) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_MODE_OFFSET + (Pin / 8U) * GPIO_BANK_STRIDE);
  Shift = (Pin % 8U) * 4U;
  Mask = 0xFU << Shift;
  EfiAcquireLock (&mGpioLock);
  *Mode = (UINT8)MtkGpioReadField (Address, Mask, Shift);
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
EFIAPI
MtkGpioSetMode (
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN UINT8 Mode
  )
{
  UINTN Address;
  UINTN Shift;
  UINT32 Mask;

  if ((This != &mGpioProtocol) || (Mode > MTK_GPIO_MODE_MAX)) {
    return EFI_INVALID_PARAMETER;
  }
  if (EFI_ERROR (MtkGpioValidatePin (Pin))) {
    return EFI_INVALID_PARAMETER;
  }

  Address = MtkGpioRegisterAddress (GPIO_MODE_OFFSET + (Pin / 8U) * GPIO_BANK_STRIDE);
  Shift = (Pin % 8U) * 4U;
  Mask = 0xFU << Shift;
  EfiAcquireLock (&mGpioLock);
  MtkGpioWriteField (Address, Mask, Shift, Mode);
  EfiReleaseLock (&mGpioLock);
  return EFI_SUCCESS;
}

EFI_STATUS
EFIAPI
MtkGpioDxeEntryPoint (
  IN EFI_HANDLE ImageHandle,
  IN EFI_SYSTEM_TABLE *SystemTable
  )
{
  EFI_STATUS Status;

  (VOID)SystemTable;

  if (PcdGet64 (PcdMtkGpioBaseAddress) == 0) {
    return EFI_UNSUPPORTED;
  }

  EfiInitializeLock (&mGpioLock, TPL_NOTIFY);
  mGpioProtocol.Revision = 0x00020000U;
  mGpioProtocol.Get = MtkGpioGet;
  mGpioProtocol.Set = MtkGpioSet;
  mGpioProtocol.GetDirection = MtkGpioGetDirection;
  mGpioProtocol.SetDirection = MtkGpioSetDirection;
  mGpioProtocol.GetMode = MtkGpioGetMode;
  mGpioProtocol.SetMode = MtkGpioSetMode;
  mGpioProtocol.GetInputEnable = MtkGpioGetInputEnable;
  mGpioProtocol.SetInputEnable = MtkGpioSetInputEnable;
  mGpioProtocol.GetSchmitt = MtkGpioGetSchmitt;
  mGpioProtocol.SetSchmitt = MtkGpioSetSchmitt;
  mGpioProtocol.GetDriveStrengthRaw = MtkGpioGetDriveStrengthRaw;
  mGpioProtocol.SetDriveStrengthRaw = MtkGpioSetDriveStrengthRaw;
  mGpioProtocol.GetBias = MtkGpioGetBias;
  mGpioProtocol.SetBias = MtkGpioSetBias;

  Status = gBS->InstallProtocolInterface (
                  &mGpioHandle,
                  &gMtkGpioProtocolGuid,
                  EFI_NATIVE_INTERFACE,
                  &mGpioProtocol
                  );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_ERROR, "MtkGpioDxe: protocol installation failed: %r\n", Status));
    return Status;
  }

  DEBUG ((DEBUG_INFO, "MtkGpioDxe: published %u GPIOs at 0x%lx\n",
          MTK_GPIO_PIN_COUNT, PcdGet64 (PcdMtkGpioBaseAddress)));
  return EFI_SUCCESS;
}
