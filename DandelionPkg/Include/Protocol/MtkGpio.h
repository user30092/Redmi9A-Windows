/** @file
  Dandelion MT6765 GPIO protocol.

  Pin numbers are the SoC GPIO numbers 0..178 from the MT6765 pinctrl table.
  This protocol controls GPIO direction/data and the four-bit GPIO mux field.
**/
#ifndef MTK_GPIO_PROTOCOL_H_
#define MTK_GPIO_PROTOCOL_H_

#include <Uefi.h>

#define MTK_GPIO_PROTOCOL_GUID \
  { 0x8e4f2b61, 0x8c5a, 0x4e6d, { 0x9a, 0x67, 0x65, 0x00, 0x00, 0x00, 0x01, 0x01 } }

#define MTK_GPIO_PIN_COUNT 179U
#define MTK_GPIO_MODE_MAX  15U

typedef struct _MTK_GPIO_PROTOCOL MTK_GPIO_PROTOCOL;

typedef enum {
  MtkGpioDirectionInput = 0,
  MtkGpioDirectionOutput = 1
} MTK_GPIO_DIRECTION;

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_GET)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT BOOLEAN *Value
  );

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_SET)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN BOOLEAN Value
  );

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_GET_DIRECTION)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT MTK_GPIO_DIRECTION *Direction
  );

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_SET_DIRECTION)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN MTK_GPIO_DIRECTION Direction
  );

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_GET_MODE)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  OUT UINT8 *Mode
  );

typedef
EFI_STATUS
(EFIAPI *MTK_GPIO_SET_MODE)(
  IN MTK_GPIO_PROTOCOL *This,
  IN UINTN Pin,
  IN UINT8 Mode
  );

struct _MTK_GPIO_PROTOCOL {
  UINT32 Revision;
  MTK_GPIO_GET Get;
  MTK_GPIO_SET Set;
  MTK_GPIO_GET_DIRECTION GetDirection;
  MTK_GPIO_SET_DIRECTION SetDirection;
  MTK_GPIO_GET_MODE GetMode;
  MTK_GPIO_SET_MODE SetMode;
};

extern EFI_GUID gMtkGpioProtocolGuid;

#endif
