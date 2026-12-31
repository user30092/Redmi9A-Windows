# MT6765 GPIO core

**Status:** portable register-field resolver implemented; no MMIO access and no hardware validation.

## What is implemented

`DandelionPkg/Library/MtkGpioCoreLib` resolves MT6765 GPIO pins 0–178 into the register offsets and bit fields used by the Linux pinctrl source:

| Field | Register window relative to GPIO base | Layout |
|---|---:|---|
| Direction | `0x0000 + group × 0x10` | one bit per pin |
| Output | `0x0100 + group × 0x10` | one bit per pin |
| Input | `0x0200 + group × 0x10` | one bit per pin |
| Mode | `0x0300 + floor(pin / 8) × 0x10` | four-bit mux field per pin |

The source Linux GPIO base is `0x10005000`. The core intentionally does not dereference MMIO, change mux, change direction, or drive any pin. It is portable C so its mapping can be checked on the host and linked into a later DXE driver.

## Tests

- `tests/c/test_mtk_gpio_core.c`: host test for GPIO 0, GPIO 33, GPIO 174 (mode field), GPIO 178, invalid pin, invalid field and null output.
- `DandelionPkg/Tests/GpioCoreTest`: EDK2 application smoke test.
- `DandelionPkg/Tests/GpioCoreBuildTest.dsc`: isolated AArch64 EDK2 build target.
- `tests/test_mtk_gpio_core.py`: source contract checks.

## Not implemented yet

- MMIO read/write backend and locking;
- GPIO/pinctrl DXE protocol publication;
- pull, drive-strength and input-enable register maps;
- board-specific pin ownership policy;
- EINT interrupt delivery.

These are deliberately separate. The Linux pinctrl source describes multiple IOCFG windows and per-pin field tables; those must be translated independently rather than approximated from GPIO numbering. The Linux reference is [pinctrl-mt6765.c](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/pinctrl/mediatek/pinctrl-mt6765.c).
