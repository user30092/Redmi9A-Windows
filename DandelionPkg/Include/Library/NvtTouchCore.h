#ifndef NVT_TOUCH_CORE_H_
#define NVT_TOUCH_CORE_H_
#include <stddef.h>
#include <stdint.h>
#include <Library/DandelionTouch.h>
#ifdef __cplusplus
extern "C" {
#endif
#define NVT_TOUCH_REPORT_SIZE 65U
#define NVT_TOUCH_SLOT_COUNT 10U
#define NVT_TOUCH_SLOT_SIZE 6U
#define NVT_TOUCH_WDT_RECOVERY_THRESHOLD 10U

typedef struct {
  uint8_t ConsecutiveReports;
} NVT_TOUCH_RECOVERY_STATE;
typedef enum {
  NvtTouchStatusOk = 0,
  NvtTouchStatusInvalidArgument,
  NvtTouchStatusTruncatedReport,
  NvtTouchStatusDuplicateContactId,
  NvtTouchStatusCoordinateOutOfRange,
  NvtTouchStatusOutputCapacity
} NVT_TOUCH_STATUS;
/* Parse the 65-byte data payload copied by Linux CTP_SPI_READ into
 * point_data[1..65]. This is not the SPI transaction buffer: command and
 * dummy bytes have already been consumed by the transport. MaxX and MaxY are
 * inclusive controller coordinate bounds. Only event IDs 1 (down) and 2
 * (move) are active; other event values and invalid IDs are ignored, matching
 * the pinned Linux report loop. */
/* Mirror the Linux watchdog signature: the first six payload bytes must
 * each be 0xFD or 0xFE for more than ten consecutive reports. Returns 1
 * exactly when the recovery threshold is reached and resets the counter. */
uint8_t
NvtTouchCheckWatchdogRecovery(
  const uint8_t *Payload,
  size_t PayloadSize,
  NVT_TOUCH_RECOVERY_STATE *State
  );

NVT_TOUCH_STATUS
NvtTouchParseReport(
  const uint8_t *Payload,
  size_t PayloadSize,
  uint16_t MaxX,
  uint16_t MaxY,
  DANDELION_TOUCH_CONTACT *Contacts,
  size_t ContactCapacity,
  size_t *ContactCount
  );
#ifdef __cplusplus
}
#endif
#endif
