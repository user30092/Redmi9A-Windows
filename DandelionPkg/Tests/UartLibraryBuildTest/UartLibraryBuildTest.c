#include <Uefi.h>
#include <Library/SerialPortLib.h>

EFI_STATUS
EFIAPI
UartLibraryBuildTestEntry(
    IN EFI_HANDLE ImageHandle,
    IN EFI_SYSTEM_TABLE *SystemTable
    )
{
    (VOID)ImageHandle;
    (VOID)SystemTable;

    /*
     * Build/link smoke test only. Initialize checks static PCD configuration
     * and intentionally performs no MMIO or UART register access.
     */
    return (EFI_STATUS)SerialPortInitialize();
}
