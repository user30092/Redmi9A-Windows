#include <Library/NvtTouchCore.h>
NVT_TOUCH_STATUS
NvtTouchParseReport(
  const uint8_t *Payload,
  size_t PayloadSize,
  uint16_t MaxX,
  uint16_t MaxY,
  DANDELION_TOUCH_CONTACT *Contacts,
  size_t ContactCapacity,
  size_t *ContactCount
  )
{
  size_t Slot;
  size_t ParsedCount = 0;
  uint16_t SeenIds = 0;
  if ((Payload == NULL) || (ContactCount == NULL) ||
      ((Contacts == NULL) && (ContactCapacity != 0))) {
    return NvtTouchStatusInvalidArgument;
  }
  *ContactCount = 0;
  if (PayloadSize < NVT_TOUCH_REPORT_SIZE) {
    return NvtTouchStatusTruncatedReport;
  }
  /* Validate the active set before writing any output. */
  for (Slot = 0; Slot < NVT_TOUCH_SLOT_COUNT; ++Slot) {
    const uint8_t *Record = &Payload[Slot * NVT_TOUCH_SLOT_SIZE];
    uint8_t Id = (uint8_t)(Record[0] >> 3);
    uint8_t Event = (uint8_t)(Record[0] & 0x07U);
    uint16_t X;
    uint16_t Y;
    if ((Id == 0) || (Id > DANDELION_TOUCH_MAX_CONTACTS)) {
      continue;
    }
    if ((Event != DandelionTouchContactDown) &&
        (Event != DandelionTouchContactMove)) {
      continue;
    }
    if ((SeenIds & (uint16_t)(1U << (Id - 1U))) != 0) {
      return NvtTouchStatusDuplicateContactId;
    }
    X = (uint16_t)(((uint16_t)Record[1] << 4) | (Record[3] >> 4));
    Y = (uint16_t)(((uint16_t)Record[2] << 4) | (Record[3] & 0x0FU));
    if ((X > MaxX) || (Y > MaxY)) {
      return NvtTouchStatusCoordinateOutOfRange;
    }
    SeenIds |= (uint16_t)(1U << (Id - 1U));
    ++ParsedCount;
  }
  if (ParsedCount > ContactCapacity) {
    return NvtTouchStatusOutputCapacity;
  }
  if ((ParsedCount != 0) && (Contacts == NULL)) {
    return NvtTouchStatusInvalidArgument;
  }
  ParsedCount = 0;
  for (Slot = 0; Slot < NVT_TOUCH_SLOT_COUNT; ++Slot) {
    const uint8_t *Record = &Payload[Slot * NVT_TOUCH_SLOT_SIZE];
    uint8_t Id = (uint8_t)(Record[0] >> 3);
    uint8_t Event = (uint8_t)(Record[0] & 0x07U);
    if ((Id == 0) || (Id > DANDELION_TOUCH_MAX_CONTACTS) ||
        ((Event != DandelionTouchContactDown) &&
         (Event != DandelionTouchContactMove))) {
      continue;
    }
    Contacts[ParsedCount].Id = (uint8_t)(Id - 1U);
    Contacts[ParsedCount].State = (DANDELION_TOUCH_CONTACT_STATE)Event;
    Contacts[ParsedCount].X =
      (uint16_t)(((uint16_t)Record[1] << 4) | (Record[3] >> 4));
    Contacts[ParsedCount].Y =
      (uint16_t)(((uint16_t)Record[2] << 4) | (Record[3] & 0x0FU));
    ++ParsedCount;
  }
  *ContactCount = ParsedCount;
  return NvtTouchStatusOk;
}
