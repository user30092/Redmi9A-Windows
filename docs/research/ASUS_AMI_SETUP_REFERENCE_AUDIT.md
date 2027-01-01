# ASUS AMI Setup reference firmware audit

**Input:** user-supplied `F1A55-M-LK-R2-ASUS-5602.CAP`  
**SHA-256:** `c346265471ed4833ce6628b90578ae546b08f5e4179ccc92f8646b4b52739234`  
**Image size:** 8,390,656 bytes  
**Purpose:** inspect firmware structure as a reference for independently implementing Setup presentation and interaction in EDK2. This is not a driver-porting target.

## Scope and handling

The CAP is used only as a read-only reference. No ASUS executable module, DXE driver, PEI module, HII binary package, or proprietary source is to be copied into Redmi9A-Windows. The intended output is a clean-room EDK2 implementation based on observable UI behavior and documented UEFI interfaces.

The analysis below is a preliminary structural parse of the supplied image. It is not a complete UEFITool/UEFIExtract report and does not claim that HII forms have been recovered.

## Capsule and Firmware Volume layout

The image begins with a capsule-like header. The preliminary header fields parsed from the image are:

| Field | Value |
|---|---:|
| Header size | `0x1c` |
| Declared image size | `0x800800` |

Four top-level Firmware Volume headers were identified by the `_FVH` signature and plausible FV length/header-length fields:

| Image offset | FV length | FV header length |
|---:|---:|---:|
| `0x60800` | `0x20000` | `0x48` |
| `0xc0800` | `0x40000` | `0x48` |
| `0x100800` | `0x400000` | `0x48` |
| `0x780800` | `0x80000` | `0x48` |

The first FV contains one large RAW FFS file in this parse. Its contents include NVAR-like records and the strings `PlatformLang`, `Timeout`, and `AMITSESetup`. The occurrence of `AMITSESetup` is therefore evidence of a variable-store entry/name, not proof that a Setup executable module with that name was identified.

A basic FFS walk found:

- 3 FFS files in the FV at `0xc0800`;
- 153 FFS files in the main FV at `0x100800`;
- 33 FFS files in the FV at `0x780800`.

The main FV contains numerous compressed sections. The last FV also contains compressed PEI modules. The current parse validates plausible top-level FV/FFS boundaries but does not decompress all sections, validate every FFS checksum, or identify all embedded PE/TE images.

## Strings and what they do not prove

A raw string scan found a small number of Setup-related strings, including `Setup`, `Boot`, `Security`, and `Power`. Their presence in a firmware image is not sufficient to establish:

- that they are visible top-level tabs;
- their order or exact labels;
- the page hierarchy;
- the active/highlighted tab;
- the color palette, typography, spacing, or resolution;
- the keyboard navigation and confirmation behavior.

Those details require recovered HII string/form packages, IFR parsing, or direct photographs/screenshots of the actual firmware interface. Compressed-section contents must be decoded before concluding that a particular HII form set is or is not present.

## Next analysis steps

1. Decode standard UEFI compression and GUID-defined sections in the relevant FFS files.
2. Locate HII package lists and extract Forms, Strings, and IFR data without modifying the input image.
3. Associate recovered form sets with their owning FFS modules and package GUIDs.
4. Separate firmware-backed behavior (question IDs, varstores, defaults, reset/save actions) from visual presentation.
5. Compare the recovered form structure with user-provided screenshots. Treat screenshot-only details as observed UI, not as evidence of hidden firmware behavior.
6. Implement the desired interface in DandelionPkg using EDK2 HII and the platform's own drivers and protocols.

## EDK2 implementation boundary

The Redmi 9A firmware should use its own HII package lists, formsets, strings, variable stores, and callbacks. The implementation should use standard EDK2 HII infrastructure (for example, HII Database, Config Routing, and the Forms Browser where available in the selected EDK2 baseline), with platform-specific configuration access implemented locally.

Do not reproduce ASUS vendor identifiers, variable-store GUIDs, proprietary module interfaces, or binary assets. UI layout and navigation concepts may be reimplemented independently when they are supported by observations and do not depend on copying protected assets.

## Evidence status

| Item | Status |
|---|---|
| CAP SHA-256 and file size | Measured from supplied file |
| Four top-level FV offsets and lengths | Parsed from `_FVH` headers |
| FFS file counts in the three larger FVs | Preliminary top-level FFS parse |
| `AMITSESetup` occurrence | Confirmed in NVAR-like data region |
| HII package list / IFR extraction | Not yet completed |
| Exact Setup page hierarchy | Not established |
| Exact visual styling | Not established from binary parse |
| Runtime behavior on the ASUS board | Not tested |
| Redmi 9A implementation | Not yet made from this audit |

No ASUS firmware was flashed, and no Redmi 9A hardware behavior was inferred from this image.
