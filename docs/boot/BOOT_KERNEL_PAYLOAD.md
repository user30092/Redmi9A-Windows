# Android boot kernel payload validation

The Dandelion image builder now follows the packaging used by the known-working
`ajejdsn/edk2-blossom` v07 release:

1. Build the BootShim with destination `0x50000000` and a 2 MiB copy
   window, matching the upstream `build_bootshim.sh` arguments.
2. Append the generated EDK2 firmware device image (FD), whose FDF container is
   16 MiB.
3. GZIP the concatenated BootShim + FD into the Android boot-image `kernel`
   component.
4. Include the fork's `blobs/initramfs` as the Android ramdisk and its
   `blobs/dtb` as the DTB.

The v07 release notes explicitly say that the image did not start without the
proper ramdisk and identify the ramdisk as coming from `alpican`. The
user has since confirmed that the upstream v07 `boot-uefi.img` starts
on their Redmi 9A. This is the first device-confirmed reference for this project.

## Audit behavior

`tools/boot_kernel_payload_audit.py` accepts either the uncompressed
staging payload or its GZIP-wrapped kernel form. For GZIP input it decompresses
the stream and verifies that the ARM64 Image magic `ARM\\x64` is at
offset `0x38` in the decompressed data.

This is a structural check only. It does not prove that a newly built image is
identical to upstream v07, that LK accepts it, or that UEFI/Windows runs. The
upstream release is the working hardware baseline; this repository's rebuilt
image still requires independent validation.

## Validation

Run:

```sh
python3 tools/boot_kernel_payload_audit.py path/to/dandelion-uefi-payload.bin
python3 tools/boot_kernel_payload_audit.py path/to/dandelion-uefi-kernel.gz
python3 -m unittest tests.test_boot_kernel_payload_audit
```
