#ifndef FTS_TOUCH_CORE_H_
#define FTS_TOUCH_CORE_H_

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define FTS_TOUCH_MAX_CONTACTS 10U
#define FTS_TOUCH_RECORD_SIZE 6U
#define FTS_TOUCH_HEADER_SIZE 2U
#define FTS_TOUCH_REPORT_SIZE \
  (FTS_TOUCH_HEADER_SIZE + FTS_TOUCH_MAX_CONTACTS * FTS_TOUCH_RECORD_SIZE)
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
 * dandelion Linux driver. Payload begins at Linux buf[1]: status, active
 * point count, then ten six-byte contact slots. An ID >= 10 terminates the
 * slot list; UP records may be present even when active point count is zero.
 *
 * MaxX/MaxY are inclusive bounds from the active platform description.
 * This routine performs no bus I/O, GPIO access, interrupt handling, or
 * coordinate scaling.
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
