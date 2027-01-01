# Dandelion GICv3 and Generic Timer integration audit

## Evidence and scope

This note separates the static target-DTB register description from the EDK2
driver configuration. It does not claim that interrupt delivery or the timer
has been tested on the handset after the LK/BootShim handoff.

The target DTB describes:

- GICv3 distributor: `0x0C000000`, range size `0x40000`;
- GICv3 redistributor region: `0x0C100000`, range size `0x200000`;
- one redistributor region;
- MediaTek sysirq/intpol block: `0x10200A80`, range size `0x50`, also
  represented by a separate `mediatek,mt6577-sysirq` node;
- ARMv8 generic timer with 13 MHz declared clock-frequency;
- timer interrupt triplets `<1 13 8>`, `<1 14 8>`, `<1 11 8>`,
  and `<1 10 8>`.

The interrupt numbers therefore map to secure PPI 29, non-secure physical PPI
30, virtual PPI 27, and hypervisor PPI 26. The DTB's third GIC-node register
tuple is not a GIC CPU-interface region: it duplicates the standalone
MediaTek sysirq/intpol resource. It must not be copied into an ACPI GICC
register address.

## EDK2 integration finding

The active platform descriptor includes the pinned MT6765 platform DSC.
That platform DSC already selects the standard EDK2 modules:

- `ArmPkg/Drivers/ArmGic/ArmGicDxe.inf`;
- `ArmPkg/Drivers/TimerDxe/TimerDxe.inf`.

Consequently, adding a second Dandelion GIC DXE or Timer DXE without first
demonstrating a missing capability would risk duplicate protocol ownership.
The current port should first configure and validate the inherited drivers.

The reference platform DSC declares GIC distributor and redistributor PCDs,
but the Dandelion device DSC previously only overrode timer interrupt PCDs.
The Dandelion DSC now explicitly pins:

| PCD | Value | Evidence |
|---|---:|---|
| PcdGicDistributorBase | 0x0C000000 | target DTB GICD reg |
| PcdGicRedistributorsBase | 0x0C100000 | target DTB GICR reg |
| PcdGicInterruptInterfaceBase | 0 | GICv3 system-register interface; no MMIO GICC range asserted |
| PcdArmArchTimerSecIntrNum | 29 | target DTB timer PPI |
| PcdArmArchTimerIntrNum | 30 | target DTB timer PPI |
| PcdArmArchTimerVirtIntrNum | 27 | target DTB timer PPI |
| PcdArmArchTimerHypIntrNum | 26 | target DTB timer PPI |

A host-side integration test checks these values and the platform include
relationship. The test prevents accidental configuration drift; it does not
exercise MMIO, system registers, interrupt delivery, redistributor discovery,
or the timer on hardware.

## Remaining validation

1. Inspect the exact pinned EDK2 GICv3 implementation and establish how it
   discovers redistributors, handles affinity, and configures the interrupt
   interface on AArch64.
2. Confirm that the redistributor region size and stride cover the CPUs that
   firmware actually exposes. Static FDT topology alone is not proof of
   runtime availability.
3. Inspect the pinned TimerDxe and ArmGenericTimerCounterLib path. Confirm
   which counter register supplies the frequency and how the interrupt is
   registered with the GIC.
4. Read `CNTFRQ_EL0` on the actual UEFI handoff path. The DTB's 13 MHz
   `clock-frequency` is a declared platform value, not proof that the
   counter register contains that value after LK/BootShim.
5. Keep the platform single-core until PSCI, MPIDR topology, redistributor
   routing and timer PPIs have been validated together.
6. Only after the inherited drivers are shown insufficient should a custom
   GIC or timer DXE be introduced.

## Test

Run:

```sh
python3 -m unittest discover -s tests -p 'test_dandelion_gic_timer_integration.py' -v
```

This is a source-configuration test only. No physical device validation is
claimed.
