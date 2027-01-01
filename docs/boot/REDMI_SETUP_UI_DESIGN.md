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
2. The first read-only HII FormSet is implemented. Extend it with additional page groups only when each displayed value is backed by a real platform protocol or verified source.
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

Design specification plus first implementation milestone. The platform includes EDK2's generic UiApp, SetupBrowserDxe, HiiDatabaseDxe and DisplayEngineDxe. `DandelionSetupDxe` now publishes a read-only FormSet and the platform integration helper adds a FrontPage external REF. The full FV build, runtime HII registration, browser navigation and graphical presentation are not yet verified. The current BDS callback's boot-progress hint is not a complete Setup UI.

## Screen geometry and component specification

The first target is the panel's native 720x1600 portrait mode. The UI must remain usable at a lower GOP mode: dimensions below are logical layout targets, not assumptions that GOP exposes a particular resolution.

### Layout zones

| Zone | Target height | Content |
|---|---:|---|
| Header | 112 px | Redmi 9A UEFI Setup, firmware identity, current page |
| Category navigation | 104 px | Five categories, one active item |
| Main content | Flexible | One-column groups and values |
| Help panel | 176 px | Context help for the focused item; hidden when empty |
| Footer | 88 px | Available key actions and status |

Use a 24 px outer horizontal margin and 16 px vertical spacing between groups. Keep interactive row height at least 64 px. Text must not be clipped; long device paths and firmware identifiers may wrap or be shortened only when the full value remains available through a detail view or serial log.

### Wireframe

```text
┌──────────────────────────────────────┐
│ REDMI 9A                         UEFI │
│ Firmware Setup  ·  build identifier  │
├──────────────────────────────────────┤
│ MAIN  ADVANCED  BOOT  SECURITY  EXIT │
├──────────────────────────────────────┤
│ SYSTEM INFORMATION                   │
│                                      │
│ Product             Redmi 9A         │
│ Platform            dandelion        │
│ SoC                 MT6762G          │
│ Firmware            [build value]    │
│                                      │
│ BOOT INFORMATION                     │
│                                      │
│ Boot mode           [detected value] │
│ Boot option         [detected value] │
│                                      │
├──────────────────────────────────────┤
│ HELP                                 │
│ Select an item to view its details.  │
├──────────────────────────────────────┤
│  ↑↓ Select     ENTER Open     ESC Back│
└──────────────────────────────────────┘
```

The bracketed values in this wireframe are field slots, not literal defaults. Runtime code must omit a field or show an explicit unavailable state when its source protocol does not provide a value. The sample is a layout contract, not a claim that those runtime fields are currently implemented.

### Visual tokens

| Token | Initial value | Use |
|---|---|---|
| Canvas | #101722 | Main background |
| Surface | #182331 | Header, groups and help panel |
| Primary text | #E8EEF5 | Titles and values |
| Secondary text | #A7B5C5 | Labels and help |
| Accent | #36A9E8 | Active category and focus |
| Divider | #2B3A4B | Group separation |
| Warning | #E6B450 | Nonfatal platform warnings |
| Error | #E06C75 | Action failures |

These are design tokens, not claims about existing GOP palette support. The renderer must map them to the actual display path and degrade to a high-contrast text layout if graphical rendering is unavailable. Avoid gradients, transparency, animation, tiny text, and color-only status indicators.

### Focus and navigation behavior

- Exactly one focus target is active at a time; category focus and page-item focus are visually distinct.
- Up/Down moves within the current list; Left/Right changes category only when focus is on the category rail; Enter activates; Escape returns to the previous level.
- Tab may move between navigation, content, and action regions when the active input protocol reports it.
- Every focused item has both an accent marker and a visible outline; focus is not conveyed by color alone.
- The initial focus is the first page heading or first available item, never a hidden or disabled control.
- On a page with no available controls, navigation still exposes the page title and a concise explanation of why the page has no configurable items.
- Touch hit targets must use the same focus/action model as keyboard input; touch must not introduce a separate, untested action path.

### Content and typography rules

- Use a two-column label/value row only when both columns remain readable; otherwise stack the value below its label.
- Keep labels concise and values left-aligned for predictable scanning on a narrow panel.
- Use one consistent title scale, one body scale, and one secondary/help scale. Do not solve overflow by shrinking text below legibility.
- Use the HII/console font facilities available in the pinned EDK2 build. A custom font is out of scope until its package, licensing, rendering path, and FV inclusion are verified.
- Show build identifiers exactly as reported by the build metadata. Do not synthesize a firmware version from the date or Git branch.

## Implementation boundary for the first visual milestone

The first code milestone should be a read-only Main page and a real category shell, not a mock settings screen. It must have:
1. a Dandelion-owned HII package with localized strings and VFR form definitions;
2. a verified browser invocation path from the existing BDS/UiApp flow;
3. only fields backed by constants or installed protocols;
4. a keyboard-accessible focus path;
5. a module entry in the active DSC and FV;
6. host-side checks for form identifiers, string references, and the absence of unsupported writable questions.

Boot, Security, Advanced and Save & Exit pages can be added incrementally once their underlying services and action semantics are implemented. The HII package being present in FV is not sufficient evidence that the page is reachable; CI must verify both module inclusion and the intended invocation path.

## Implementation evidence references

The pinned platform's existing HII Database, DisplayEngine, SetupBrowser and UiApp modules, plus the Boot Manager Menu key path, are documented in [REDMI_SETUP_STACK_AUDIT.md](REDMI_SETUP_STACK_AUDIT.md).

The exact generic UiApp entry, FrontPage VFR structure, HII registration, FormBrowser2 invocation, font setup and GOP/text-mode constraints are documented in [REDMI_SETUP_RENDERING_AUDIT.md](REDMI_SETUP_RENDERING_AUDIT.md). That audit distinguishes what can be adapted through VFR/UNI from a separate custom pixel renderer.
