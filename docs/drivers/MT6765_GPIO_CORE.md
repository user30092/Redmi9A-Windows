# MT6765 GPIO DXE driver

**Implementation:** `DandelionPkg/Drivers/MtkGpioDxe`  
**Protocol:** `DandelionPkg/Include/Protocol/MtkGpio.h`  
**SoC reference:** dandelion Linux 4.19.325, `drivers/pinctrl/mediatek/pinctrl-mt6765.c`.

## Implemented protocol surface

The driver publishes `gMtkGpioProtocolGuid` with methods for every GPIO pin 0–178:

- `Get` — sample the input data register;
- `Set` — update the output latch;
- `GetDirection` / `SetDirection` — read or set input/output direction;
- `GetMode` / `SetMode` — read or select the four-bit pin mux mode.

The driver uses the documented MT6765 GPIO register windows relative to GPIO base `0x10005000`:

| Register | Offset |
|---|---:|
| Direction | `0x0000 + (pin / 32) × 0x10` |
| Output | `0x0100 + (pin / 32) × 0x10` |
| Input | `0x0200 + (pin / 32) × 0x10` |
| Mode | `0x0300 + (pin / 8) × 0x10`, nibble at `(pin % 8) × 4` |

All register updates are serialized with an EDK2 lock and use read/modify/write to preserve adjacent pins. Invalid pins, mode values, directions, protocol instances and null output pointers are rejected. The base address is a fixed-at-build PCD, not scattered as a literal through the implementation.

## Firmware integration

- Driver INF and protocol GUID are declared in DandelionPkg.
- The dandelion platform DSC includes the driver.
- The EDK2 fork's platform DSC and dandelion FDF include the driver in the firmware volume.
- `GpioDxeBuildTest.dsc` is an isolated AArch64 build target.
- GitHub Actions builds the DXE module against the pinned EDK2 revision.

## Scope and hardware safety boundary

This is a GPIO DXE driver, not the complete MT6765 pinctrl/EINT subsystem. It controls GPIO input/output, direction and mux only. Pull-up/down, Schmitt trigger, input-enable, drive strength and EINT are separate IOCFG/EINT blocks and are not exposed as if they were implemented. Linux documents seven IOCFG bases and per-pin field tables; those need their own exact table translation before adding pin-configuration methods.

The base address is from the downstream Linux source and public dandelion platform data. This source-level agreement is not a substitute for confirming the final runtime DTB and UEFI memory attributes. No pin is automatically reconfigured at driver entry; the driver only publishes its protocol. Callers must use board-specific pin ownership and avoid changing pins assigned to storage, display, PMIC or other active peripherals.

## Validation status

- Host-side register math tests: separate GPIO core test suite.
- EDK2 compile: CI target added; wait for its result before marking build-verified.
- Device test: not performed.
- Hardware-verified: **no**.

The GPIO driver must not be used to experiment with arbitrary pins on the handset. Incorrect mux or output configuration can disrupt power, storage, display or other board functions.
