# Redmi Setup rendering and visual integration audit

## Scope and pinned source

This audit examines the generic EDK2 UiApp implementation used by the
Dandelion platform and identifies which parts can be adapted for a Redmi Setup
visual style without replacing the HII/SetupBrowser stack.

Pinned source revisions:

- Platform fork: `ajejdsn/edk2-blossom`
- Commit: `b99487933692aec307304bd1d80d8d395aa8f972`
- Platform BDS implementation:
  `MT6765Pkg/Library/PlatformBootManagerLib/PlatformBm.c`
- EDK2 reference source: `tianocore/edk2`
- Commit: `692b6e8231ce068766d5c1aa971fee617a74861f`
- UiApp implementation:
  `MdeModulePkg/Application/UiApp/FrontPage.c`,
  `FrontPageVfr.Vfr`, and `UiApp.inf`

The EDK2 source is pinned separately because the platform fork's submodule
contains the platform-specific BDS code while UiApp's generic implementation
is maintained in the upstream EDK2 tree.

## Actual UiApp entry and FrontPage flow

The pinned UiApp INF establishes:

- `FILE_GUID = 462CAA21-7614-4503-836E-8AB6F4662331`;
- `ENTRY_POINT = InitializeUserInterface`;
- source files include `FrontPageVfr.Vfr`, `FrontPage.c`,
  `FrontPageCustomizedUi.c` and `FrontPageCustomizedUiSupport.c`;
- dependencies include `HiiLib`, `UefiHiiServicesLib`,
  `UefiBootManagerLib`, `UefiApplicationEntryPoint` and the standard
  UEFI services libraries.

At the pinned EDK2 revision, the execution path is:

1. `InitializeUserInterface()` captures the current GOP resolution and text
   mode once, reads the Setup-specific resolution/text-mode PCDs, disables the
   watchdog and clears the console.
2. It calls `ExportFonts()`, initializes string support, enables Setup console
   mode, calls `UiEntry(FALSE)`, restores console mode, and removes the
   exported font package.
3. `UiEntry()` connects devices if necessary, refreshes boot options,
   initializes the FrontPage HII package, calls `CallFrontPage()`, then
   removes the FrontPage package.
4. `InitializeFrontPage()` locates
   `EFI_FORM_BROWSER2_PROTOCOL`, installs DevicePath and ConfigAccess
   protocols on a driver handle, and publishes the FrontPage IFR/UNI payload
   using `HiiAddPackages()`.
5. `CallFrontPage()` calls FormBrowser2 `SendForm()` with the FrontPage HII
   handle and FrontPage FormSet GUID.

This is the verified generic browser invocation. It does not automatically
discover and display an arbitrary Dandelion-owned FormSet. A custom formset
still needs an explicit navigation/invocation route.

## What the stock FrontPage actually exposes

The pinned `FrontPageVfr.Vfr` defines a FrontPage FormSet and one form. Its
visible static structure consists of banner rows for computer model, CPU model,
CPU speed, BIOS version, memory size and customization banner slots. A label
region is reserved for dynamically generated platform-information action
opcodes.

The front-page layout is therefore not a blank canvas: its first-level
information architecture is defined by the VFR, while values and dynamic
actions are populated in C. The generic UiApp also has separate Device Manager,
Boot Manager and Boot Maintenance Manager UI libraries linked by the platform
DSC.

## Rendering constraints relevant to a Redmi visual style

The existing UiApp is a HII Form Browser application with console-mode and font
setup. It is not a general-purpose web-style UI toolkit.

Consequences:

- The design cannot assume arbitrary pixel-level cards, gradients, shadows,
  animation, or freely positioned widgets merely because GOP is available.
- Setup-specific GOP resolution and text columns/rows are configured through
  PCDs. The code queries available modes and can reject an unsupported requested
  mode; the native panel resolution must not be assumed to be a supported Setup
  mode.
- Exported HII fonts are part of the UiApp flow, but their presence does not
  establish that a chosen custom font is included or readable at the target
  resolution.
- HII VFR banner and form opcodes should be used for the first implementation.
  A fully custom pixel renderer would be a separate UI stack and would need its
  own input, focus, accessibility, and recovery design.

## Styling plan that preserves EDK2 behavior

### Stage 1 — controlled FrontPage adaptation

Keep the existing UiApp and SetupBrowser. Adapt only the FrontPage presentation
through the existing VFR/UNI and supported customization hooks:

- replace generic banner wording with Redmi 9A / dandelion platform identity;
- keep the first screen read-only;
- display firmware build identity only when supplied by a real build PCD or
  platform protocol;
- show CPU, memory, display and storage data only when backed by the relevant
  platform information source;
- keep the category/navigation structure consistent with the planned Main,
  Advanced, Boot, Security and Save & Exit organization;
- avoid nonfunctional settings and avoid claiming unsupported graphics effects.

### Stage 2 — verified custom FormSet navigation

A separate read-only Dandelion HII FormSet and external UiApp FrontPage REF are now implemented by `DandelionSetupDxe` and the platform integration helper. The runtime navigation path remains to be verified on a built FV and device.
The preferred first option is a FrontPage REF/Goto entry that targets the
Dandelion FormSet GUID and FormId, or a controlled UiApp integration that calls
FormBrowser2 `SendForm()` with the registered HII handle. The exact approach
must be selected against the pinned source and tested; installing a package
alone does not make it appear in the browser.

### Stage 3 — graphical refinement only if supported

Before adding custom graphics, inspect the target GOP modes, framebuffer pixel
format/stride, console mode, font package and the actual FormBrowser rendering
path. If the stock browser cannot express the requested layout, decide
explicitly whether a separate application is justified rather than adding
unverified hooks to the browser.

## ASUS reference boundary

The ASUS capsule preliminary inventory found AMI/TSE-related strings, but did
not recover IFR, HII packages, Setup screenshots, or the exact page hierarchy.
Consequently, no exact ASUS palette, font, spacing, navigation behavior, or
screen layout is claimed here. The current Redmi visual tokens remain a
clean-room design target, not a reverse-engineered ASUS theme.

The next useful ASUS evidence is the original capsule in the ASUS lab, complete
FFS/HII/IFR extraction, and screenshots of the actual Setup pages. A Shell label
or an AMI string by itself is not evidence of a working executable or UI path.

## Validation checklist

- [ ] Confirm the active Dandelion DSC/FDF still include UiApp, HiiDatabase,
      DisplayEngine and SetupBrowser.
- [ ] Confirm the built UiApp FFS GUID matches
      `462CAA21-7614-4503-836E-8AB6F4662331`.
- [ ] Inspect the final FV for UiApp and any Dandelion HII module.
- [ ] Confirm the FrontPage FormSet and package list are registered at runtime.
- [ ] Confirm the selected GOP and text modes are actually supported.
- [ ] Test keyboard navigation and focus visibility.
- [ ] Test the custom FormSet navigation route, not just package presence. Source-level REF integration now exists; runtime validation remains pending.
- [ ] Keep CI build/FV evidence separate from physical-device validation.

No new UI driver, FV integration, or device-side visual behavior is claimed by
this source audit. It records the verified baseline and implementation boundary.
