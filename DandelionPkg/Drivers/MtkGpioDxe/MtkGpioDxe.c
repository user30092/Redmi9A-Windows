/** @file
  MT6765 GPIO DXE driver.

  Implements GPIO input/output, direction and pin mux using the MT6765
  GPIO register windows described by the dandelion Linux pinctrl source.
  It intentionally does not touch IOCFG pull/drive registers or EINT.
**/
#include <Uefi.h>

#include <Library/DebugLib.h>
#include <Library/EfiLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiLib.h>

#include <Protocol/MtkGpio.h>

#define GPIO_DIR_OFFSET       0x0000U
#define GPIO_DOUT_OFFSET      0x0100U
#define GPIO_DIN_OFFSET       0x0200U
#define GPIO_MODE_OFFSET      0x0300U
#define GPIO_BANK_STRIDE      0x0010U

STATIC EFI_HANDLE mGpioHandle = NULL;
STATIC EFI_LOCK   mGpioLock;
STATIC MTK_GPIO_PROTOCOL mGpioProtocol;

EFI_GUID gMtkGpioProtocolGuid = MTK_GPIO_PROTOCOL_GUID;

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
  mGpioProtocol.Revision = 0x00010000U;
  mGpioProtocol.Get = MtkGpioGet;
  mGpioProtocol.Set = MtkGpioSet;
  mGpioProtocol.GetDirection = MtkGpioGetDirection;
  mGpioProtocol.SetDirection = MtkGpioSetDirection;
  mGpioProtocol.GetMode = MtkGpioGetMode;
  mGpioProtocol.SetMode = MtkGpioSetMode;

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
