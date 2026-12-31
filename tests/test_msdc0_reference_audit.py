from __future__ import annotations

import unittest

from tools.msdc0_reference_audit import audit_source


REFERENCE_LIKE_SOURCE = r"""
#define MSDC0_BASE 0x11230000U
#define MSDC_SRC_CLK_HZ 400000000U
#define MSDC_DMA_SA_HIGH 0x8C
#define MSDC_FAKE_R1_READY 0x00000900U
typedef struct { UINT32 Ptr; } DMA_DESC;
STATIC BOOLEAN mPendingValid;
STATIC UINT32 mCachedResp[4];
STATIC EFI_STATUS Transfer (EFI_LBA Lba, UINTN Length) {
  UINT32 Remaining = (UINT32)(Length / 512U);
  UINT32 Argument = (UINT32)Lba;
  return EFI_SUCCESS;
}
STATIC EFI_STATUS MsdcSendCommand (VOID) {
  mPendingValid = TRUE;
  mCachedResp[0] = MSDC_FAKE_R1_READY;
  return EFI_SUCCESS;
}
STATIC BOOLEAN MsdcIsCardPresent (VOID) { return TRUE; }
STATIC BOOLEAN MsdcIsReadOnly (VOID) { return FALSE; }
"""


class Msdc0ReferenceAuditTests(unittest.TestCase):
    def test_detects_porting_assumptions(self) -> None:
        report = audit_source(REFERENCE_LIKE_SOURCE)
        detected = {item["id"] for item in report["findings"] if item["detected"]}
        self.assertEqual(
            detected,
            {
                "MSDC0_BASE",
                "FAKE_R1",
                "DEFERRED_DATA_COMMAND",
                "DMA_32BIT_DESCRIPTORS",
                "LENGTH_TRUNCATION",
                "LBA_TRUNCATION",
                "FIXED_CLOCK_ASSUMPTION",
                "CARD_PRESENCE_ASSUMPTION",
            },
        )
        self.assertEqual(report["port_decision"], "REFERENCE_ONLY_BLOCKED")

    def test_reports_line_numbers(self) -> None:
        report = audit_source(REFERENCE_LIKE_SOURCE)
        by_id = {item["id"]: item for item in report["findings"]}
        self.assertEqual(by_id["MSDC0_BASE"]["line"], 2)
        self.assertIsInstance(by_id["FAKE_R1"]["line"], int)

    def test_clean_source_has_no_detected_findings(self) -> None:
        report = audit_source("STATIC EFI_STATUS EntryPoint (VOID) { return EFI_SUCCESS; }")
        self.assertEqual(report["finding_count"], 0)
        self.assertTrue(all(not item["detected"] for item in report["findings"]))


if __name__ == "__main__":
    unittest.main()
