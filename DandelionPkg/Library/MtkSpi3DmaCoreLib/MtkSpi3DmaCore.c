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

MTK_SPI3_DMA_STATUS
MtkSpi3DmaSelectSegment(
  uint32_t TxSegmentRemaining,
  uint32_t RxSegmentRemaining,
  MTK_SPI3_DMA_SEGMENT *Segment
  )
{
  uint32_t CommonLength;
  uint32_t TransferLength;

  if ((Segment == 0) ||
      ((TxSegmentRemaining == 0U) && (RxSegmentRemaining == 0U))) {
    return MtkSpi3DmaStatusInvalidArgument;
  }

  if ((TxSegmentRemaining != 0U) && (RxSegmentRemaining != 0U)) {
    CommonLength = (TxSegmentRemaining < RxSegmentRemaining) ?
                   TxSegmentRemaining : RxSegmentRemaining;
  } else {
    CommonLength = (TxSegmentRemaining != 0U) ?
                   TxSegmentRemaining : RxSegmentRemaining;
  }

  TransferLength = CommonLength;
  if (CommonLength > MTK_SPI3_DMA_PACKET_SIZE) {
    TransferLength -= CommonLength % MTK_SPI3_DMA_PACKET_SIZE;
  }
  if (TransferLength == 0U) {
    return MtkSpi3DmaStatusInvalidArgument;
  }

  Segment->TransferLength = TransferLength;
  Segment->TxRemaining = (TxSegmentRemaining > 0U) ?
                         TxSegmentRemaining - TransferLength : 0U;
  Segment->RxRemaining = (RxSegmentRemaining > 0U) ?
                         RxSegmentRemaining - TransferLength : 0U;
  return MtkSpi3DmaStatusOk;
}
