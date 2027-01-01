#include <Uefi.h>
#include <Library/NvtTouchCore.h>
EFI_STATUS
EFIAPI
NvtTouchCoreBuildTestEntry(IN EFI_HANDLE ImageHandle, IN EFI_SYSTEM_TABLE *SystemTable)
{
  UINT8 Payload[NVT_TOUCH_REPORT_SIZE] = {0};
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t Count = 0;
  NVT_TOUCH_STATUS Status;
  (VOID)ImageHandle;
  (VOID)SystemTable;
  Payload[0] = (UINT8)((1U << 3) | DandelionTouchContactDown);
  Status = NvtTouchParseReport(Payload, sizeof(Payload), 719, 1599,
                               Contacts, DANDELION_TOUCH_MAX_CONTACTS, &Count);
  return (Status == NvtTouchStatusOk && Count == 1 && Contacts[0].Id == 0) ?
         EFI_SUCCESS : EFI_DEVICE_ERROR;
}
