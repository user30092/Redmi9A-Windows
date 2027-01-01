#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "NvtTouchCore.h"
static void InitReport(uint8_t *Report) {
  memset(Report, 0, NVT_TOUCH_REPORT_SIZE);
}
static void SetContact(uint8_t *Record, uint8_t Id, uint8_t Event,
                       uint16_t X, uint16_t Y) {
  Record[0] = (uint8_t)((Id << 3) | Event);
  Record[1] = (uint8_t)(X >> 4);
  Record[2] = (uint8_t)(Y >> 4);
  Record[3] = (uint8_t)(((X & 0x0FU) << 4) | (Y & 0x0FU));
  Record[4] = 0;
  Record[5] = 0;
}
static void TestSingleAndMultiContact(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t Count = 0;
  InitReport(Report);
  SetContact(&Report[0], 1, DandelionTouchContactDown, 321, 987);
  SetContact(&Report[6], 10, DandelionTouchContactMove, 719, 1599);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusOk);
  assert(Count == 2);
  assert(Contacts[0].Id == 0 && Contacts[0].State == DandelionTouchContactDown);
  assert(Contacts[0].X == 321 && Contacts[0].Y == 987);
  assert(Contacts[1].Id == 9 && Contacts[1].State == DandelionTouchContactMove);
  assert(Contacts[1].X == 719 && Contacts[1].Y == 1599);
}
static void TestAllTenContacts(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t Index;
  size_t Count = 0;
  InitReport(Report);
  for (Index = 0; Index < DANDELION_TOUCH_MAX_CONTACTS; ++Index) {
    SetContact(&Report[Index * NVT_TOUCH_SLOT_SIZE], (uint8_t)(Index + 1),
               DandelionTouchContactMove, (uint16_t)(Index * 10),
               (uint16_t)(Index * 20));
  }
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusOk);
  assert(Count == DANDELION_TOUCH_MAX_CONTACTS);
  for (Index = 0; Index < DANDELION_TOUCH_MAX_CONTACTS; ++Index) {
    assert(Contacts[Index].Id == (uint8_t)Index);
    assert(Contacts[Index].State == DandelionTouchContactMove);
    assert(Contacts[Index].X == (uint16_t)(Index * 10U));
    assert(Contacts[Index].Y == (uint16_t)(Index * 20U));
  }
}
static void TestReleaseAndIgnoredSlots(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t Count = 99;
  InitReport(Report);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusOk);
  assert(Count == 0);
  SetContact(&Report[0], 2, 0, 100, 200);
  SetContact(&Report[6], 11, DandelionTouchContactDown, 100, 200);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusOk);
  assert(Count == 0);
}
static void TestBoundsAndMalformedInput(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t Count = 0;
  InitReport(Report);
  assert(NvtTouchParseReport(Report, sizeof(Report) - 1, 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusTruncatedReport);
  SetContact(&Report[0], 1, DandelionTouchContactDown, 720, 10);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusCoordinateOutOfRange);
  InitReport(Report);
  SetContact(&Report[0], 1, DandelionTouchContactDown, 10, 1600);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts,
                             DANDELION_TOUCH_MAX_CONTACTS, &Count) == NvtTouchStatusCoordinateOutOfRange);
}
static void TestDuplicateIdsAndCapacity(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contacts[1];
  size_t Count = 0;
  InitReport(Report);
  SetContact(&Report[0], 3, DandelionTouchContactDown, 10, 20);
  SetContact(&Report[6], 3, DandelionTouchContactMove, 11, 21);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts, 1,
                             &Count) == NvtTouchStatusDuplicateContactId);
  InitReport(Report);
  SetContact(&Report[0], 1, DandelionTouchContactDown, 10, 20);
  SetContact(&Report[6], 2, DandelionTouchContactMove, 11, 21);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, Contacts, 1,
                             &Count) == NvtTouchStatusOutputCapacity);
}
static void TestWatchdogRecoverySequence(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  NVT_TOUCH_RECOVERY_STATE State = {0};
  size_t Index;
  InitReport(Report);
  for (Index = 0; Index < 6; ++Index) {
    Report[Index] = (Index & 1U) ? 0xFEU : 0xFDU;
  }
  for (Index = 0; Index < NVT_TOUCH_WDT_RECOVERY_THRESHOLD; ++Index) {
    assert(NvtTouchCheckWatchdogRecovery(Report, sizeof(Report), &State) == 0);
  }
  assert(NvtTouchCheckWatchdogRecovery(Report, sizeof(Report), &State) == 1);
  assert(State.ConsecutiveReports == 0);
  assert(NvtTouchCheckWatchdogRecovery(Report, sizeof(Report), &State) == 0);
  Report[5] = 0;
  assert(NvtTouchCheckWatchdogRecovery(Report, sizeof(Report), &State) == 0);
  assert(State.ConsecutiveReports == 0);
  assert(NvtTouchCheckWatchdogRecovery(Report, 5, &State) == 0);
  assert(State.ConsecutiveReports == 0);
}
static void TestNullArguments(void) {
  uint8_t Report[NVT_TOUCH_REPORT_SIZE];
  DANDELION_TOUCH_CONTACT Contact;
  size_t Count = 0;
  InitReport(Report);
  assert(NvtTouchParseReport(NULL, sizeof(Report), 719, 1599, &Contact, 1,
                             &Count) == NvtTouchStatusInvalidArgument);
  assert(NvtTouchParseReport(Report, sizeof(Report), 719, 1599, &Contact, 1,
                             NULL) == NvtTouchStatusInvalidArgument);
}
int main(void) {
  TestSingleAndMultiContact();
  TestAllTenContacts();
  TestReleaseAndIgnoredSlots();
  TestBoundsAndMalformedInput();
  TestDuplicateIdsAndCapacity();
  TestWatchdogRecoverySequence();
  TestNullArguments();
  puts("Novatek touch core tests passed");
  return 0;
}
