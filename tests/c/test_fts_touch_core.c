#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "FtsTouchCore.h"

static void
SetContact(uint8_t *Record, uint8_t Id, uint8_t Event,
           uint16_t X, uint16_t Y, uint8_t Pressure, uint8_t Area)
{
  Record[0] = (uint8_t)((Event << 6) | ((X >> 8) & 0x0F));
  Record[1] = (uint8_t)X;
  Record[2] = (uint8_t)((Id << 4) | ((Y >> 8) & 0x0F));
  Record[3] = (uint8_t)Y;
  Record[4] = Pressure;
  Record[5] = (uint8_t)(Area << 4);
}

static void
TestSingleContact(void)
{
  uint8_t Payload[9] = {0x90, 0x01, 0};
  FTS_TOUCH_CONTACT Contacts[FTS_TOUCH_MAX_CONTACTS];
  size_t Count = 0;

  SetContact(&Payload[3], 3, FtsTouchEventDown, 321, 987, 42, 7);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                             Contacts, FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusOk);
  assert(Count == 1);
  assert(Contacts[0].Id == 3);
  assert(Contacts[0].Event == FtsTouchEventDown);
  assert(Contacts[0].X == 321);
  assert(Contacts[0].Y == 987);
  assert(Contacts[0].Pressure == 42);
  assert(Contacts[0].Area == 7);
}

static void
TestEmptyReport(void)
{
  const uint8_t Payload[3] = {0x90, 0x00, 0x00};
  size_t Count = 99;

  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                             NULL, 0, &Count) == FtsTouchStatusOk);
  assert(Count == 0);
}

static void
TestMultiContactAndUpEvent(void)
{
  uint8_t Payload[15] = {0x90, 0x02, 0};
  FTS_TOUCH_CONTACT Contacts[2];
  size_t Count = 0;

  SetContact(&Payload[3], 0, FtsTouchEventContact, 720, 1600, 10, 2);
  SetContact(&Payload[9], 9, FtsTouchEventUp, 0, 0, 0, 0);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                             Contacts, 2, &Count) == FtsTouchStatusOk);
  assert(Count == 2);
  assert(Contacts[0].Event == FtsTouchEventContact);
  assert(Contacts[0].X == 720 && Contacts[0].Y == 1600);
  assert(Contacts[1].Id == 9);
  assert(Contacts[1].Event == FtsTouchEventUp);
}

static void
TestMalformedReports(void)
{
  uint8_t Payload[9] = {0x90, 0x01, 0};
  FTS_TOUCH_CONTACT Contacts[FTS_TOUCH_MAX_CONTACTS];
  size_t Count = 0;

  assert(FtsTouchParseReport(Payload, 2, 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusTruncatedReport);

  Payload[0] = 0x80;
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusBadHeader);

  Payload[0] = 0x90;
  Payload[1] = 0x0B;
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusTooManyContacts);

  Payload[1] = 1;
  assert(FtsTouchParseReport(Payload, 8, 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusTruncatedReport);

  SetContact(&Payload[3], 10, FtsTouchEventDown, 10, 10, 1, 1);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusInvalidContact);

  SetContact(&Payload[3], 1, 3, 10, 10, 1, 1);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusInvalidContact);

  SetContact(&Payload[3], 1, FtsTouchEventDown, 721, 10, 1, 1);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600, Contacts,
                             FTS_TOUCH_MAX_CONTACTS, &Count) ==
         FtsTouchStatusCoordinateOutOfRange);
}

static void
TestDuplicateIdsAndCapacity(void)
{
  uint8_t Payload[15] = {0x90, 0x02, 0};
  FTS_TOUCH_CONTACT Contacts[2];
  size_t Count = 0;

  SetContact(&Payload[3], 2, FtsTouchEventDown, 10, 20, 1, 1);
  SetContact(&Payload[9], 2, FtsTouchEventContact, 11, 21, 1, 1);
  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                             Contacts, 2, &Count) ==
         FtsTouchStatusDuplicateContactId);

  assert(FtsTouchParseReport(Payload, sizeof(Payload), 720, 1600,
                             Contacts, 1, &Count) ==
         FtsTouchStatusInvalidArgument);
}

int
main(void)
{
  TestSingleContact();
  TestEmptyReport();
  TestMultiContactAndUpEvent();
  TestMalformedReports();
  TestDuplicateIdsAndCapacity();
  puts("FocalTech touch core tests passed");
  return 0;
}
