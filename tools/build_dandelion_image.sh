#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EDK2_DIR="${EDK2_DIR:-$ROOT/.build/edk2}"
EDK2_PLATFORMS_DIR="${EDK2_PLATFORMS_DIR:-$ROOT/.build/edk2-platforms}"
MKBOOTIMG_PY="${MKBOOTIMG_PY:-$ROOT/.build/mkbootimg/mkbootimg.py}"
OUT_DIR="${OUT_DIR:-$ROOT/out/dandelion}"

# Match the known-working ajejdsn/edk2-blossom v07 boot chain:
# the BootShim copies a 2 MiB execution window to 0x50000000, while the
# EDK2 FD container itself remains 16 MiB and is compressed in the Android
# boot-image kernel component. The matching initramfs is part of this chain.
UEFI_BASE=0x50000000
UEFI_COPY_SIZE=0x00200000
UEFI_FD_SIZE=0x01000000
FB_BASE=0x7EC50000
GRUB_EFI_PATH="${GRUB_EFI_PATH:-}"

FORK_DIR="$ROOT/vendor/edk2-blossom"
for path in "$EDK2_DIR/edksetup.sh" "$EDK2_PLATFORMS_DIR/Platform/ARM" "$MKBOOTIMG_PY" \
            "$FORK_DIR/MT6765Pkg" "$FORK_DIR/DandelionPkg" "$FORK_DIR/blobs/dtb" "$FORK_DIR/blobs/initramfs"; do
  [[ -e "$path" ]] || { echo "missing build input: $path" >&2; exit 2; }
done

mkdir -p "$OUT_DIR"
rm -rf "$EDK2_DIR/MT6765Pkg"
cp -a "$FORK_DIR/MT6765Pkg" "$EDK2_DIR/MT6765Pkg"
cp -a "$FORK_DIR/DandelionPkg" "$EDK2_DIR/DandelionPkg"
cp "$FORK_DIR/DandelionPkg/Devices/dandelion.dsc" "$EDK2_DIR/MT6765Pkg/Devices/dandelion.dsc"

if [[ -z "$GRUB_EFI_PATH" || ! -s "$GRUB_EFI_PATH" ]]; then
  echo "GRUB_EFI_PATH must point to the CI-built ARM64 BOOTAA64.EFI" >&2
  exit 2
fi
mkdir -p "$OUT_DIR/grub-sd/EFI/BOOT"
install -m 0644 "$GRUB_EFI_PATH" "$OUT_DIR/grub-sd/EFI/BOOT/BOOTAA64.EFI"
python3 "$ROOT/tools/integrate_grub_edk2.py" --edk2 "$EDK2_DIR"

(
  cd "$EDK2_DIR"
  export WORKSPACE="$EDK2_DIR"
  export PACKAGES_PATH="$EDK2_DIR:$EDK2_PLATFORMS_DIR"
  export GCC5_AARCH64_PREFIX="${GCC5_AARCH64_PREFIX:-aarch64-linux-gnu-}"
  set +u
  . ./edksetup.sh
  set -u
  build -j "$(nproc)" -s -n 0 -a AARCH64 -t GCC5 -p MT6765Pkg/Devices/dandelion.dsc
)

make -C "$ROOT/BootShim" clean all UEFI_BASE="$UEFI_BASE" UEFI_SIZE="$UEFI_COPY_SIZE" FB_BASE="$FB_BASE"

FV_DIR="$EDK2_DIR/Build/MT6765Pkg/DEBUG_GCC5/FV"
FV="$FV_DIR/MT6765PKG_UEFI.fd"
FVMAIN="$FV_DIR/FVMAIN.Fv"
GRUB_BINARY="$OUT_DIR/grub-sd/EFI/BOOT/BOOTAA64.EFI"
[[ -s "$FV" ]] || { echo "firmware volume not found: $FV" >&2; exit 3; }
[[ -s "$FVMAIN" ]] || { echo "inner firmware volume not found: $FVMAIN" >&2; exit 3; }
[[ -s "$GRUB_BINARY" ]] || { echo "staged GRUB binary not found: $GRUB_BINARY" >&2; exit 3; }
cp "$FVMAIN" "$OUT_DIR/FVMAIN.fv"
cp "$GRUB_BINARY" "$OUT_DIR/Grub2.efi"
find "$FV_DIR" -maxdepth 2 -type f -printf '%P %s bytes\\n' | sort
for diagnostic in FVMAIN.Fv.txt FVMAIN.Fv.map FVMAIN.inf; do
  [[ -s "$FV_DIR/$diagnostic" ]] && cp "$FV_DIR/$diagnostic" "$OUT_DIR/$diagnostic"
done
ACTIVE_FDF="$(python3 - "$EDK2_DIR/MT6765Pkg/Devices/dandelion.dsc" "$EDK2_DIR" <<'PY'
import pathlib
import re
import sys

dsc = pathlib.Path(sys.argv[1])
workspace = pathlib.Path(sys.argv[2])
text = dsc.read_text(encoding="utf-8")
match = re.search(r"(?mi)^\s*FLASH_DEFINITION\s*=\s*([^#\r\n]+)", text)
if match is None:
    raise SystemExit(f"FLASH_DEFINITION missing from {dsc}")
relative = pathlib.Path(match.group(1).strip().replace("\\", "/"))
if relative.is_absolute() or ".." in relative.parts:
    raise SystemExit(f"unsafe FLASH_DEFINITION path: {relative}")
fdf = workspace / relative
if not fdf.is_file():
    raise SystemExit(f"active platform FDF does not exist: {fdf}")
print(fdf)
PY
)"
cp "$ACTIVE_FDF" "$OUT_DIR/dandelion.fdf"
cp "$EDK2_DIR/MT6765Pkg/Devices/dandelion.dsc" "$OUT_DIR/dandelion.dsc"
python3 "$ROOT/tools/grub_fv_audit.py" \
  --efi "$GRUB_BINARY" \
  --report "$OUT_DIR/grub-efi-audit.json"
fv_size="$(stat -c '%s' "$FV")"
expected_fd_size=$((UEFI_FD_SIZE))
[[ "$fv_size" -eq "$expected_fd_size" ]] || {
  echo "firmware volume size mismatch: got $fv_size, expected $expected_fd_size" >&2
  exit 4
}

COMBINED="$OUT_DIR/dandelion-uefi-payload.bin"
KERNEL_GZ="$OUT_DIR/dandelion-uefi-kernel.gz"
cat "$ROOT/BootShim/build/BootShim.bin" "$FV" > "$COMBINED"
shim_size="$(cat "$ROOT/BootShim/build/payload-offset.txt")"
python3 "$ROOT/tools/bootshim_audit.py" "$COMBINED" --shim-size "$shim_size"
python3 "$ROOT/tools/boot_kernel_payload_audit.py" "$COMBINED"

# v07 packages the concatenated ARM64 Image-compatible BootShim + FV as GZIP
# and supplies the matching alpican initramfs. Do not remove either part:
# the user has independently confirmed that the upstream v07 image boots.
gzip -n -9 -c "$COMBINED" > "$KERNEL_GZ"
python3 "$ROOT/tools/boot_kernel_payload_audit.py" "$KERNEL_GZ"

python3 "$MKBOOTIMG_PY" \
  --cmdline "bootopt=64S3,32N2,64N2" \
  --kernel "$KERNEL_GZ" \
  --ramdisk "$FORK_DIR/blobs/initramfs" \
  --base 0x40078000 \
  --kernel_offset 0x00008000 \
  --ramdisk_offset 0x11a88000 \
  --second_offset 0x00e88000 \
  --tags_offset 0x07808000 \
  --dtb_offset 0x07808000 \
  --header_version 2 \
  --dtb "$FORK_DIR/blobs/dtb" \
  -o "$OUT_DIR/dandelion-uefi.img"

python3 "$ROOT/tools/bootimg_inspect.py" "$OUT_DIR/dandelion-uefi.img" \
  --output "$OUT_DIR/dandelion-uefi.bootimg.json"
echo "Built research image: $OUT_DIR/dandelion-uefi.img"
