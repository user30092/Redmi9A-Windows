# MediaTek modem support investigation

**Status: research only. No modem driver, modem transport, SIM access, or cellular data path is implemented.**

## Scope

This document tracks whether the integrated cellular modem in the Redmi 9A / MT6762G platform can be exposed to Windows 10 ARM64. It deliberately separates the modem baseband from the Android RIL/telephony framework and from the application that may eventually manage a connection.

The SoC family name alone does not identify the modem's host interface. The exact modem subsystem, firmware build, shared-memory layout, interrupt routing, power/reset dependencies, and transport must be established from the target device.

## What is and is not known

| Question | Current result |
|---|---|
| Cellular modem present in the target product | Expected for the cellular Redmi 9A, but exact target SKU must be confirmed |
| Modem/baseband model and revision | Not established from the currently recorded evidence |
| Modem firmware identifier | A public Redmi 9A / MT6762G ModemTalk report mentions `MOLY.LR12A.R3.MP.V134.1.P69`; this is a lead, not proof that the user's handset runs that build |
| Host transport | Unknown; do not assume USB, PCIe, UART, or a particular shared-memory protocol |
| MBIM support | Unknown; no evidence currently establishes a native MBIM function |
| Windows ARM64 driver | None identified or implemented |
| SIM / network / data operation | Not tested under Windows |

## Architecture choices

### A. Native MBIM function

If the modem exposes a standards-compliant MBIM function over a transport supported by Windows, the in-box Windows Mobile Broadband stack may be reusable. This requires proof of the actual function descriptors and control/data paths. A private MediaTek IPC channel is not automatically MBIM.

### B. Vendor transport plus Windows driver

If the modem uses a proprietary MediaTek transport, a Windows ARM64 kernel driver would be required to expose a safe, documented device interface. A user-mode service/application could then manage commands and connection policy, but it cannot replace the kernel transport driver or directly access arbitrary physical registers.

### C. Application-only control

An application can provide a custom UI and orchestrate a supported driver/service interface. It cannot independently create hardware access, implement missing kernel transport, or make Windows route IP traffic without a network interface and a compatible networking integration.

## Investigation sequence

1. Confirm exact product/SKU and modem identity from existing, read-only Android inventory evidence.
2. Inspect the running Android modem-related device nodes, sysfs bindings, kernel configuration, and loaded driver names. Record names and topology only; do not capture SIM identifiers, phone numbers, IMSI/IMEI, authentication material, or modem NV data.
3. Identify the actual host transport and the Linux driver responsible for it from matching source code.
4. Trace the boundary between the application processor and modem: control channel, data channel, interrupts, shared-memory regions, power/reset ownership, and firmware loading dependencies. Keep undocumented offsets and protocol messages marked unknown.
5. Check whether the exposed interface is truly MBIM or a vendor protocol.
6. Only after the transport is understood, select a Windows driver model and define a minimal, non-destructive probe.
7. Validate enumeration first, then SIM state, registration, and finally packet data. Each capability requires separate evidence.

## EDK2 boundary

EDK2 is not the place to implement the complete Windows cellular stack. A UEFI component may only be needed for a proven early-boot dependency, such as a power/reset state that must be preserved or a firmware-loading requirement. Do not add a speculative `MtkModemDxe` merely because the modem exists.

The first Windows milestone is to establish that boot-critical eMMC and platform devices work. Modem support is a later device-support milestone and must not block initial UEFI bring-up.

## Evidence and safety rules

- Do not infer the modem interface from the MT6762G SoC label.
- Do not treat an Android RIL library as a Windows driver.
- Do not copy modem firmware, NV data, calibration data, or SIM secrets into the repository.
- Do not send undocumented commands to the live modem or alter modem NV/configuration.
- Do not mark MBIM, LTE, SMS, voice, or data as supported without exact-device tests.
- Public reverse-engineering projects are research leads, not proof of compatibility with this firmware revision.

## Acceptance criteria

The modem remains **Unknown / Research** until all of the following are documented:

- exact modem and firmware identity for the target handset;
- confirmed host transport and matching driver/source evidence;
- confirmed control and data interfaces;
- a Windows ARM64 driver strategy with documented API boundary;
- reproducible enumeration evidence on the exact hardware;
- separately verified SIM, registration, and packet-data behavior.

A custom application can be added later as a management frontend, but it is not a substitute for these prerequisites.
