# Dandelion Setup HII FormSet

## Implementation

The first Dandelion-owned Setup page is a read-only HII FormSet published by
`DandelionSetupDxe`.

| Item | Value |
|---|---|
| DXE module GUID | `6F45A3D2-8B19-4D7C-9A62-6765D0010001` |
| FormSet GUID | `8C1F3A72-5D94-4B61-912E-6765D0010001` |
| Form ID | `0x0001` |
| Entry point | `DandelionSetupDxeEntryPoint` |
| HII publication | `HiiAddPackages()` |
| Removal | `HiiRemovePackages()` |
| Navigation | UiApp FrontPage external FormSet REF, inserted by the platform integration helper |
| FV | `FV.FvMain`, inserted by the same helper |

The form contains descriptive strings only. It has no varstore, numeric,
one-of, checkbox, password or callback questions. The page deliberately labels
GPIO/EINT as build integration status rather than claiming live hardware
health. The SoC and display strings describe the selected firmware profile;
they are not live silicon/GOP queries.

## Build integration

The active Dandelion DSC includes
`DandelionPkg/Drivers/DandelionSetupDxe/DandelionSetupDxe.inf` and binds
`HiiLib` to `UefiHiiLib`. The pinned EDK2 tree must also be patched before
building:

```sh
python3 tools/integrate_efi_discovery.py --edk2 vendor/edk2-blossom
```

That integration entry point now calls
`tools/integrate_dandelion_setup.py`, which:

1. inserts an external FormSet REF in UiApp's FrontPage VFR;
2. adds the matching prompt/help tokens to `FrontPageStrings.uni`;
3. adds the Setup DXE INF to `FV.FvMain` in the MT6765 FDF.

The patcher is idempotent and fails if the expected UiApp label or FV block
cannot be located. It must run against the exact pinned EDK2 checkout used for
the platform build. The generic CI fixture compiles the DXE module, but does
not substitute for a complete platform build.

## FV verification

After a platform build, run:

```sh
python3 tools/verify_dandelion_setup_fv.py Build/<platform>/.../FVMAIN_COMPACT.Fv
```

The verifier parses the FV and FFS headers and requires exactly one FFS file
with the DandelionSetupDxe file GUID and the FormSet GUID bytes in that file's
payload. The exact artifact path depends on the platform build target and must
be taken from the build log, not guessed.

This check proves that the module and its compiled FormSet data are packaged
in the FV. It does not prove DXE dispatch, HII Database registration, successful
REF resolution, visible rendering, or physical-button navigation. Those need
boot-time diagnostics and device testing.

## Current status

- DXE source, INF, VFR and UNI are committed.
- Unique module and FormSet GUIDs are declared.
- `HiiAddPackages()` / `HiiRemovePackages()` are implemented.
- Active Dandelion DSC includes the module.
- UiApp REF and FV insertion are automated through the existing platform
  integration entry point.
- A generic EDK2 module-build fixture and host-side integration test are
  included in CI.
- A full platform FV has not yet been built and inspected in this work session.
- No physical Redmi 9A Setup launch or input test is claimed.
