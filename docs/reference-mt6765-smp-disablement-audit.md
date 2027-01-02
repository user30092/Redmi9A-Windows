# MT6765 SMP disablement audit

Date: 2027-01-02

## Scope and evidence

This note audits the public `xiaomi-blossom-dev/edk2-mt6765` source at
`debee5b0ff6f504ff2264cee980f95c5293b4fa6`, compares the startup path with
`sonic011gamer/edk2-exynos7885` at
`1a8a5395904389d4216e7c7201dc858d6a41e405`, and records what can and cannot
be concluded about the single-core configuration.

This is a source audit. It is not a build, CI run, UEFI runtime test, or
physical-device validation.

## Confirmed MT6765 source state

### PEI MP Core Info

`MT6765Pkg/Library/MT6765PkgLib/MT6765Pkg.c` defines
`mHiKey960InfoTable` with only Cluster 0 / Core 0 active. The remaining
seven entries are inside a block comment. `PrePeiCoreGetMpCoreInfo()`
returns the array size, so PEI advertises exactly one core. The function also
contains the comment `Only support one cluster`.

### ACPI MADT

`MT6765Pkg/AcpiTables/Madt.aslc` has one active GICC record:
`GET_MPID(0, 0)`. The other GICC records are under `#if 0`. Thus the
published ACPI processor topology is also single-core. The active MADT record
does not establish that PSCI secondary startup works.

### PrePi AArch64 entry

`MT6765Pkg/PrePi/AArch64/ModuleEntryPoint.S` derives a CPU index using
MPIDR Aff1 bit 8 and Aff0 low nibble, then stores it in x19. However:

- It loads the same `PcdPrePiStackBase` and `PcdPrePiStackSize` for every CPU.
- It sets SP to `StackBase + StackSize` without applying the CPU index or
  assigning a per-CPU stack slice.
- It fills the exception-vector area at the same
  `PcdCpuVectorBaseAddress` for every CPU.
- The shown `_SetupEl1VBar` path reads `CurrentEL` into x0 and writes x0
  to `VBAR_EL1`; x0 is the CurrentEL encoding, not the exception-vector
  base address. This needs correction/validation independently of SMP.

Consequently, enabling additional PEI cores against this entry path would
allow concurrent CPUs to share the same stack and vector storage. This is a
source-level blocker, not a speculative runtime diagnosis.

## Comparison with Exynos base

The MT6765 README identifies `sonic011gamer/edk2-exynos7885` as its base.
The Exynos AArch64 PrePi entry uses the EDK2 Arm startup flow:
it calculates the UEFI memory and stack region, calls `ArmReadMpidr()`, and
passes the MPIDR-derived CPU ID and stack base to `CEntryPoint`. The MT6765
entry replaces that flow with a custom MPIDR-index calculation and fixed
single stack top.

The comparison demonstrates a material startup-path divergence. It does not,
by itself, prove why the MT6765 author made the change or whether the Exynos
implementation would work unchanged on MT6765.

## Historical reason: not established

The public MT6765 repository exposes two commits: an initial push and a README
addition. The initial push has no parent in the public Git history, so there
is no earlier source revision to inspect for the change that disabled CPUs.
The repository issue search returned no SMP/secondary-CPU explanation.

Therefore the defensible conclusion is:

- Single-core operation is an explicit limitation of the checked-in PEI and
  ACPI configuration.
- The checked-in PrePi entry has concrete multi-core safety defects.
- The exact historical reason for disabling SMP is not documented in the
  accessible repository history. It may have been a deliberate stability
  workaround, but that remains unproven.

## Required work before enabling SMP on Redmi 9A

1. Confirm the actual MPIDR affinity values and CPU count from the runtime
   DTB and Linux on the target device. Do not assume a cluster layout from
   the source comments.
2. Trace the platform's PSCI conduit and `CPU_ON` implementation through
   the boot firmware/ATF and EDK2 libraries. Verify the secondary entry
   address, context argument, return codes, and CPU state transitions.
3. Replace the shared stack with a validated per-CPU stack layout and make
   exception-vector storage correct for each CPU (or prove the intended
   shared read-only mapping and initialization protocol).
4. Fix and test VBAR setup; verify exception vectors at the current
   exception level.
5. Validate GICv3 Redistributor discovery and per-CPU system-register
   interface setup for every MPIDR affinity.
6. Validate Generic Timer PPIs and `CNTFRQ_EL0` on each CPU.
7. Only then enable PEI MP Core Info and publish matching MADT GICC records.
   Keep the PEI topology, MADT UIDs/MPIDRs, and runtime CPU topology
   consistent.
8. Add host-side tests for MPIDR-to-index mapping, stack-range uniqueness,
   bounds/overflow, and MADT topology consistency. Add a hardware test plan
   separately; passing source/build tests is not hardware validation.

## References

- MT6765 MP table:
  `https://github.com/xiaomi-blossom-dev/edk2-mt6765/blob/master/MT6765Pkg/Library/MT6765PkgLib/MT6765Pkg.c`
- MT6765 MADT:
  `https://github.com/xiaomi-blossom-dev/edk2-mt6765/blob/master/MT6765Pkg/AcpiTables/Madt.aslc`
- MT6765 PrePi entry:
  `https://github.com/xiaomi-blossom-dev/edk2-mt6765/blob/master/MT6765Pkg/PrePi/AArch64/ModuleEntryPoint.S`
- Exynos PrePi entry:
  `https://github.com/sonic011gamer/edk2-exynos7885/blob/main/EXYNOS7885Pkg/PrePi/AArch64/ModuleEntryPoint.S`
- Main project branch:
  `https://github.com/user30092/Redmi9A-Windows/tree/port/edk2-blossom-dandelion`


## Pinned submodule used by Redmi9A-Windows

The exact gitlink in the audited main-project commit points to
`user30092/edk2-blossom` at
`f180ba4f424787379ba38c95c65d43d2899db720`. The same key limitations are
present in that pinned snapshot. Additional details from the pinned source:

- `MT6765Pkg/PrePi/AArch64/ModuleEntryPoint.S` saves the MPIDR-derived index
  in `x19`, but loads `_StackBase` and `_StackSize` unchanged and sets
  `SP = StackBase + StackSize`. The index is not used to select a stack.
- The code fills a single vector region at `PcdCpuVectorBaseAddress`.
- The current-level sequence reads `CurrentEL` into `x0` and then executes
  `msr vbar_el1, x0`. That writes the CurrentEL encoding, not the vector
  table address previously loaded into `x0`. This is a separate exception
  vector setup defect that needs correction and validation before relying on
  exception handling, even in a single-core boot.
- The pinned MADT declares exactly one GICC and a GICR discovery range of
  `0x00200000`. This differs from the upstream public snapshot's 1 MiB
  value; the pinned project's value matches the 2 MiB DTB range already
  recorded in the platform profile.
- The active Redmi profile explicitly pins `PcdCoreCount|1` and
  `PcdClusterCount|1`.

A source-contract regression test was added at
`tests/test_dandelion_smp_safety_contract.py`. It asserts that the platform
stays single-core and records the present shared-stack, VBAR, PEI topology,
MADT, and GICR invariants. These tests are guardrails for the known current
state, not proof of working SMP. The commit containing the test is
`9cb6aa5ff6aa5b9bdf659cc59ae305e5ed857619`. No corresponding Actions run
was returned when queried, so the test is not claimed as executed.
