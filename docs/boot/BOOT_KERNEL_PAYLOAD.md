# Android boot kernel payload validation

The Dandelion image builder concatenates the ARM64 BootShim and the 16 MiB
EDK2 firmware volume. That combined file is supplied directly as the Android
boot-image `kernel` component.

## Why the payload must remain uncompressed

The BootShim places the ARM64 Image-compatible header at the beginning of the
combined payload. The Linux ARM64 Image magic (`ARM\\x64`) is expected at
offset `0x38). Wrapping the payload in GZIP moves that header behind a GZIP
stream header and means the bootloader does not receive the expected image
header at byte zero.

The build therefore does **not** gzip the BootShim/FV payload. The build-time
audit checks that the file is large enough, does not begin with GZIP magic,
and has the ARM64 Image magic at offset `0x38`.

## Important limitation

This structural check does not prove that the target MediaTek LK accepts the
image, uses the expected load address, or jumps to the BootShim. It also does
not validate the custom use of the ARM64 Image header fields as BootShim
parameters. Those details require source-level confirmation against the
matching LK implementation or a safe, observable boot test. A successful CI
build is not evidence of handset boot success.

## Validation

Run:

```sh
python3 tools/boot_kernel_payload_audit.py path/to/dandelion-uefi-payload.bin
python3 -m unittest tests.test_boot_kernel_payload_audit
```
