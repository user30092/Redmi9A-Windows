#ifndef DANDELION_MEMORY_MAP_CORE_H_
#define DANDELION_MEMORY_MAP_CORE_H_

//
// EDK2 already supplies UINT64/UINTN through Base.h. In particular,
// EmbeddedPkg/libfdt_env.h defines its libfdt integer aliases from EDK2
// types, so including the host C stdint/stddef headers in an EDK2 module
// creates conflicting typedefs on AArch64. Keep the portable host test
// interface while using native EDK2 types in firmware builds.
//
#if defined (MDE_CPU_AARCH64) || defined (MDE_CPU_ARM)
#include <Base.h>
typedef UINT64 DANDELION_MEMORY_UINT64;
typedef UINTN  DANDELION_MEMORY_SIZE;
#define DANDELION_MEMORY_UINT64_MAX  MAX_UINT64
#else
#include <stddef.h>
#include <stdint.h>
typedef uint64_t DANDELION_MEMORY_UINT64;
typedef size_t   DANDELION_MEMORY_SIZE;
#define DANDELION_MEMORY_UINT64_MAX  UINT64_MAX
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  DANDELION_MEMORY_UINT64 Base;
  DANDELION_MEMORY_UINT64 Length;
  uint8_t Reserved;
  uint8_t NoMap;
} DANDELION_MEMORY_REGION;

typedef enum {
  DandelionMemoryMapStatusOk = 0,
  DandelionMemoryMapStatusInvalidArgument,
  DandelionMemoryMapStatusRangeOverflow,
  DandelionMemoryMapStatusGapOrOverlap,
  DandelionMemoryMapStatusNotReserved,
  DandelionMemoryMapStatusMapped
} DANDELION_MEMORY_MAP_STATUS;

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryMapValidate(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 MemoryBase,
  DANDELION_MEMORY_UINT64 MemorySize
  );

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsReserved(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 RangeBase,
  DANDELION_MEMORY_UINT64 RangeSize
  );

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsNoMap(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 RangeBase,
  DANDELION_MEMORY_UINT64 RangeSize
  );

#ifdef __cplusplus
}
#endif
#endif
