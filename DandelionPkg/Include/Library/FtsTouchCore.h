#ifndef FTS_TOUCH_CORE_H_
#define FTS_TOUCH_CORE_H_

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define FTS_TOUCH_MAX_CONTACTS 10U
#define FTS_TOUCH_RECORD_SIZE 6U
#define FTS_TOUCH_HEADER_SIZE 3U
#define FTS_TOUCH_STATUS_MASK 0xF0U
#define FTS_TOUCH_STATUS_READY 0x90U

typedef enum {
  FtsTouchEventDown = 0,
  FtsTouchEventUp = 1,
  FtsTouchEventContact = 2
} FTS_TOUCH_EVENT;

typedef enum {
  FtsTouchStatusOk = 0,
  FtsTouchStatusInvalidArgument,
  FtsTouchStatusBadHeader,
  FtsTouchStatusTooManyContacts,
  FtsTouchStatusTruncatedReport,
  FtsTouchStatusInvalidContact,
  FtsTouchStatusDuplicateContactId,
  FtsTouchStatusCoordinateOutOfRange
} FTS_TOUCH_STATUS;

typedef struct {
  uint8_t Id;
  FTS_TOUCH_EVENT Event;
  uint16_t X;
  uint16_t Y;
  uint8_t Pressure;
  uint8_t Area;
} FTS_TOUCH_CONTACT;

/*
 * Parse the FocalTech FT8006S-family point-report payload used by the
 * dandelion Linux driver. Payload begins at the status byte (Linux buf[1]):
 * status, point-count, then six-byte contact records.
 *
 * MaxX/MaxY are inclusive bounds from the active platform description.
 * This routine performs no bus I/O, GPIO access, interrupt handling, or
 * coordinate scaling. It is safe to exercise with host-side test vectors.
 */
FTS_TOUCH_STATUS
FtsTouchParseReport(
  const uint8_t *Payload,
  size_t PayloadSize,
  uint16_t MaxX,
  uint16_t MaxY,
  FTS_TOUCH_CONTACT *Contacts,
  size_t ContactCapacity,
  size_t *ContactCount
  );

#ifdef __cplusplus
}
#endif

#endif
