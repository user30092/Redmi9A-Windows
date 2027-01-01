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
  size_t Count;
  size_t Index;
  uint16_t SeenIds = 0;

  if ((Payload == NULL) || (ContactCount == NULL) ||
      ((Contacts == NULL) && (ContactCapacity != 0))) {
    return FtsTouchStatusInvalidArgument;
  }

  *ContactCount = 0;
  if (PayloadSize < FTS_TOUCH_HEADER_SIZE) {
    return FtsTouchStatusTruncatedReport;
  }

  if ((Payload[0] & FTS_TOUCH_STATUS_MASK) != FTS_TOUCH_STATUS_READY) {
    return FtsTouchStatusBadHeader;
  }

  Count = (size_t)(Payload[1] & 0x0FU);
  if (Count > FTS_TOUCH_MAX_CONTACTS) {
    return FtsTouchStatusTooManyContacts;
  }

  if (Count > ContactCapacity) {
    return FtsTouchStatusInvalidArgument;
  }

  if (Count > (PayloadSize - FTS_TOUCH_HEADER_SIZE) /
              FTS_TOUCH_RECORD_SIZE) {
    return FtsTouchStatusTruncatedReport;
  }

  if ((Count != 0) && (Contacts == NULL)) {
    return FtsTouchStatusInvalidArgument;
  }

  for (Index = 0; Index < Count; ++Index) {
    const uint8_t *Record =
      &Payload[FTS_TOUCH_HEADER_SIZE + Index * FTS_TOUCH_RECORD_SIZE];
    uint8_t Event = (uint8_t)(Record[0] >> 6);
    uint8_t Id = (uint8_t)(Record[2] >> 4);
    uint16_t X = (uint16_t)(((uint16_t)(Record[0] & 0x0FU) << 8) |
                            Record[1]);
    uint16_t Y = (uint16_t)(((uint16_t)(Record[2] & 0x0FU) << 8) |
                            Record[3]);

    if ((Id >= FTS_TOUCH_MAX_CONTACTS) || (Event > FtsTouchEventContact)) {
      return FtsTouchStatusInvalidContact;
    }

    if ((SeenIds & (uint16_t)(1U << Id)) != 0) {
      return FtsTouchStatusDuplicateContactId;
    }

    if ((X > MaxX) || (Y > MaxY)) {
      return FtsTouchStatusCoordinateOutOfRange;
    }

    SeenIds |= (uint16_t)(1U << Id);
    Contacts[Index].Id = Id;
    Contacts[Index].Event = (FTS_TOUCH_EVENT)Event;
    Contacts[Index].X = X;
    Contacts[Index].Y = Y;
    Contacts[Index].Pressure = Record[4];
    Contacts[Index].Area = (uint8_t)(Record[5] >> 4);
  }

  *ContactCount = Count;
  return FtsTouchStatusOk;
}
