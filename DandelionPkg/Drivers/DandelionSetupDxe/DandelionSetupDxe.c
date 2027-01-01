/** @file
  Dandelion read-only Setup FormSet publisher.
**/
#include <Uefi.h>
#include <Library/DebugLib.h>
#include <Library/HiiLib.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Guid/DandelionSetupFormset.h>

extern UINT8 DandelionSetupVfrBin[];
extern UINT8 DandelionSetupDxeStrings[];

STATIC EFI_HII_HANDLE mDandelionSetupHiiHandle;

EFI_STATUS
EFIAPI
DandelionSetupDxeEntryPoint (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  (VOID)SystemTable;

  mDandelionSetupHiiHandle = HiiAddPackages (
                               &gDandelionSetupFormsetGuid,
                               ImageHandle,
                               DandelionSetupDxeStrings,
                               DandelionSetupVfrBin,
                               NULL
                               );
  if (mDandelionSetupHiiHandle == NULL) {
    DEBUG ((DEBUG_ERROR, "DandelionSetupDxe: HiiAddPackages failed\n"));
    return EFI_OUT_OF_RESOURCES;
  }

  DEBUG ((DEBUG_INFO, "DandelionSetupDxe: registered read-only FormSet %g\n",
          &gDandelionSetupFormsetGuid));
  return EFI_SUCCESS;
}

EFI_STATUS
EFIAPI
DandelionSetupDxeUnload (
  IN EFI_HANDLE ImageHandle
  )
{
  (VOID)ImageHandle;
  if (mDandelionSetupHiiHandle != NULL) {
    HiiRemovePackages (mDandelionSetupHiiHandle);
    mDandelionSetupHiiHandle = NULL;
  }
  return EFI_SUCCESS;
}
