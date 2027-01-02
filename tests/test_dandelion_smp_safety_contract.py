"""Guardrails: keep SMP disabled while the fork-specific PrePi path is unsafe.

These tests document the active SEC implementation and its current limits.
They do not prove secondary-CPU startup and must be revised only alongside
a complete, validated SMP implementation.
"""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DSC = ROOT / "DandelionPkg/Devices/dandelion.dsc"
BASE_DSC = ROOT / "vendor/edk2-blossom/MT6765Pkg/MT6765Pkg.dsc"
PREPI_INF = ROOT / "vendor/edk2-blossom/MT6765Pkg/PrePi/PeiUniCore.inf"
PREPI_C = ROOT / "vendor/edk2-blossom/MT6765Pkg/PrePi/PrePi.c"
PREPI = ROOT / "vendor/edk2-blossom/MT6765Pkg/PrePi/AArch64/ModuleEntryPoint.S"
MP_LIB = ROOT / "vendor/edk2-blossom/MT6765Pkg/Library/MT6765PkgLib/MT6765Pkg.c"
MADT = ROOT / "vendor/edk2-blossom/MT6765Pkg/AcpiTables/Madt.aslc"


def active_pcd(text, name):
    values = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        match = re.match(r"\\s*" + re.escape(name) + r"\\|([^#\\s]+)", line)
        if match:
            values.append(match.group(1))
    return values[-1] if values else None


class DandelionSmpSafetyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsc = DSC.read_text(encoding="utf-8")
        cls.base_dsc = BASE_DSC.read_text(encoding="utf-8")
        cls.prepi_inf = PREPI_INF.read_text(encoding="utf-8")
        cls.prepi_c = PREPI_C.read_text(encoding="utf-8")
        cls.prepi = PREPI.read_text(encoding="utf-8")
        cls.mp_lib = MP_LIB.read_text(encoding="utf-8")
        cls.madt = MADT.read_text(encoding="utf-8")

    def test_platform_remains_single_core_until_startup_is_fixed(self):
        self.assertEqual(active_pcd(self.dsc, "gArmPlatformTokenSpaceGuid.PcdCoreCount"), "1")
        self.assertEqual(active_pcd(self.dsc, "gArmPlatformTokenSpaceGuid.PcdClusterCount"), "1")
        self.assertIn("SMP/PSCI are validated", self.dsc)

    def test_active_sec_module_is_fork_specific_prepi_not_stock_mp_prepi(self):
        # The DSC's UniCore-named INF is a custom fork implementation.
        self.assertIn("MT6765Pkg/PrePi/PeiUniCore.inf", self.base_dsc)
        self.assertNotIn("MT6765Pkg/PrePi/PeiMPCore.inf", self.base_dsc)
        self.assertIn("BASE_NAME                      = PrePi", self.prepi_inf)
        self.assertIn("  PrePi.c", self.prepi_inf)
        self.assertIn("  AArch64/ModuleEntryPoint.S", self.prepi_inf)
        self.assertNotIn("MainUniCore.c", self.prepi_inf)
        self.assertNotIn("MainMPCore.c", self.prepi_inf)

    def test_custom_c_entry_has_no_primary_secondary_dispatch(self):
        self.assertRegex(
            self.prepi_c,
            r"CEntryPoint\\s*\\(\\s*IN\\s+VOID\\s*\\*FdtBlob\\s*\\)",
        )
        self.assertIn("Main(0, FdtBlob)", self.prepi_c)
        self.assertNotIn("ArmPlatformIsPrimaryCore", self.prepi_c)
        self.assertNotIn("SecondaryMain", self.prepi_c)
        self.assertNotIn("PSCI_CPU_ON", self.prepi_c)

    def test_prepi_currently_assigns_same_stack_to_every_cpu(self):
        # The MPIDR-derived index is calculated, but is not used in stack setup.
        self.assertIn("mrs x3, mpidr_el1", self.prepi)
        self.assertIn("mov x19, x0", self.prepi)
        self.assertIn("ldr x0, _StackBase", self.prepi)
        self.assertIn("ldr x1, _StackSize", self.prepi)
        self.assertIn("add sp, x4, #0", self.prepi)
        self.assertNotIn("ArmPlatformStackSet", self.prepi)
        self.assertNotRegex(self.prepi, r"(?i)(?:stackbase|stack_base).{0,80}(?:x19|cpuindex)")

    def test_sgi_feature_is_declared_but_not_consumed_by_custom_prepi(self):
        self.assertIn("PcdSendSgiToBringUpSecondaryCores", self.prepi_inf)
        self.assertNotIn("PcdSendSgiToBringUpSecondaryCores", self.prepi_c)
        self.assertNotIn("ArmGicSendSgiTo", self.prepi_c)

    def test_prepi_vbar_write_uses_currentel_value_not_vector_base(self):
        self.assertIn("mrs x0, CurrentEl", self.prepi)
        self.assertIn("msr vbar_el1, x0", self.prepi)
        self.assertNotIn("msr vbar_el1, x1", self.prepi)

    def test_pei_mp_core_table_has_only_one_active_entry(self):
        active = re.search(
            r"ARM_CORE_INFO\\s+mHiKey960InfoTable\\s*\\[\\]\\s*=\\s*\\{(.*?)\\n\\};",
            self.mp_lib,
            re.S,
        )
        self.assertIsNotNone(active)
        body = re.sub(r"/\\*.*?\\*/", "", active.group(1), flags=re.S)
        self.assertEqual(len(re.findall(r"// Cluster 0, Core 0", body)), 1)
        self.assertIn("Only support one cluster", self.mp_lib)

    def test_madt_exposes_one_gicc(self):
        self.assertIn("GicInterfaces[1]", self.madt)
        self.assertEqual(len(re.findall(r"EFI_ACPI_5_1_GICC_STRUCTURE_INIT", self.madt)), 1)

    def test_gicr_discovery_range_is_two_megabytes_in_pinned_platform(self):
        self.assertIn("0x00200000", self.madt)


if __name__ == "__main__":
    unittest.main()
