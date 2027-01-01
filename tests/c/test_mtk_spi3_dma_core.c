#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include "MtkSpi3DmaCore.h"

static void
TestZeroLengthAndNullOutput(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(0U, 0U, &Address) ==
         MtkSpi3DmaStatusInvalidArgument);
  assert(MtkSpi3DmaValidateAddress(0U, 1U, NULL) ==
         MtkSpi3DmaStatusInvalidArgument);
}

static void
Test32BitBoundary(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(UINT64_C(0xFFFFFFFF), 1U, &Address) ==
         MtkSpi3DmaStatusOk);
  assert(Address.Low == UINT32_C(0xFFFFFFFF));
  assert(Address.High == 0U);
}

static void
TestUpperAddressBits(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(UINT64_C(0x100000000), 64U, &Address) ==
         MtkSpi3DmaStatusOk);
  assert(Address.Low == 0U);
  assert(Address.High == 1U);
}

static void
TestLastValid36BitByte(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(MTK_SPI3_DMA_ADDRESS_MAX, 1U, &Address) ==
         MtkSpi3DmaStatusOk);
  assert(Address.Low == UINT32_MAX);
  assert(Address.High == 0xFU);
}

static void
TestCrossing36BitLimit(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(MTK_SPI3_DMA_ADDRESS_MAX, 2U, &Address) ==
         MtkSpi3DmaStatusAddressOutOfRange);
  assert(MtkSpi3DmaValidateAddress(UINT64_C(0xFFFFFFFFE), 3U, &Address) ==
         MtkSpi3DmaStatusAddressOutOfRange);
}

static void
TestOutOfRangeAndOverflowValues(void)
{
  MTK_SPI3_DMA_ADDRESS Address;
  assert(MtkSpi3DmaValidateAddress(UINT64_C(0x1000000000), 1U, &Address) ==
         MtkSpi3DmaStatusAddressOutOfRange);
  assert(MtkSpi3DmaValidateAddress(UINT64_MAX, UINT32_MAX, &Address) ==
         MtkSpi3DmaStatusAddressOutOfRange);
}

int
main(void)
{
  TestZeroLengthAndNullOutput();
  Test32BitBoundary();
  TestUpperAddressBits();
  TestLastValid36BitByte();
  TestCrossing36BitLimit();
  TestOutOfRangeAndOverflowValues();
  puts("MT6765 SPI3 DMA core tests passed");
  return 0;
}
