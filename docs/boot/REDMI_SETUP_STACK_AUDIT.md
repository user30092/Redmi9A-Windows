# Redmi Setup stack: pinned EDK2 integration audit

## Scope and pinned source

This note records the Setup-related execution and build path in the active
Dandelion platform profile. The platform DSC is
`DandelionPkg/Devices/dandelion.dsc`; it selects
`MT6765Pkg/MT6765Pkg.fdf` as its flash definition and includes
`MT6765Pkg/MT6765Pkg.dsc`.

The inspected upstream source is `ajejdsn/edk2-blossom` at
`b99487933692aec307304bd1d80d8d395aa8f972`. File paths and line numbers below
refer to that pinned revision, not to an arbitrary current upstream branch.

## Existing HII and Setup Browser modules

The pinned `MT6765Pkg/MT6765Pkg.dsc` declares these modules in its BDS section:

| Module | DSC line | FDF line | Role |
|---|---:|---:|---|
| `HiiDatabaseDxe.inf` | 267 | 180 | HII package database |
| `DisplayEngineDxe.inf` | 271 | 209 | HII form display engine |
| `SetupBrowserDxe.inf` | 272 | 210 | HII configuration browser |
| `UiApp.inf` | 275 | 213 | EDK2 UI application / boot maintenance interface |

The same DSC has a UiApp dependency block at lines 52-56:
`ReportStatusCodeLib`, `FileExplorerLib`, `DxeServicesLib` and
`BootLogoLib`. The UiApp component also links the generic
`DeviceManagerUiLib`, `BootManagerUiLib` and
`BootMaintenanceManagerUiLib` as NULL library instances (lines 275-280).

These entries establish that the generic EDK2 HII/browser and UiApp stack is
part of the upstream platform build definition. They do **not** establish that
a Redmi-owned formset exists, that a custom Redmi page is registered, or that
the current display path renders a bespoke graphical Setup. A module being
listed in DSC/FDF is build integration evidence, not proof of a reachable
user-facing page.

## Active Dandelion profile overlay

The repository's active profile is `DandelionPkg/Devices/dandelion.dsc`.
It includes the pinned MT6765 platform DSC and selects the corresponding FDF,
then adds the Dandelion platform modules in its own `[Components.common]`
section.

At the current branch head, that overlay explicitly lists:

- `DandelionPkg/Drivers/MtkGpioDxe/MtkGpioDxe.inf`;
- `DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf`.

It now lists `DandelionPkg/Drivers/DandelionSetupDxe/DandelionSetupDxe.inf`
alongside GPIO and EINT. The Setup module publishes a read-only HII FormSet.
The platform integration helper also patches UiApp's FrontPage with an
external FormSet REF and inserts the DXE module into `FV.FvMain`. MSDC1 and
touchscreen DXE drivers remain absent.

This distinction is important: the generic browser being present in the
upstream platform template did not itself make a new FormSet reachable. The
Dandelion-specific FormSet and UiApp REF are now supplied by this repository;
the active-profile test checks the module declaration. Runtime package
registration and successful REF resolution still require FV and device checks.

## Boot Manager Menu / UiApp launch path

The pinned DSC sets
`gEfiMdeModulePkgTokenSpaceGuid.PcdBootManagerMenuFile` to the GUID bytes
`21 aa 2c 46 14 76 03 45 83 6e 8a b6 f4 66 23 31` (DSC line 126).
Interpreted as a UEFI GUID, this is
`462caa21-7614-4503-836e-8ab6f4662331`. The `UiApp.inf` in
`tianocore/edk2` at revision
`692b6e8231ce068766d5c1aa971fee617a74861f` declares the same
`FILE_GUID` and uses `InitializeUserInterface` as its entry point. This
cross-check identifies the intended Boot Manager Menu image in that EDK2
revision. The actual Redmi build still needs an FV inspection to prove that the
built UiApp file carries this GUID and is present in the image.

In `MT6765Pkg/Library/PlatformBootManagerLib/PlatformBm.c`:

- `PlatformRegisterSetupKey()` obtains the Boot Manager Menu option with
  `EfiBootManagerGetBootManagerMenu()` and registers Enter
  (`CHAR_CARRIAGE_RETURN`) as a key option for that menu (around lines 446-468).
- `PlatformBootManagerBeforeConsole()` calls `PlatformRegisterSetupKey()`
  after adding the platform input handles (around lines 488-525).
- `PlatformBootManagerAfterConsole()` calls
  `EfiBootManagerRefreshAllBootOption()` and then
  `PlatformRegisterOptionsAndKeys()` (around lines 564-595).

This is a concrete generic Boot Manager Menu key path. It is not a custom
Redmi Setup hotkey implementation. The platform's current Power-button input
mapping and any later Power + Volume Up policy must be audited separately;
the source above registers an Enter key option, not a physical-button
combination.

## What the existing UI stack does not prove

The current source audit does not establish:

- a Dandelion-owned HII package list or formset GUID;
- a Redmi Main form with platform information;
- a working graphical renderer at 720x1600;
- a touch input protocol or touch navigation;
- a custom Boot, Security, Advanced or Save & Exit form;
- that every generic UiApp page is reachable with the current platform input.

The generic UiApp dependencies indicate standard Device Manager, Boot Manager
and Boot Maintenance Manager UI libraries are linked. They are not a substitute
for a Dandelion formset, and their presence must not be described as a completed
Redmi BIOS Setup implementation.

## Safe implementation sequence

1. Preserve the existing generic HII Database, DisplayEngine, SetupBrowser and
   UiApp modules; first verify the active post-integration DSC/FDF still contain
   them and that the UiApp FV file GUID matches the Boot Manager Menu PCD.
2. Add a Dandelion-owned HII driver with a unique formset GUID and UNI/VFR
   sources. Start with read-only fields only.
3. Register or expose that formset through a verified UiApp/SetupBrowser path.
   Record the exact browser invocation and confirm it from source and build
   output; do not assume that merely installing a package makes it visible.
4. Add a host-side contract test that checks the formset GUID, form IDs,
   string-token references, module DSC/FDF inclusion and absence of writable
   questions in the first milestone.
5. Build the module against the pinned EDK2 revision, build the platform, then
   inspect the produced FV for the module file GUID and HII package presence.
6. Treat a successful build/FV inspection as software integration evidence only.
   Actual GOP layout, key behavior and boot-time browser invocation still need
   device testing.

## Current status

| Item | Status |
|---|---|
| Generic HII Database / DisplayEngine / SetupBrowser in pinned DSC/FDF | Confirmed |
| Generic UiApp in pinned DSC/FDF | Confirmed |
| UiApp generic UI libraries in DSC | Confirmed |
| Boot Manager Menu PCD GUID | Confirmed from pinned DSC |
| Enter key registered for Boot Manager Menu | Confirmed from pinned PlatformBm.c |
| Active Dandelion profile includes GPIO and EINT DXE modules | Confirmed from repository DSC |
| Dandelion-owned HII formset | Implemented; FV/runtime validation pending |
| Custom Redmi Main page | Read-only HII page implemented; runtime display pending |
| UiApp external REF navigation | Integrated by build-time patcher; runtime resolution pending |
| 720x1600 graphical rendering | Design target only; not verified |
| Full platform FV contents | Verifier added; fresh platform artifact still required |

No hardware validation is claimed by this document.
