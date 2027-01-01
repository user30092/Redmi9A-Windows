#include <Uefi.h>
#include <Library/MtkSpi3DmaCore.h>

EFI_STATUS
EFIAPI
Spi3DmaCoreBuildTestEntry(
  IN EFI_HANDLE ImageHandle,
  IN EFI_SYSTEM_TABLE *SystemTable
  )
{
  MTK_SPI3_DMA_ADDRESS Address;

  (VOID)ImageHandle;
  (VOID)SystemTable;

  return (MtkSpi3DmaValidateAddress(MTK_SPI3_DMA_ADDRESS_MAX, 1U, &Address) ==
          MtkSpi3DmaStatusOk &&
          Address.Low == 0xFFFFFFFFU &&
          Address.High == 0xFU) ? EFI_SUCCESS : EFI_DEVICE_ERROR;
}
