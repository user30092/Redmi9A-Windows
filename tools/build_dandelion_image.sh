#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EDK2_DIR="${EDK2_DIR:-$ROOT/.build/edk2}"
EDK2_PLATFORMS_DIR="${EDK2_PLATFORMS_DIR:-$ROOT/.build/edk2-platforms}"
MKBOOTIMG_PY="${MKBOOTIMG_PY:-$ROOT/.build/mkbootimg/mkbootimg.py}"
OUT_DIR="${OUT_DIR:-$ROOT/out/dandelion}"
UEFI_BASE=0x50000000
UEFI_SIZE=0x01000000

for path in "$EDK2_DIR/edksetup.sh" "$EDK2_PLATFORMS_DIR/Platform/ARM" "$MKBOOTIMG_PY" \
            "$ROOT/vendor/edk2-blossom/MT6765Pkg" \
            "$ROOT/vendor/edk2-blossom/blobs/dtb" \
            "$ROOT/vendor/edk2-blossom/blobs/initramfs"; do
  [[ -e "$path" ]] || { echo "missing build input: $path" >&2; exit 2; }
done

mkdir -p "$OUT_DIR"
rm -rf "$EDK2_DIR/MT6765Pkg"
cp -a "$ROOT/vendor/edk2-blossom/MT6765Pkg" "$EDK2_DIR/MT6765Pkg"
cp "$ROOT/DandelionPkg/Devices/dandelion.dsc" "$EDK2_DIR/MT6765Pkg/Devices/dandelion.dsc"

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

make -C "$ROOT/BootShim" clean all UEFI_BASE="$UEFI_BASE" UEFI_SIZE="$UEFI_SIZE"

FV="$EDK2_DIR/Build/MT6765Pkg/DEBUG_GCC5/FV/MT6765PKG_UEFI.fd"
[[ -s "$FV" ]] || { echo "firmware volume not found: $FV" >&2; exit 3; }
fv_size="$(stat -c '%s' "$FV")"
expected_size=$((UEFI_SIZE))
[[ "$fv_size" -eq "$expected_size" ]] || {
  echo "firmware volume size mismatch: got $fv_size, expected $expected_size" >&2
  exit 4
}

COMBINED="$OUT_DIR/dandelion-uefi-payload.bin"
cat "$ROOT/BootShim/build/BootShim.bin" "$FV" > "$COMBINED"
shim_size="$(cat "$ROOT/BootShim/build/payload-offset.txt")"
python3 "$ROOT/tools/bootshim_audit.py" "$COMBINED" --shim-size "$shim_size"
# Keep the ARM64 Image-compatible BootShim header at byte zero. Do not gzip
# this payload: the Android boot-image kernel field is handed to LK as an
# executable image, and a gzip stream would hide the ARM64 Image magic.
python3 "$ROOT/tools/boot_kernel_payload_audit.py" "$COMBINED"

python3 "$MKBOOTIMG_PY" \
  --cmdline "bootopt=64S3,32N2,64N2" \
  --kernel "$COMBINED" \
  --ramdisk "$ROOT/vendor/edk2-blossom/blobs/initramfs" \
  --base 0x40078000 \
  --kernel_offset 0x00008000 \
  --ramdisk_offset 0x11a88000 \
  --second_offset 0x00e88000 \
  --tags_offset 0x07808000 \
  --dtb_offset 0x07808000 \
  --header_version 2 \
  --dtb "$ROOT/vendor/edk2-blossom/blobs/dtb" \
  -o "$OUT_DIR/dandelion-uefi.img"

python3 "$ROOT/tools/bootimg_inspect.py" "$OUT_DIR/dandelion-uefi.img" \
  --output "$OUT_DIR/dandelion-uefi.bootimg.json"
echo "Built research image: $OUT_DIR/dandelion-uefi.img"
