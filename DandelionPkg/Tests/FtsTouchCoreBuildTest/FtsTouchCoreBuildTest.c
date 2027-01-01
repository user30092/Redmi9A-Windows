#include <Uefi.h>
#include <Library/FtsTouchCore.h>

EFI_STATUS
EFIAPI
FtsTouchCoreBuildTestEntry(IN EFI_HANDLE ImageHandle, IN EFI_SYSTEM_TABLE *SystemTable)
{
  UINT8 Payload[9] = {0x90, 0x01, 0x00, 0x00, 0x64, 0x00, 0xC8, 0x20, 0x10};
  FTS_TOUCH_CONTACT Contact[FTS_TOUCH_MAX_CONTACTS];
  size_t Count = 0;
  FTS_TOUCH_STATUS Status;

  (VOID)ImageHandle;
  (VOID)SystemTable;
  Status = FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                               Contact, FTS_TOUCH_MAX_CONTACTS, &Count);
  return (Status == FtsTouchStatusOk && Count == 1) ?
         EFI_SUCCESS : EFI_DEVICE_ERROR;
}
