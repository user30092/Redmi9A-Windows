/** @file
  MT6765 AP EINT controller protocol.

  Registered callbacks run in the GIC interrupt context and must be short,
  non-blocking, and must not call Boot Services or this protocol recursively.
**/
#ifndef MTK_EINT_PROTOCOL_H_
#define MTK_EINT_PROTOCOL_H_
#include <Uefi.h>
#define MTK_EINT_PROTOCOL_GUID { 0x2d0b6f52, 0x6765, 0x4f19, { 0xa1, 0x60, 0x10, 0x00, 0xb0, 0x00, 0x00, 0x01 } }
#define MTK_EINT_LINE_COUNT 160U
#define MTK_EINT_DEBOUNCE_LINE_COUNT 13U
typedef struct _MTK_EINT_PROTOCOL MTK_EINT_PROTOCOL;
typedef enum {
  MtkEintEdgeFalling=0, MtkEintEdgeRising, MtkEintLevelLow, MtkEintLevelHigh,
  MtkEintEdgeBoth
} MTK_EINT_TRIGGER;
typedef VOID (EFIAPI *MTK_EINT_HANDLER)(IN UINTN Line, IN BOOLEAN Level, IN VOID *Context);
typedef EFI_STATUS (EFIAPI *MTK_EINT_CONFIGURE)(MTK_EINT_PROTOCOL *This, UINTN Line, MTK_EINT_TRIGGER Trigger);
typedef EFI_STATUS (EFIAPI *MTK_EINT_MASK)(MTK_EINT_PROTOCOL *This, UINTN Line);
typedef EFI_STATUS (EFIAPI *MTK_EINT_UNMASK)(MTK_EINT_PROTOCOL *This, UINTN Line);
typedef EFI_STATUS (EFIAPI *MTK_EINT_ACKNOWLEDGE)(MTK_EINT_PROTOCOL *This, UINTN Line);
typedef EFI_STATUS (EFIAPI *MTK_EINT_GET_PENDING)(MTK_EINT_PROTOCOL *This, UINTN Line, BOOLEAN *Pending);
typedef EFI_STATUS (EFIAPI *MTK_EINT_SET_DEBOUNCE)(MTK_EINT_PROTOCOL *This, UINTN Line, UINT32 Microseconds);
typedef EFI_STATUS (EFIAPI *MTK_EINT_REGISTER_HANDLER)(MTK_EINT_PROTOCOL *This, UINTN Line, MTK_EINT_HANDLER Handler, VOID *Context);
typedef EFI_STATUS (EFIAPI *MTK_EINT_UNREGISTER_HANDLER)(MTK_EINT_PROTOCOL *This, UINTN Line);
struct _MTK_EINT_PROTOCOL {
  UINT32 Revision;
  MTK_EINT_CONFIGURE Configure;
  MTK_EINT_MASK Mask;
  MTK_EINT_UNMASK Unmask;
  MTK_EINT_ACKNOWLEDGE Acknowledge;
  MTK_EINT_GET_PENDING GetPending;
  MTK_EINT_SET_DEBOUNCE SetDebounce;
  MTK_EINT_REGISTER_HANDLER RegisterHandler;
  MTK_EINT_UNREGISTER_HANDLER UnregisterHandler;
};
extern EFI_GUID gMtkEintProtocolGuid;
#endif
