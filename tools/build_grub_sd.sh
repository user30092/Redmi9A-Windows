#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${OUT_DIR:-$ROOT/out/dandelion}"
GRUB_MODULE_DIR="${GRUB_MODULE_DIR:-/usr/lib/grub/arm64-efi}"
GRUB_MKSTANDALONE="${GRUB_MKSTANDALONE:-grub-mkstandalone}"
GRUB_FILE="${GRUB_FILE:-grub-file}"
SD_ROOT="$OUT_DIR/grub-sd"
command -v "$GRUB_MKSTANDALONE" >/dev/null || { echo "Install grub-efi-arm64-bin" >&2; exit 2; }
command -v "$GRUB_FILE" >/dev/null || { echo "Install grub-common" >&2; exit 2; }
[[ -d "$GRUB_MODULE_DIR" ]] || { echo "Missing GRUB ARM64 modules: $GRUB_MODULE_DIR" >&2; exit 2; }
rm -rf "$SD_ROOT"
mkdir -p "$SD_ROOT/EFI/BOOT" "$SD_ROOT/EFI/Redmi9A"
MODULES="part_gpt part_msdos fat ext2 ntfs chain search search_fs_file normal configfile reboot sleep halt"
"$GRUB_MKSTANDALONE" --directory="$GRUB_MODULE_DIR" --format=arm64-efi --output="$SD_ROOT/EFI/BOOT/BOOTAA64.EFI" --modules="$MODULES" --locales="" --fonts="" "boot/grub/grub.cfg=$ROOT/boot/grub/grub.cfg"
"$GRUB_FILE" --is-arm64-efi "$SD_ROOT/EFI/BOOT/BOOTAA64.EFI"
cp "$ROOT/boot/grub/grub.cfg" "$SD_ROOT/EFI/Redmi9A/grub.cfg"
cp "$SD_ROOT/EFI/BOOT/BOOTAA64.EFI" "$SD_ROOT/EFI/Redmi9A/grubaa64.efi"
(cd "$SD_ROOT" && sha256sum EFI/BOOT/BOOTAA64.EFI EFI/Redmi9A/grubaa64.efi EFI/Redmi9A/grub.cfg > SHA256SUMS)
echo "Standalone ARM64 GRUB built: $SD_ROOT/EFI/BOOT/BOOTAA64.EFI"
