#ifndef MTK_SPI3_DMA_CORE_H_
#define MTK_SPI3_DMA_CORE_H_

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MTK_SPI3_DMA_ADDRESS_BITS 36U
#define MTK_SPI3_DMA_ADDRESS_MAX  ((UINT64_C(1) << MTK_SPI3_DMA_ADDRESS_BITS) - UINT64_C(1))
#define MTK_SPI3_DMA_PACKET_SIZE  1024U

typedef enum {
  MtkSpi3DmaStatusOk = 0,
  MtkSpi3DmaStatusInvalidArgument,
  MtkSpi3DmaStatusAddressOutOfRange
} MTK_SPI3_DMA_STATUS;

typedef struct {
  uint32_t Low;
  uint32_t High;
} MTK_SPI3_DMA_ADDRESS;

typedef struct {
  uint32_t TransferLength;
  uint32_t TxRemaining;
  uint32_t RxRemaining;
} MTK_SPI3_DMA_SEGMENT;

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

/*
 * Model one Linux MTK SPI DMA SG iteration. Zero means that direction has
 * no active SG segment. For a common TX/RX segment, the shorter remaining
 * length bounds the iteration. Lengths above one hardware packet are rounded
 * down to a whole packet multiple, matching mtk_spi_get_mult_delta().
 */
MTK_SPI3_DMA_STATUS
MtkSpi3DmaSelectSegment(
  uint32_t TxSegmentRemaining,
  uint32_t RxSegmentRemaining,
  MTK_SPI3_DMA_SEGMENT *Segment
  );

#ifdef __cplusplus
}
#endif

#endif
