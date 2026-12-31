/** @file
  MT6765 AP EINT controller protocol.

  This protocol controls EINT hardware state only. It does not install CPU
  interrupt handlers or deliver EFI events; that requires a validated GICv3
  interrupt-dispatch path, which is not yet available in this platform port.
**/
#ifndef MTK_EINT_PROTOCOL_H_
#define MTK_EINT_PROTOCOL_H_

#include <Uefi.h>

#define MTK_EINT_PROTOCOL_GUID \
  { 0x2d0b6f52, 0x6765, 0x4f19, { 0xa1, 0x60, 0x10, 0x00, 0xb0, 0x00, 0x00, 0x01 } }

#define MTK_EINT_LINE_COUNT 160U
#define MTK_EINT_DEBOUNCE_LINE_COUNT 13U

typedef struct _MTK_EINT_PROTOCOL MTK_EINT_PROTOCOL;

typedef enum {
  MtkEintEdgeFalling = 0,
  MtkEintEdgeRising,
  MtkEintLevelLow,
  MtkEintLevelHigh
} MTK_EINT_TRIGGER;

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_CONFIGURE)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  IN MTK_EINT_TRIGGER Trigger
  );

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_MASK)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  );

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_UNMASK)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  );

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_ACKNOWLEDGE)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line
  );

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_GET_PENDING)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  OUT BOOLEAN *Pending
  );

typedef
EFI_STATUS
(EFIAPI *MTK_EINT_SET_DEBOUNCE)(
  IN MTK_EINT_PROTOCOL *This,
  IN UINTN Line,
  IN UINT32 Microseconds
  );

struct _MTK_EINT_PROTOCOL {
  UINT32 Revision;
  MTK_EINT_CONFIGURE Configure;
  MTK_EINT_MASK Mask;
  MTK_EINT_UNMASK Unmask;
  MTK_EINT_ACKNOWLEDGE Acknowledge;
  MTK_EINT_GET_PENDING GetPending;
  MTK_EINT_SET_DEBOUNCE SetDebounce;
};

extern EFI_GUID gMtkEintProtocolGuid;

#endif
