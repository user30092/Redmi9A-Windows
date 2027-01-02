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

Therefore the defensible conclusion from the public upstream history
alone is that the original change which disabled SMP cannot be reconstructed.
However, the exact pinned fork used by this project contains an explicit
dandelion-profile comment explaining the engineering gate: SMP remains
disabled until the proprietary interrupt controller and GIC/PSCI handoff
are validated. The fork-specific startup implementation and its shared-stack
design provide concrete technical reasons for that gate. This documents the
intended safety rationale, even though it does not expose the original
author's private debugging history.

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

A source-contract regression test is maintained at
`tests/test_dandelion_smp_safety_contract.py`. It guards the active
single-core profile, fork-specific SEC module selection, FDT-only C entry,
shared-stack assembly, unused SGI feature declaration, VBAR setup, PEI core
table, and MADT/GICR invariants. These tests are guardrails for the known
current state, not proof of working SMP. The expanded test commit is
`8e0d294576051a4dc190013b80a9bf005b91e4d3`; its EDK2 workflow run
(`53307774597`) completed the host-side parser-test step successfully.
The EDK2 image-build workflow later completed successfully, including
its host-side parser/payload tests and full image-build step. The
Documentation checks workflow also completed successfully after the
submodule checkout was fixed. These CI results establish source/build
validation only, not a physical-device boot or SMP validation.


## Exact EDK2 startup path used by the build

The project's `.github/workflows/edk2-dandelion.yml` pins Tianocore EDK2
to commit `f80f052277c88a67c55e107b550f504eeea947d3`. The pinned
`user30092/edk2-blossom` snapshot is
`f180ba4f424787379ba38c95c65d43d2899db720`.

The active platform DSC selects
`MT6765Pkg/PrePi/PeiUniCore.inf`, but this filename must not be mistaken
for the stock EDK2 UniCore implementation. The fork's INF has
`BASE_NAME = PrePi` and includes its own `PrePi.c` and custom
`AArch64/ModuleEntryPoint.S`; it does not include EDK2's
`MainUniCore.c` or `MainMPCore.c`.

The custom `MT6765Pkg/PrePi/PrePi.c` defines
`CEntryPoint(IN VOID *FdtBlob)`. It calls `UartInit()`,
`DisableWDT()`, and then `Main(0, FdtBlob)`. There is no MPIDR argument,
primary-core test, secondary-core parking path, or PSCI CPU_ON call in this
entry path. `Main()` constructs the HOB list, configures memory/MMU, creates
the stack HOB, runs constructors, decompresses the FV, and loads DXE Core.
The same custom entry cannot safely be assumed to support concurrent
secondary CPUs.

The INF still declares `gArmMpCoreInfoPpiGuid`,
`PcdSendSgiToBringUpSecondaryCores`, and the primary/secondary stack-size
PCDs, and the platform library contains an MP Core Info PPI. Those
declarations do not activate the stock EDK2 MP startup path: the custom
`PrePi.c` does not retrieve the MP Core Info PPI, and the custom assembly
does not call `ArmPlatformStackSet`. Likewise, the active profile sets
`PcdCoreCount|1` and `PcdClusterCount|1`.

The pinned fork's own `DandelionPkg/Devices/dandelion.dsc` says:
"Keep SMP disabled until the proprietary interrupt controller and
GIC/PSCI handoff are validated on this device." The current project's
overlay likewise says to keep the initial port single-core until SMP/PSCI
are validated. This is direct source evidence for the engineering rationale;
the original author's private debugging history is still unavailable.

### What the stock EDK2 MP path would require if adopted

At the pinned EDK2 revision, the stock
`ArmPlatformPkg/PrePi/MainMPCore.c` implements an SGI + mailbox protocol:

1. The primary core enables the GIC distributor.
2. Unless `PcdSendSgiToBringUpSecondaryCores` is set, the primary sends an
   SGI to the other CPU interfaces. If it is set, EDK2 expects the next-stage
   bootloader to send the SGI instead.
3. Each secondary finds its MPIDR in the platform's
   `ARM_CORE_INFO` table, clears its mailbox, waits in WFI, polls the
   mailbox for a nonzero entry address, acknowledges the interrupt, and
   branches to that entry.

Thus `PcdSendSgiToBringUpSecondaryCores` is **not** a PSCI switch and does
not itself power on a CPU. It only controls who sends the wake-up SGI.
The MP path also needs valid per-core mailbox register addresses/values and a
secondary entry protocol. The active MT6765 core-info table does not provide
a seven-core mailbox contract; its additional core records are commented out.
This stock MP path is reference architecture only, not the current firmware
execution path.

### Stack handling: standard EDK2 versus the MT6765 override

At the pinned EDK2 commit, the stock AArch64 PrePi entry calls
`ArmPlatformStackSet(StackBase, MpId, PrimaryStackSize, SecondaryStackSize)`.
The corresponding `ArmPlatformStackLib` selects a primary or secondary
stack and computes a secondary stack slot using
`ArmPlatformGetCorePosition()` and the primary MPIDR.

The MT6765 fork replaces that startup assembly with its own
`MT6765Pkg/PrePi/AArch64/ModuleEntryPoint.S`. It computes an index in
`x19`, but does not call `ArmPlatformStackSet`; every entry uses the same
fixed `PcdPrePiStackBase + PcdPrePiStackSize` as SP. Merely switching the
DSC to a stock MP PrePi module would therefore not make the custom entry
path safe; the entry assembly and C handoff must be redesigned together.

### PSCI is a separate mechanism

The pinned EDK2 source contains an optional
`ArmPsciMpServicesDxe` implementation whose `DispatchCpu()` sends
`PSCI_CPU_ON` through SMC. That driver is not listed in the MT6765
platform's active component list. The platform's
`ArmSmcPsciResetSystemLib` implementation sends `PSCI_SYSTEM_RESET`,
`PSCI_SYSTEM_RESET2`, and `PSCI_SYSTEM_OFF`; those reset calls do not
demonstrate that `PSCI_CPU_ON` works.

Do not infer a working PSCI CPU_ON conduit from the presence of an SMC reset
library. The custom SEC entry, the stock EDK2 SGI/mailbox route, and the
later DXE PSCI MP Services route are distinct mechanisms and each requires
platform evidence before use.

## Updated SMP decision

Keep the Redmi 9A profile single-core. The concrete blockers now established
are:

1. The active SEC module is a fork-specific PrePi implementation with no
   primary/secondary CPU dispatch; its C entry accepts only the FDT pointer.
2. The custom entry assembly bypasses EDK2's per-CPU stack setup and gives
   every CPU the same fixed stack top.
3. The stock EDK2 MP alternative requires a verified SGI/mailbox protocol
   that the current platform table does not describe.
4. The project explicitly records the GIC/PSCI handoff as unvalidated.
5. The existing VBAR setup defect remains independent of SMP.

Next work should establish the real boot-firmware contract for secondary CPUs
on dandelion: whether secondaries are already released by the preceding
stage, or whether the platform must use PSCI CPU_ON; identify the actual SMC
conduit and firmware owner; and capture MPIDR/CPU state and GIC routing from
the target. Only then choose one coherent secondary-start mechanism. Do not
mix the stock EDK2 SGI/mailbox route with PSCI CPU_ON assumptions.
