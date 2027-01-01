# MT6765 GICv3 and Generic Timer audit

## GICv3

The live OrangeFox FDT describes the GICv3 distributor at 0x0C000000 (0x40000 bytes) and the redistributor region at 0x0C100000 (0x200000 bytes). The active platform DSC pins:

- PcdGicDistributorBase = 0x0C000000;
- PcdGicRedistributorsBase = 0x0C100000;
- PcdGicInterruptInterfaceBase = 0;
- PcdArmGicV3WithV2Legacy = FALSE.

The existing ArmGicDxe remains responsible for interrupt-controller initialization. DandelionGicAuditDxe is a read-only pre-dispatch audit with a BEFORE dependency on ArmGicDxe. It checks the fixed PCD addresses against the live FDT values, then reads GICD_TYPER and the first GICR_TYPER for diagnostics. It does not write GIC registers or replace ArmGicDxe.

## Generic Timer

The live FDT advertises a 13 MHz architected timer and four PPIs. The GIC PPI numbers map to the platform timer interrupt IDs 29, 30, 27 and 26; the active DSC retains those values for the standard TimerDxe.

DandelionTimerAuditDxe runs BEFORE TimerDxe and only reads:
- CNTFRQ_EL0 through ArmGenericTimerGetTimerFreq();
- CNTPCT_EL0 through ArmGenericTimerGetSystemCount();
- CNTP_CTL_EL0 through ArmGenericTimerGetTimerCtrlReg().

The expected 13 MHz value is a fixed audit PCD sourced from the live FDT. A mismatch is logged as a warning; the driver does not program CNTFRQ_EL0 or alter timer state. A zero frequency is reported as an error. TimerDxe continues to own timer programming and the architectural timer protocol.

## Verification limits

The audit drivers are read-only and are integrated into the main FV. A successful build or FV check proves only that the drivers are compiled and packaged. It does not prove the register windows are accessible after the actual LK-to-BootShim handoff, that the interrupt routing is correct, or that timer interrupts arrive on hardware. Those checks require booting the image on the Redmi 9A and inspecting the serial log.
