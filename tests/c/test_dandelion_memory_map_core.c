#include <assert.h>
#include <stdio.h>
#include <Library/DandelionMemoryMapCore.h>

static void
TestContiguousTwoGiBMap(void)
{
  static const DANDELION_MEMORY_REGION Regions[] = {
    { 0x40000000ULL, 0x00C00000ULL, 0U, 0U },
    { 0x40C00000ULL, 0x00040000ULL, 0U, 0U },
    { 0x40C40000ULL, 0x00010000ULL, 0U, 0U },
    { 0x40C50000ULL, 0x06B30000ULL, 0U, 0U },
    { 0x47780000ULL, 0x00600000ULL, 1U, 1U },
    { 0x47D80000ULL, 0x00050000ULL, 1U, 1U },
    { 0x47DD0000ULL, 0x08230000ULL, 0U, 0U },
    { 0x50000000ULL, 0x01000000ULL, 0U, 0U },
    { 0x51000000ULL, 0x1F000000ULL, 0U, 0U },
    { 0x70000000ULL, 0x02A00000ULL, 1U, 1U },
    { 0x72A00000ULL, 0x0C250000ULL, 0U, 0U },
    { 0x7EC50000ULL, 0x00FB0000ULL, 1U, 1U },
    { 0x7FC00000ULL, 0x00200000ULL, 1U, 1U },
    { 0x7FE00000ULL, 0x00100000ULL, 0U, 0U },
    { 0x7FF00000ULL, 0x000C0000ULL, 1U, 1U },
    { 0x7FFC0000ULL, 0x00040000ULL, 1U, 0U },
    { 0x80000000ULL, 0x3FC00000ULL, 0U, 0U },
    { 0xBFC00000ULL, 0x00020000ULL, 1U, 1U },
    { 0xBFC20000ULL, 0x001E0000ULL, 0U, 0U },
    { 0xBFE00000ULL, 0x00040000ULL, 1U, 1U },
    { 0xBFE40000ULL, 0x00130000ULL, 0U, 0U },
    { 0xBFF70000ULL, 0x00080000ULL, 1U, 1U },
    { 0xBFFF0000ULL, 0x0000F000ULL, 0U, 0U },
    { 0xBFFFF000ULL, 0x00001000ULL, 1U, 1U }
  };
  assert(DandelionMemoryMapValidate(Regions, sizeof(Regions) / sizeof(Regions[0]),
                                    0x40000000ULL, 0x80000000ULL) ==
         DandelionMemoryMapStatusOk);
  assert(DandelionMemoryRangeIsNoMap(Regions, sizeof(Regions) / sizeof(Regions[0]),
                                     0x7EC50000ULL, 0x00FB0000ULL) ==
         DandelionMemoryMapStatusOk);
  assert(DandelionMemoryRangeIsNoMap(Regions, sizeof(Regions) / sizeof(Regions[0]),
                                     0x7FFC0000ULL, 0x00040000ULL) ==
         DandelionMemoryMapStatusMapped);
  assert(DandelionMemoryRangeIsNoMap(Regions, sizeof(Regions) / sizeof(Regions[0]),
                                     0x47C80000ULL, 0x00100000ULL) ==
         DandelionMemoryMapStatusOk);
}

static void
TestReservedRangeCanSpanAdjacentReservations(void)
{
  static const DANDELION_MEMORY_REGION Regions[] = {
    { 0x1000U, 0x1000U, 1U, 1U },
    { 0x2000U, 0x1000U, 1U, 1U },
    { 0x3000U, 0x1000U, 0U, 0U }
  };
  assert(DandelionMemoryRangeIsReserved(Regions, 3U, 0x1800U, 0x1800U) ==
         DandelionMemoryMapStatusOk);
  assert(DandelionMemoryRangeIsReserved(Regions, 3U, 0x1800U, 0x2800U) ==
         DandelionMemoryMapStatusNotReserved);
  assert(DandelionMemoryRangeIsNoMap(Regions, 3U, 0x1800U, 0x1800U) ==
         DandelionMemoryMapStatusOk);
  assert(DandelionMemoryRangeIsNoMap(Regions, 3U, 0x2800U, 0x1000U) ==
         DandelionMemoryMapStatusMapped);
}

static void
TestGapAndOverlapAreRejected(void)
{
  static const DANDELION_MEMORY_REGION Gap[] = {
    { 0x40000000ULL, 0x01000000ULL, 0U, 0U },
    { 0x42000000ULL, 0x01000000ULL, 0U, 0U }
  };
  static const DANDELION_MEMORY_REGION Overlap[] = {
    { 0x40000000ULL, 0x02000000ULL, 0U, 0U },
    { 0x41000000ULL, 0x01000000ULL, 1U, 1U }
  };
  assert(DandelionMemoryMapValidate(Gap, 2U, 0x40000000ULL, 0x03000000ULL) ==
         DandelionMemoryMapStatusGapOrOverlap);
  assert(DandelionMemoryMapValidate(Overlap, 2U, 0x40000000ULL, 0x03000000ULL) ==
         DandelionMemoryMapStatusGapOrOverlap);
}

static void
TestOverflowAndInvalidInputsAreRejected(void)
{
  static const DANDELION_MEMORY_REGION Bad[] = {
    { UINT64_MAX - 0x10U, 0x20U, 1U, 1U }
  };
  assert(DandelionMemoryMapValidate(NULL, 0U, 0x40000000ULL, 0x80000000ULL) ==
         DandelionMemoryMapStatusInvalidArgument);
  assert(DandelionMemoryMapValidate(Bad, 1U, UINT64_MAX - 0x10U, 0x20U) ==
         DandelionMemoryMapStatusInvalidArgument);
  assert(DandelionMemoryRangeIsReserved(Bad, 1U, 0x1000U, 0x1000U) ==
         DandelionMemoryMapStatusRangeOverflow);
}

int
main(void)
{
  TestContiguousTwoGiBMap();
  TestReservedRangeCanSpanAdjacentReservations();
  TestGapAndOverlapAreRejected();
  TestOverflowAndInvalidInputsAreRejected();
  puts("Dandelion memory map core tests passed");
  return 0;
}
