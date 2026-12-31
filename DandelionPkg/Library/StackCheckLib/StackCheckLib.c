#include <Uefi.h>
#include <Library/BaseLib.h>

//
// GCC's stack protector reads this guard value in instrumented functions.
// A corrupted guard enters __stack_chk_fail(), which deliberately stops the
// affected firmware test image rather than returning through corrupted state.
//
UINTN __stack_chk_guard = (UINTN)0x0AFF;

VOID
__stack_chk_fail (
  VOID
  )
{
  CpuDeadLoop ();
}
