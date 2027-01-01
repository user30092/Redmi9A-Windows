# Redmi UEFI Setup visual and interaction design

## Goal and evidence boundary

This document defines an independent Setup interface for the Redmi 9A EDK2 port. It uses familiar desktop-firmware organization (Main, Advanced, Boot, Security, Save & Exit) while adapting the presentation to the phone's 720x1600 portrait display.

The ASUS AMI capsule audit is only a structural audit. It has not recovered its HII/IFR packages or established exact colors, fonts, page hierarchy, or interaction details. Therefore this design does not claim to reproduce ASUS's exact visual appearance. It is a clean-room design using common UEFI Setup conventions; later screenshots or recovered public HII structure may refine it.

## Visual language

- **Canvas:** dark graphite/navy background, with a restrained blue/cyan accent for the active category and selected control.
- **Header:** compact project/device identity ("Redmi 9A UEFI Setup"), firmware build/version and a clear current-page title.
- **Navigation:** five persistent categories: Main, Advanced, Boot, Security, Save & Exit. On the portrait screen they become a vertical category rail or compact stacked tabs; content remains a single readable column.
- **Content:** grouped settings with short labels, current values aligned consistently, and one-line help text where it changes the decision.
- **Status:** bottom status strip for input hints and nonfatal warnings. Avoid decorative animation and avoid showing unverified hardware data as if it were detected.
- **Typography:** use the platform's available console/HII font facilities; prioritize legibility and spacing over tiny dense desktop-style tables. Do not assume a custom font is available until the font package is included in FV.

## Page model

### Main
Read-only platform summary. Only display values backed by real protocols or validated platform data:
- product/codename and SoC identity from platform constants;
- firmware build identifier;
- detected memory only after memory-map/SMBIOS reconciliation;
- boot mode and active boot option when available;
- storage and display fields only when their protocols report them.

Unknown values must be shown as "Not detected" or omitted, never fabricated.

### Advanced
Hardware configuration groups are added only when a corresponding driver and configuration interface exist. Planned group names may include CPU/Platform, Devices, and Power, but no nonfunctional controls should be exposed. A control must either read a real setting or invoke a real supported action.

### Boot
Show the actual EDK2 Boot#### entries and BootOrder. Support one-time boot and persistent order changes only through standard UEFI boot-manager/configuration services. Do not create a fake Windows entry when no valid EFI application has been discovered.

### Security
Show Secure Boot state only when the relevant UEFI variables and protocols can be read. Do not offer toggles until authenticated-variable handling and platform key provisioning are understood. A lock icon or "Enabled" label must never be hardcoded.

### Save & Exit
Provide explicit actions for:
- Save Changes and Exit;
- Discard Changes and Exit;
- Restore Defaults (only after a real default store is defined);
- Boot Override (actual discovered options);
- Reset System (standard ResetSystem service).

Actions that change persistent state require a confirmation screen. "Discard" must restore the form's entry snapshot, not merely close the page.

## Interaction

- **Temporary boot behavior:** firmware enters Setup by default during the current development phase. This is a platform boot-policy choice, not a cosmetic setting.
- **Future button policy:** after the input path is validated, Power + Volume Up enters Setup; normal Power boot continues to the selected Boot#### option. Do not implement this combination until the keypad/GPIO input source and debounce semantics are verified.
- **Navigation:** support directional keys and Enter/Escape where a real keyboard exists. Touchscreen interaction can be added only after the SPI3/touch DXE driver publishes a working input protocol. Do not make the initial Setup dependent on touchscreen.
- **Selection:** focused row has a visible outline/accent; disabled or unavailable settings are not presented as active controls.
- **Confirmation:** destructive or persistent actions use a clear two-choice confirmation with the default focus on Cancel/No.
- **Timeout:** no automatic exit from Setup while a user is interacting. If an automatic boot timeout is later added, it must be visible and cancellable.

## Implementation plan

1. Keep the existing EDK2 HII Database, SetupBrowser and UiApp components as the baseline; do not copy any ASUS modules or binaries.
2. Add a Dandelion-owned HII formset and string package with the five page groups and only evidence-backed read-only information initially.
3. Add a platform Setup entry path in BDS and make the initial development boot policy enter Setup without pretending the Windows path is ready.
4. Wire Boot page actions to the standard UEFI Boot Manager interfaces and add tests for BootOrder/Boot#### handling.
5. Add writable configuration questions only with a real varstore, ConfigAccess implementation, validation, defaults, and save/discard tests.
6. Integrate the HII driver/application into the active DSC and FV; run host tests, EDK2 module build, full platform build and FV inspection.
7. Add touch navigation only after the touchscreen driver and EFI input protocol are validated independently.

## Acceptance criteria

- Every visible value has a documented source.
- Every active control performs a real operation; no placeholder menu items.
- Save, discard, defaults and reset have distinct, tested semantics.
- Setup opens reliably without requiring a touchscreen.
- The HII package and its owning module are present in the produced FV.
- CI build success is reported separately from handset testing.
- No exact ASUS visual match is claimed without extracted HII/IFR evidence or user-provided screenshots.

## Current implementation status

Design specification only. The current platform already includes EDK2's generic UiApp, SetupBrowserDxe, HiiDatabaseDxe and DisplayEngineDxe. It does not yet include a Redmi-owned Setup formset or a verified graphical Setup application. The current BDS callback displays a boot-progress hint, not a complete Setup UI.
