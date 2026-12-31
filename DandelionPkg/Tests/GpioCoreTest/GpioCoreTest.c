#include <Uefi.h>
#include <Library/UefiLib.h>
#include "../..//Library/MtkGpioCoreLib/MtkGpioCore.h"

EFI_STATUS
EFIAPI
UefiMain (
  IN EFI_HANDLE ImageHandle,
  IN EFI_SYSTEM_TABLE *SystemTable
  )
{
  MTK_GPIO_REGISTER_FIELD Field;

  (VOID)ImageHandle;
  (VOID)SystemTable;

  if (MtkGpioResolveField (0U, MtkGpioFieldDirection, &Field) != 0 ||
      Field.Offset != 0x0000U || Field.Bit != 0U || Field.Width != 1U) {
    return EFI_COMPROMISED_DATA;
  }

  if (MtkGpioResolveField (33U, MtkGpioFieldInput, &Field) != 0 ||
      Field.Offset != 0x0210U || Field.Bit != 1U) {
    return EFI_COMPROMISED_DATA;
  }

  if (MtkGpioResolveField (174U, MtkGpioFieldMode, &Field) != 0 ||
      Field.Offset != 0x0450U || Field.Bit != 0U || Field.Width != 4U) {
    return EFI_COMPROMISED_DATA;
  }

  if (MtkGpioResolveField (178U, MtkGpioFieldOutput, &Field) != 0 ||
      Field.Offset != 0x0150U || Field.Bit != 18U) {
    return EFI_COMPROMISED_DATA;
  }

  if (MtkGpioResolveField (179U, MtkGpioFieldInput, &Field) == 0 ||
      MtkGpioResolveField (0U, (MTK_GPIO_FIELD)99, &Field) == 0 ||
      MtkGpioResolveField (0U, MtkGpioFieldInput, NULL) == 0) {
    return EFI_COMPROMISED_DATA;
  }

  Print (L"MT6765 GPIO field resolver: PASS\r\n");
  return EFI_SUCCESS;
}
