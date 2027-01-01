#include <Library/MtkSpi3DmaCore.h>

MTK_SPI3_DMA_STATUS
MtkSpi3DmaValidateAddress(
  uint64_t DeviceAddress,
  uint32_t Length,
  MTK_SPI3_DMA_ADDRESS *Address
  )
{
  if ((Length == 0U) || (Address == 0)) {
    return MtkSpi3DmaStatusInvalidArgument;
  }

  if ((DeviceAddress > MTK_SPI3_DMA_ADDRESS_MAX) ||
      (((uint64_t)Length - UINT64_C(1)) >
       (MTK_SPI3_DMA_ADDRESS_MAX - DeviceAddress))) {
    return MtkSpi3DmaStatusAddressOutOfRange;
  }

  Address->Low = (uint32_t)(DeviceAddress & UINT64_C(0xFFFFFFFF));
  Address->High = (uint32_t)(DeviceAddress >> 32);
  return MtkSpi3DmaStatusOk;
}
