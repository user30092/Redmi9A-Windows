#ifndef DANDELION_MEMORY_MAP_CORE_H_
#define DANDELION_MEMORY_MAP_CORE_H_

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  uint64_t Base;
  uint64_t Length;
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
  size_t RegionCount,
  uint64_t MemoryBase,
  uint64_t MemorySize
  );

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsReserved(
  const DANDELION_MEMORY_REGION *Regions,
  size_t RegionCount,
  uint64_t RangeBase,
  uint64_t RangeSize
  );

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsNoMap(
  const DANDELION_MEMORY_REGION *Regions,
  size_t RegionCount,
  uint64_t RangeBase,
  uint64_t RangeSize
  );

#ifdef __cplusplus
}
#endif
#endif
