/** @file
  MT6765 GPIO register-field mapping core.

  This module performs no MMIO. It only resolves fields documented by the
  dandelion Linux pinctrl source, allowing host-side tests before any hardware
  access is enabled.
**/
#ifndef MTK_GPIO_CORE_H_
#define MTK_GPIO_CORE_H_

#include <stdint.h>

#define MTK_GPIO_PIN_COUNT 179U
#define MTK_GPIO_BANK_STRIDE 0x10U

typedef enum {
  MtkGpioFieldMode = 0,
  MtkGpioFieldDirection,
  MtkGpioFieldOutput,
  MtkGpioFieldInput
} MTK_GPIO_FIELD;

typedef struct {
  uint32_t Offset;
  uint8_t  Bit;
  uint8_t  Width;
} MTK_GPIO_REGISTER_FIELD;

/** Resolve a pin field to an offset relative to GPIO base 0x10005000. */
int
MtkGpioResolveField(
  uint32_t Pin,
  MTK_GPIO_FIELD Field,
  MTK_GPIO_REGISTER_FIELD *Result
  );

#endif
