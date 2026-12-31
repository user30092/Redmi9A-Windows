#ifndef DANDELION_STACK_CHECK_LIB_H
#define DANDELION_STACK_CHECK_LIB_H

#include <Uefi.h>

extern UINTN __stack_chk_guard;
VOID __stack_chk_fail (VOID);

#endif
