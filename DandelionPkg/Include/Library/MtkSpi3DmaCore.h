#ifndef MTK_SPI3_DMA_CORE_H_
#define MTK_SPI3_DMA_CORE_H_

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MTK_SPI3_DMA_ADDRESS_BITS 36U
#define MTK_SPI3_DMA_ADDRESS_MAX  ((UINT64_C(1) << MTK_SPI3_DMA_ADDRESS_BITS) - UINT64_C(1))

typedef enum {
  MtkSpi3DmaStatusOk = 0,
  MtkSpi3DmaStatusInvalidArgument,
  MtkSpi3DmaStatusAddressOutOfRange
} MTK_SPI3_DMA_STATUS;

typedef struct {
  uint32_t Low;
  uint32_t High;
} MTK_SPI3_DMA_ADDRESS;

/*
 * Validate the complete device-visible DMA interval and split its starting
 * address into the controller's low and upper register values.
 */
MTK_SPI3_DMA_STATUS
MtkSpi3DmaValidateAddress(
  uint64_t DeviceAddress,
  uint32_t Length,
  MTK_SPI3_DMA_ADDRESS *Address
  );

#ifdef __cplusplus
}
#endif

#endif
