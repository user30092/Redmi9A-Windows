/** @file
  Pure MT6765 GPIO field resolver. No hardware access is performed.
**/
#include "MtkGpioCore.h"

int
MtkGpioResolveField (
  uint32_t Pin,
  MTK_GPIO_FIELD Field,
  MTK_GPIO_REGISTER_FIELD *Result
  )
{
  uint32_t Group;
  uint32_t Index;

  if ((Result == 0) || (Pin >= MTK_GPIO_PIN_COUNT)) {
    return -1;
  }

  Group = Pin / 32U;
  Index = Pin % 32U;

  switch (Field) {
    case MtkGpioFieldMode:
      Result->Offset = 0x0300U + (Pin / 8U) * MTK_GPIO_BANK_STRIDE;
      Result->Bit    = (uint8_t)((Pin % 8U) * 4U);
      Result->Width  = 4U;
      return 0;

    case MtkGpioFieldDirection:
      Result->Offset = 0x0000U + Group * MTK_GPIO_BANK_STRIDE;
      break;

    case MtkGpioFieldOutput:
      Result->Offset = 0x0100U + Group * MTK_GPIO_BANK_STRIDE;
      break;

    case MtkGpioFieldInput:
      Result->Offset = 0x0200U + Group * MTK_GPIO_BANK_STRIDE;
      break;

    default:
      return -1;
  }

  Result->Bit   = (uint8_t)Index;
  Result->Width = 1U;
  return 0;
}
