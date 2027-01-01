#include <Uefi.h>

#include <Library/ArmGenericTimerCounterLib.h>
#include <Library/DebugLib.h>
#include <Library/PcdLib.h>
#include <Library/UefiDriverEntryPoint.h>

EFI_STATUS
EFIAPI
DandelionTimerAuditDxeEntryPoint (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  UINTN Frequency;
  UINTN TimerControl;
  UINT64 Counter;
  UINT32 ExpectedFrequency;

  (VOID)ImageHandle;
  (VOID)SystemTable;

  ExpectedFrequency = FixedPcdGet32 (PcdMtkTimerExpectedFrequency);
  Frequency = ArmGenericTimerGetTimerFreq ();
  Counter = ArmGenericTimerGetSystemCount ();
  TimerControl = ArmGenericTimerGetTimerCtrlReg ();

  DEBUG ((DEBUG_INFO,
    "DandelionTimerAudit: CNTFRQ_EL0=%u Hz expected=%u Hz CNTPCT_EL0=0x%lx CNTP_CTL_EL0=0x%lx\n",
    (UINT32)Frequency, ExpectedFrequency, Counter, (UINT64)TimerControl));
  DEBUG ((DEBUG_INFO,
    "DandelionTimerAudit: physical timer ENABLE=%u IMASK=%u ISTATUS=%u\n",
    (UINT32)(TimerControl & 1U),
    (UINT32)((TimerControl >> 1) & 1U),
    (UINT32)((TimerControl >> 2) & 1U)));

  if (Frequency == 0U) {
    DEBUG ((DEBUG_ERROR, "DandelionTimerAudit: CNTFRQ_EL0 is zero\n"));
    return EFI_DEVICE_ERROR;
  }
  if (Frequency != ExpectedFrequency) {
    DEBUG ((DEBUG_WARN,
      "DandelionTimerAudit: CNTFRQ_EL0 differs from live FDT clock-frequency; TimerDxe will use the architectural counter value\n"));
  }

  return EFI_SUCCESS;
}
