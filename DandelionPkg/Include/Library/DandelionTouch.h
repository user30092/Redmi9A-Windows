#ifndef DANDELION_TOUCH_H_
#define DANDELION_TOUCH_H_
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define DANDELION_TOUCH_MAX_CONTACTS 10U
typedef enum {
  DandelionTouchContactDown = 1,
  DandelionTouchContactMove = 2
} DANDELION_TOUCH_CONTACT_STATE;
typedef struct {
  uint8_t Id;
  DANDELION_TOUCH_CONTACT_STATE State;
  uint16_t X;
  uint16_t Y;
} DANDELION_TOUCH_CONTACT;
/* A frame contains active contacts only. A contact absent from the next frame
 * is released. Coordinates remain controller-native until a verified board
 * transform is applied by the input layer. */
typedef struct {
  DANDELION_TOUCH_CONTACT Contacts[DANDELION_TOUCH_MAX_CONTACTS];
  size_t ContactCount;
} DANDELION_TOUCH_FRAME;
#ifdef __cplusplus
}
#endif
#endif
