#include <assert.h>
#include <stdio.h>
#include "MtkGpioCore.h"

int main(void) {
  MTK_GPIO_REGISTER_FIELD f;

  assert(MtkGpioResolveField(0U, MtkGpioFieldDirection, &f) == 0);
  assert(f.Offset == 0x0000U && f.Bit == 0U && f.Width == 1U);

  assert(MtkGpioResolveField(33U, MtkGpioFieldInput, &f) == 0);
  assert(f.Offset == 0x0210U && f.Bit == 1U && f.Width == 1U);

  assert(MtkGpioResolveField(174U, MtkGpioFieldMode, &f) == 0);
  assert(f.Offset == 0x0450U && f.Bit == 24U && f.Width == 4U);

  assert(MtkGpioResolveField(178U, MtkGpioFieldOutput, &f) == 0);
  assert(f.Offset == 0x0150U && f.Bit == 18U && f.Width == 1U);

  assert(MtkGpioResolveField(179U, MtkGpioFieldInput, &f) != 0);
  assert(MtkGpioResolveField(0U, (MTK_GPIO_FIELD)99, &f) != 0);
  assert(MtkGpioResolveField(0U, MtkGpioFieldInput, 0) != 0);

  puts("MT6765 GPIO field resolver: PASS");
  return 0;
}
