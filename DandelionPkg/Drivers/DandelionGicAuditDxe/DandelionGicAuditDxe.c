#include <Uefi.h>

#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/UefiDriverEntryPoint.h>

EFI_STATUS
EFIAPI
DandelionGicAuditDxeEntryPoint (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  UINT64 DistributorBase;
  UINT64 RedistributorBase;
  UINT64 LegacyInterfaceBase;
  UINT32 DistributorType;
  UINT32 RedistributorTypeLow;
  UINT32 RedistributorTypeHigh;

  (VOID)ImageHandle;
  (VOID)SystemTable;

  DistributorBase = FixedPcdGet64 (PcdGicDistributorBase);
  RedistributorBase = FixedPcdGet64 (PcdGicRedistributorsBase);
  LegacyInterfaceBase = FixedPcdGet64 (PcdGicInterruptInterfaceBase);

  if ((DistributorBase != 0x0C000000ULL) ||
      (RedistributorBase != 0x0C100000ULL) ||
      (LegacyInterfaceBase != 0ULL) ||
      FixedPcdGetBool (PcdArmGicV3WithV2Legacy)) {
    DEBUG ((DEBUG_ERROR,
      "DandelionGicAudit: GIC PCDs do not match the live dandelion GICv3 FDT\n"));
    return EFI_SECURITY_VIOLATION;
  }

  DistributorType = MmioRead32 ((UINTN)(DistributorBase + 0x0004U));
  RedistributorTypeLow = MmioRead32 ((UINTN)(RedistributorBase + 0x0008U));
  RedistributorTypeHigh = MmioRead32 ((UINTN)(RedistributorBase + 0x000CU));

  DEBUG ((DEBUG_INFO,
    "DandelionGicAudit: GICv3 distributor=0x%lx redistributor=0x%lx GICD_TYPER=0x%08x GICR_TYPER=%08x%08x\n",
    DistributorBase, RedistributorBase, DistributorType,
    RedistributorTypeHigh, RedistributorTypeLow));

  return EFI_SUCCESS;
}
