# GRUB2 automatic boot discovery

## Goal

Provide an ARM64 UEFI menu after EDK2 without hard-coded disk numbers or
partition UUIDs. GRUB probes filesystems exposed by UEFI and creates menu
entries when it finds known, conventional EFI loader paths.

## Current implementation

The initial configuration is in boot/grub/grub.cfg. It is intended to be
loaded by an AArch64 GRUB EFI application installed at
\EFI\Redmi9A\grubaa64.efi.

At configuration-read time it probes UEFI-visible disks for:

- \EFI\Microsoft\Boot\bootmgfw.efi — Windows Boot Manager (ARM64 build);
- \EFI\BOOT\BOOTAA64.EFI — standard removable-media fallback EFI path;
- \EFI\TOOLS\Shell.efi and \shellaa64.efi — common UEFI Shell locations.

A menu entry is emitted only when the corresponding file is found. Search uses
--no-floppy, not --efidisk-only, so it does not intentionally restrict the scan
to firmware-designated EFI disks. GRUB still depends on EDK2 exposing eMMC and
microSD as UEFI Block I/O devices and on GRUB having a driver for the filesystem.

## Important limits

This is conventional-path discovery, not a recursive file indexer:

- Stock GRUB scripting does not provide a dependable portable way to enumerate
  every arbitrary filename in every directory on every UEFI volume.
- search --file returns a matching device; it does not create one menu entry
  for every duplicate path on every disk.
- Arbitrary .img and .iso files are not assumed to be bootable. They need a
  format-specific loader path (for example, a Linux kernel plus initrd, or a
  supported loopback workflow). Windows installation media is not equivalent
  to a directly chainloadable .img.
- Linux Boot Loader Specification entries can be supported in a later phase,
  but that is not the same as scanning arbitrary EFI binaries.
- The generic BOOTAA64.EFI entry can point back to GRUB if the same binary is
  installed at that fallback path. Keep the primary GRUB binary at
  \EFI\Redmi9A\grubaa64.efi and reserve the fallback path for removable media.

For a true "show every EFI application on every volume" browser, the project
will need a small UEFI discovery application or a GRUB extension that uses
EFI_SIMPLE_FILE_SYSTEM_PROTOCOL to enumerate handles and directory entries.
That is a separate component; this GRUB configuration does not implement it.

## Build and validation status

The current EDK2 image build does not yet package GRUB. This change adds the
configuration and host-side static audit only. The GRUB ARM64 binary must be
built/pinned and its module set validated before integration into the Android
boot-image payload. EDK2 Block I/O and filesystem protocol availability must
also be verified on the actual device.

Run host checks with:

    python3 -m unittest discover -s tests -v

The static audit checks expected search/chainload entries and prevents raw
.img/.iso paths from being passed directly to chainloader. It does not execute
GRUB or prove device bootability.

## References

- GNU GRUB manual: search command
  https://www.gnu.org/software/grub/manual/grub/grub.html#search
- ArchWiki: GRUB and UEFI chainloading
  https://wiki.archlinux.org/title/GRUB
- Ubuntu: GRUB2 capabilities, including ARM64 and ISO workflows
  https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/
