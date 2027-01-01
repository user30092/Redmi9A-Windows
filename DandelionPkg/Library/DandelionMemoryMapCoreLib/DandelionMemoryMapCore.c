#include <Library/DandelionMemoryMapCore.h>

static int
AddOverflows(uint64_t Base, uint64_t Length)
{
  return (Length == 0U) || (Base > (UINT64_MAX - Length));
}

DANDELION_MEMORY_MAP_STATUS
DandelionMemoryMapValidate(
  const DANDELION_MEMORY_REGION *Regions,
  size_t RegionCount,
  uint64_t MemoryBase,
  uint64_t MemorySize
  )
{
  uint64_t MemoryEnd;
  uint64_t Cursor;
  uint64_t RegionEnd;
  size_t Index;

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
  size_t RegionCount,
  uint64_t RangeBase,
  uint64_t RangeSize
  )
{
  uint64_t RangeEnd;
  uint64_t Cursor;
  uint64_t RegionEnd;
  uint64_t AdvanceTo;
  size_t Index;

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
  size_t RegionCount,
  uint64_t RangeBase,
  uint64_t RangeSize
  )
{
  uint64_t RangeEnd;
  uint64_t Cursor;
  uint64_t RegionEnd;
  uint64_t AdvanceTo;
  size_t Index;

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
