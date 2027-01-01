#include <Library/DandelionMemoryMapCore.h>

static int
AddOverflows(DANDELION_MEMORY_UINT64 Base, DANDELION_MEMORY_UINT64 Length)
{
  return (Length == 0U) || (Base > (DANDELION_MEMORY_UINT64_MAX - Length));
}

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryMapValidate(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 MemoryBase,
  DANDELION_MEMORY_UINT64 MemorySize
  )
{
  DANDELION_MEMORY_UINT64 MemoryEnd;
  DANDELION_MEMORY_UINT64 Cursor;
  DANDELION_MEMORY_UINT64 RegionEnd;
  DANDELION_MEMORY_SIZE Index;

  if ((Regions == NULL) || (RegionCount == 0U) ||
      AddOverflows(MemoryBase, MemorySize)) {
    return DandelionMemoryMapStatusInvalidArgument;
  }
  MemoryEnd = MemoryBase + MemorySize;
  Cursor = MemoryBase;

  for (Index = 0U; Index < RegionCount; ++Index) {
    if (AddOverflows(Regions[Index].Base, Regions[Index].Length)) {
      return DandelionMemoryMapStatusRangeOverflow;
    }
    RegionEnd = Regions[Index].Base + Regions[Index].Length;
    if ((RegionEnd <= MemoryBase) || (Regions[Index].Base >= MemoryEnd)) {
      continue;
    }
    if ((Regions[Index].Base != Cursor) || (RegionEnd > MemoryEnd)) {
      return DandelionMemoryMapStatusGapOrOverlap;
    }
    Cursor = RegionEnd;
  }

  return (Cursor == MemoryEnd) ? DandelionMemoryMapStatusOk :
         DandelionMemoryMapStatusGapOrOverlap;
}

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsReserved(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 RangeBase,
  DANDELION_MEMORY_UINT64 RangeSize
  )
{
  DANDELION_MEMORY_UINT64 RangeEnd;
  DANDELION_MEMORY_UINT64 Cursor;
  DANDELION_MEMORY_UINT64 RegionEnd;
  DANDELION_MEMORY_UINT64 AdvanceTo;
  DANDELION_MEMORY_SIZE Index;

  if ((Regions == NULL) || (RegionCount == 0U) ||
      AddOverflows(RangeBase, RangeSize)) {
    return DandelionMemoryMapStatusInvalidArgument;
  }
  RangeEnd = RangeBase + RangeSize;
  Cursor = RangeBase;

  while (Cursor < RangeEnd) {
    AdvanceTo = Cursor;
    for (Index = 0U; Index < RegionCount; ++Index) {
      if (AddOverflows(Regions[Index].Base, Regions[Index].Length)) {
        return DandelionMemoryMapStatusRangeOverflow;
      }
      if (Regions[Index].Reserved == 0U) {
        continue;
      }
      RegionEnd = Regions[Index].Base + Regions[Index].Length;
      if ((Regions[Index].Base <= Cursor) && (RegionEnd > Cursor) &&
          (RegionEnd > AdvanceTo)) {
        AdvanceTo = RegionEnd;
      }
    }
    if (AdvanceTo == Cursor) {
      return DandelionMemoryMapStatusNotReserved;
    }
    Cursor = (AdvanceTo < RangeEnd) ? AdvanceTo : RangeEnd;
  }

  return DandelionMemoryMapStatusOk;
}

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryRangeIsNoMap(
  const DANDELION_MEMORY_REGION *Regions,
  DANDELION_MEMORY_SIZE RegionCount,
  DANDELION_MEMORY_UINT64 RangeBase,
  DANDELION_MEMORY_UINT64 RangeSize
  )
{
  DANDELION_MEMORY_UINT64 RangeEnd;
  DANDELION_MEMORY_UINT64 Cursor;
  DANDELION_MEMORY_UINT64 RegionEnd;
  DANDELION_MEMORY_UINT64 AdvanceTo;
  DANDELION_MEMORY_SIZE Index;

  if ((Regions == NULL) || (RegionCount == 0U) ||
      AddOverflows(RangeBase, RangeSize)) {
    return DandelionMemoryMapStatusInvalidArgument;
  }
  RangeEnd = RangeBase + RangeSize;
  Cursor = RangeBase;

  while (Cursor < RangeEnd) {
    AdvanceTo = Cursor;
    for (Index = 0U; Index < RegionCount; ++Index) {
      if (AddOverflows(Regions[Index].Base, Regions[Index].Length)) {
        return DandelionMemoryMapStatusRangeOverflow;
      }
      if (Regions[Index].NoMap == 0U) {
        continue;
      }
      RegionEnd = Regions[Index].Base + Regions[Index].Length;
      if ((Regions[Index].Base <= Cursor) && (RegionEnd > Cursor) &&
          (RegionEnd > AdvanceTo)) {
        AdvanceTo = RegionEnd;
      }
    }
    if (AdvanceTo == Cursor) {
      return DandelionMemoryMapStatusMapped;
    }
    Cursor = (AdvanceTo < RangeEnd) ? AdvanceTo : RangeEnd;
  }

  return DandelionMemoryMapStatusOk;
}
