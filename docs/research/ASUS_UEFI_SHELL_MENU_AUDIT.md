# ASUS Setup: UEFI Shell menu entry audit

**Reference image:** user-supplied ASUS F1A55-M-LK-R2 firmware capsule, file name
`F1A55-M-LK-R2-ASUS-5602.CAP`.

**Purpose:** document the observed distinction between an ASUS Setup menu item labelled
`UEFI Shell` and an actually present, loadable UEFI Shell application. This is a
read-only research note; it does not authorize copying ASUS binaries or adding an
unverified Shell entry to Redmi Setup.

## Observation reported by the device owner

The owner reports that the ASUS firmware Setup interface contains a `UEFI Shell`
item, but the Shell itself is not present/usable. No screenshot or direct runtime
capture of the ASUS board is attached to this repository note yet. Accordingly,
the exact page, label spelling, enabled/disabled appearance, selection response,
and whether the item is visible on every boot remain **unverified**.

This observation must not be silently converted into the claim that the firmware
contains a Shell executable. A visible menu label, a UEFI Boot#### variable, and
an executable EFI image are three separate things.

## Three layers to distinguish

1. **Setup presentation (HII/IFR or vendor Setup code).** A form can draw a text
   label or action independently of whether a matching EFI application is installed.
2. **Boot option state (Boot#### / BootOrder).** A boot option can point to a
   firmware-volume file, a filesystem path, or another device path. It can be
   stale, invalid, hidden from a particular UI, or point to a file that cannot
   be loaded.
3. **Executable payload.** A working Shell requires a valid EFI application
   compatible with the platform architecture and a resolvable device path. For
   an FV-resident Shell, the referenced file GUID must identify an actual FFS
   file containing a loadable PE/COFF EFI application.

Therefore, the mere presence of the string `UEFI Shell` in a capsule, NVRAM
dump, or Setup screen is not proof of an executable Shell payload.

## Current binary evidence

The earlier structural audit of the ASUS capsule identified four top-level
Firmware Volumes and performed a preliminary top-level FFS walk. That pass did
**not** fully decompress all compressed or GUID-defined sections, extract all
HII package lists, or associate every formset with its owning module. See
[ASUS AMI Setup reference firmware audit](ASUS_AMI_SETUP_REFERENCE_AUDIT.md).

As a result, this audit does not yet establish any of the following:

- whether an ASUS HII form contains a Shell-labelled action or text;
- whether a Shell-related `Boot####` variable exists in the saved NVRAM state;
- whether the Shell file GUID is present in any firmware volume;
- whether a Shell executable exists but is omitted, disabled, or unreachable;
- whether selecting the menu item attempts a boot and then fails;
- whether the menu item is only a generic entry shown by the AMI/TSE UI.

A complete answer requires the missing extraction and/or a direct firmware-interface
observation. A raw string scan alone is not sufficient.

## EDK2 comparison: what the Redmi reference port actually does

The pinned upstream source used by this project is
`ajejdsn/edk2-blossom` at commit
`b99487933692aec307304bd1d80d8d395aa8f972`.

In that source tree:

- `MT6765Pkg/MT6765Pkg.dsc` lists
  `ShellPkg/Application/Shell/Shell.inf` (line 282 in the pinned revision).
- `MT6765Pkg/MT6765Pkg.fdf` lists the same Shell INF for inclusion in the FV
  (line 199).
- `MT6765Pkg/Library/PlatformBootManagerLib/PlatformBm.c` defines
  `PlatformRegisterFvBootOption()` and calls it with
  `gUefiShellFileGuid`, the description `UEFI Shell`, and
  `LOAD_OPTION_ACTIVE` from `PlatformRegisterOptionsAndKeys()`.

This is a concrete example of all three implementation layers being wired
together in source: build component, FV placement, and Boot#### registration.
It is **not** evidence about the ASUS firmware's implementation.

The Redmi9A-Windows integration script currently removes the upstream Shell
component and removes the corresponding BDS registration. This is an intentional
project-build policy in the current branch, not evidence that upstream EDK2 lacks
a Shell implementation. The ASUS observation must not be used as a reason to
restore Shell in the Redmi image. Shell inclusion remains a separate project
decision and should only be changed if explicitly requested.

## Hypotheses to test (not findings)

The ASUS screen observation is consistent with several different implementations:

- **Static or unconditional HII item:** the label is always rendered, while the
  action's target is absent.
- **Stale Boot#### entry:** the UI enumerates a boot option whose device path no
  longer resolves to a valid image.
- **Conditional/hidden payload:** a Shell image exists in a different FV or
  external filesystem, but the current configuration cannot locate it.
- **Vendor UI placeholder:** AMI/TSE renders a generic Shell action without a
  corresponding payload on this board configuration.

No hypothesis is preferred until the HII/IFR, NVRAM, FV and runtime evidence can
be correlated.

## Required follow-up evidence

1. **Screen evidence:** photographs of the ASUS Setup page showing the item,
   surrounding entries, selected state, and any response after selecting it.
2. **HII/IFR evidence:** decompress relevant FFS sections, locate HII package
   lists, extract Forms and Strings packages, and parse IFR. Record the owning
   FFS file GUID and formset GUID for the relevant form.
3. **NVRAM evidence:** obtain a read-only dump of `BootOrder` and each referenced
   `Boot####` load option. Decode attributes, description, and the complete
   device path. Do not infer a boot option from the visible label alone.
4. **FV evidence:** search all decompressed FV contents for the Shell file GUID
   and inspect the corresponding FFS file type and PE/COFF image. Verify its
   machine type and entry point using a proper firmware-volume parser.
5. **Runtime evidence:** if the board can be tested, record whether selecting the
   item returns an error, falls through to another option, or never invokes a
   load attempt. Do not infer this behavior from a static image.

Each result must record the tool/version, input SHA-256, exact offsets/GUIDs,
and whether it is static binary evidence or a runtime observation.

## Redmi Setup design rule

For Redmi Setup, do not draw a functional-looking `UEFI Shell` item unless the
project has deliberately implemented and validated the complete path:

- Shell application included in the active FV;
- correct Shell file GUID and FV file;
- platform BDS registration or another verified launch mechanism;
- a real Boot Manager/Setup action that resolves and launches the image;
- build-time checks proving the FV contains the expected file.

If the Shell is intentionally excluded, omit the item or show a clearly
non-actionable research/status note outside the user-facing boot menu. Do not
ship a dead menu action that imitates the ASUS observation.

## Evidence status

| Claim | Status |
|---|---|
| ASUS Setup has a Shell-labelled item | Owner-reported observation; screenshot pending |
| ASUS Shell executable is absent/unusable | Owner-reported observation; exact failure mode pending |
| ASUS HII/IFR form defining the item | Not extracted |
| ASUS Boot#### entry for Shell | Not inspected |
| ASUS FV contains a Shell executable | Not established |
| Upstream EDK2 reference includes Shell in DSC/FDF | Confirmed from pinned source |
| Upstream EDK2 reference registers Shell as Boot#### | Confirmed from pinned source |
| Current Redmi integration removes Shell component/registration | Confirmed from project integration logic |
| ASUS behavior reproduced in Redmi Setup | Not implemented; explicitly not a current goal |

No ASUS firmware was modified or flashed. No claim is made that the ASUS menu
item and the upstream EDK2 Boot#### registration use the same mechanism.
