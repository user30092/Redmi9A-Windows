#include "FtsTouchCore.h"

FTS_TOUCH_STATUS
FtsTouchParseReport(
  const uint8_t *Payload,
  size_t PayloadSize,
  uint16_t MaxX,
  uint16_t MaxY,
  FTS_TOUCH_CONTACT *Contacts,
  size_t ContactCapacity,
  size_t *ContactCount
  )
{
  size_t Index;
  size_t ParsedCount = 0;
  size_t ActiveCount = 0;
  uint16_t SeenIds = 0;

  if ((Payload == NULL) || (ContactCount == NULL) ||
      ((Contacts == NULL) && (ContactCapacity != 0))) {
    return FtsTouchStatusInvalidArgument;
  }

  *ContactCount = 0;
  if (PayloadSize < FTS_TOUCH_REPORT_SIZE) {
    return FtsTouchStatusTruncatedReport;
  }

  if ((Payload[0] & FTS_TOUCH_STATUS_MASK) != FTS_TOUCH_STATUS_READY) {
    return FtsTouchStatusBadHeader;
  }

  if ((Payload[1] & 0x0FU) > FTS_TOUCH_MAX_CONTACTS) {
    return FtsTouchStatusTooManyContacts;
  }

  /*
   * Linux walks all ten slots until it sees an ID >= 0x0A. The point-count
   * nibble counts active contacts, not the number of records: UP records
   * can remain in the report when the active count is zero.
   */
  for (Index = 0; Index < FTS_TOUCH_MAX_CONTACTS; ++Index) {
    const uint8_t *Record =
      &Payload[FTS_TOUCH_HEADER_SIZE + Index * FTS_TOUCH_RECORD_SIZE];
    uint8_t Event = (uint8_t)(Record[0] >> 6);
    uint8_t Id = (uint8_t)(Record[2] >> 4);
    uint16_t X;
    uint16_t Y;

    if (Id >= FTS_TOUCH_MAX_CONTACTS) {
      break;
    }

    if (Event > FtsTouchEventContact) {
      return FtsTouchStatusInvalidContact;
    }

    if ((SeenIds & (uint16_t)(1U << Id)) != 0) {
      return FtsTouchStatusDuplicateContactId;
    }

    X = (uint16_t)(((uint16_t)(Record[0] & 0x0FU) << 8) | Record[1]);
    Y = (uint16_t)(((uint16_t)(Record[2] & 0x0FU) << 8) | Record[3]);
    if ((X > MaxX) || (Y > MaxY)) {
      return FtsTouchStatusCoordinateOutOfRange;
    }

    if ((Event == FtsTouchEventDown) || (Event == FtsTouchEventContact)) {
      ++ActiveCount;
    }

    SeenIds |= (uint16_t)(1U << Id);
    ++ParsedCount;
  }

  if ((ActiveCount != 0) && ((Payload[1] & 0x0FU) == 0)) {
    return FtsTouchStatusInvalidContact;
  }

  if (ParsedCount > ContactCapacity) {
    return FtsTouchStatusInvalidArgument;
  }

  if ((ParsedCount != 0) && (Contacts == NULL)) {
    return FtsTouchStatusInvalidArgument;
  }

  for (Index = 0; Index < ParsedCount; ++Index) {
    const uint8_t *Record =
      &Payload[FTS_TOUCH_HEADER_SIZE + Index * FTS_TOUCH_RECORD_SIZE];

    Contacts[Index].Id = (uint8_t)(Record[2] >> 4);
    Contacts[Index].Event = (FTS_TOUCH_EVENT)(Record[0] >> 6);
    Contacts[Index].X =
      (uint16_t)(((uint16_t)(Record[0] & 0x0FU) << 8) | Record[1]);
    Contacts[Index].Y =
      (uint16_t)(((uint16_t)(Record[2] & 0x0FU) << 8) | Record[3]);
    Contacts[Index].Pressure = Record[4];
    Contacts[Index].Area = (uint8_t)(Record[5] >> 4);
  }

  *ContactCount = ParsedCount;
  return FtsTouchStatusOk;
}
