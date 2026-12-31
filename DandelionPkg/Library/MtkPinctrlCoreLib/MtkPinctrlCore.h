/** MT6765 pin configuration field map, derived from the dandelion Linux pinctrl tables. */
#ifndef MTK_PINCTRL_CORE_H_
#define MTK_PINCTRL_CORE_H_
#include <stdint.h>
#define MTK_PINCTRL_PIN_COUNT 179U
typedef enum { MtkPinFieldIes=0, MtkPinFieldSmt, MtkPinFieldPu, MtkPinFieldPd, MtkPinFieldDrive, MtkPinFieldPupd, MtkPinFieldR0, MtkPinFieldR1, MtkPinFieldCount } MTK_PINCTRL_FIELD;
typedef struct { uint8_t Base; uint16_t Offset; uint8_t Bit; uint8_t Width; } MTK_PINCTRL_REGISTER_FIELD;
int MtkPinctrlResolveField(uint32_t Pin, MTK_PINCTRL_FIELD Field, MTK_PINCTRL_REGISTER_FIELD *Result);
#endif
