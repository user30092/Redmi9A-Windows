#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "MtkSpi3ClockCore.h"

#define TOP_BASE 0x10000000ULL
#define INFRA_BASE 0x10001000ULL

typedef struct {
  uint32_t TopCfg2;
  uint32_t InfraStatus;
  uint32_t Writes;
  uint32_t UpdateWrites;
  uint8_t IgnoreInfraWrites;
} FAKE_MMIO;

static uint32_t
FakeRead32(void *Context, uint64_t Address)
{
  FAKE_MMIO *Fake = (FAKE_MMIO *)Context;
  if (Address == TOP_BASE + MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET) {
    return Fake->TopCfg2;
  }
  if (Address == INFRA_BASE + MTK_SPI3_INFRACFG_IFR4_STA_OFFSET) {
    return Fake->InfraStatus;
  }
  return 0;
}

static void
FakeWrite32(void *Context, uint64_t Address, uint32_t Value)
{
  FAKE_MMIO *Fake = (FAKE_MMIO *)Context;
  ++Fake->Writes;
  if (Address == TOP_BASE + MTK_SPI3_TOPCKGEN_CLK_CFG_2_CLR_OFFSET) {
    Fake->TopCfg2 &= ~Value;
  } else if (Address == TOP_BASE + MTK_SPI3_TOPCKGEN_CLK_CFG_2_SET_OFFSET) {
    Fake->TopCfg2 |= Value;
  } else if (Address == TOP_BASE + MTK_SPI3_TOPCKGEN_CLK_CFG_UPDATE_OFFSET) {
    Fake->UpdateWrites |= Value;
  } else if (!Fake->IgnoreInfraWrites &&
             Address == INFRA_BASE + MTK_SPI3_INFRACFG_IFR4_CLR_OFFSET) {
    Fake->InfraStatus &= ~Value;
  } else if (!Fake->IgnoreInfraWrites &&
             Address == INFRA_BASE + MTK_SPI3_INFRACFG_IFR4_SET_OFFSET) {
    Fake->InfraStatus |= Value;
  }
}

static MTK_SPI3_CLOCK_IO
MakeIo(FAKE_MMIO *Fake)
{
  MTK_SPI3_CLOCK_IO Io;
  Io.TopckgenBase = TOP_BASE;
  Io.InfraCfgBase = INFRA_BASE;
  Io.Context = Fake;
  Io.Read32 = FakeRead32;
  Io.Write32 = FakeWrite32;
  return Io;
}

static void
TestConfigureSelectsSyspll3D2AndRestoresGates(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATE State;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  Fake.InfraStatus = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  Io = MakeIo(&Fake);

  assert(MtkSpi3ClockConfigure(&Io) == MtkSpi3ClockStatusOk);
  assert(MtkSpi3ClockGetState(&Io, &State) == MtkSpi3ClockStatusOk);
  assert(State.ParentIndex == MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2);
  assert(State.MuxEnabled == 0U);
  assert(State.GateEnabled == 0U);
  assert((Fake.UpdateWrites & MTK_SPI3_TOPCKGEN_SPI_SEL_UPDATE_BIT) != 0U);
}

static void
TestConfigurePreservesPreEnabledGates(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATE State;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = 0U;
  Fake.InfraStatus = 0U;
  Io = MakeIo(&Fake);

  assert(MtkSpi3ClockConfigure(&Io) == MtkSpi3ClockStatusOk);
  assert(MtkSpi3ClockGetState(&Io, &State) == MtkSpi3ClockStatusOk);
  assert(State.ParentIndex == MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2);
  assert(State.MuxEnabled == 1U);
  assert(State.GateEnabled == 1U);
}

static void
TestEnableAndDisableOrdering(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  Fake.InfraStatus = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  Io = MakeIo(&Fake);

  assert(MtkSpi3ClockSetEnabled(&Io, 1U) == MtkSpi3ClockStatusOk);
  assert((Fake.TopCfg2 & MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT) == 0U);
  assert((Fake.InfraStatus & MTK_SPI3_INFRACFG_SPI3_GATE_BIT) == 0U);

  assert(MtkSpi3ClockSetEnabled(&Io, 0U) == MtkSpi3ClockStatusOk);
  assert((Fake.InfraStatus & MTK_SPI3_INFRACFG_SPI3_GATE_BIT) != 0U);
  assert((Fake.TopCfg2 & MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT) != 0U);
}

static void
TestNoParentWriteWhenAlreadySelected(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = (MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2 <<
                  MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT) |
                 MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  Fake.InfraStatus = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  Io = MakeIo(&Fake);

  assert(MtkSpi3ClockConfigure(&Io) == MtkSpi3ClockStatusOk);
  assert(Fake.UpdateWrites == 0U);
}

static void
TestRestoreMixedClockState(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;
  MTK_SPI3_CLOCK_STATE Target;
  MTK_SPI3_CLOCK_STATE Actual;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  Fake.InfraStatus = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  Io = MakeIo(&Fake);
  Target.ParentIndex = 0U;
  Target.MuxEnabled = 0U;
  Target.GateEnabled = 1U;

  assert(MtkSpi3ClockRestoreState(&Io, &Target) == MtkSpi3ClockStatusOk);
  assert(MtkSpi3ClockGetState(&Io, &Actual) == MtkSpi3ClockStatusOk);
  assert(Actual.MuxEnabled == 0U);
  assert(Actual.GateEnabled == 1U);
}

static void
TestInvalidAndTimeoutInputs(void)
{
  FAKE_MMIO Fake;
  MTK_SPI3_CLOCK_IO Io;

  memset(&Fake, 0, sizeof(Fake));
  Fake.TopCfg2 = MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  Fake.InfraStatus = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  Io = MakeIo(&Fake);

  assert(MtkSpi3ClockSetEnabled(&Io, 2U) == MtkSpi3ClockStatusInvalidArgument);
  Io.Read32 = NULL;
  assert(MtkSpi3ClockConfigure(&Io) == MtkSpi3ClockStatusInvalidArgument);
  Io = MakeIo(&Fake);
  Fake.IgnoreInfraWrites = 1U;
  assert(MtkSpi3ClockSetEnabled(&Io, 1U) == MtkSpi3ClockStatusTimeout);
}

int
main(void)
{
  TestConfigureSelectsSyspll3D2AndRestoresGates();
  TestConfigurePreservesPreEnabledGates();
  TestEnableAndDisableOrdering();
  TestNoParentWriteWhenAlreadySelected();
  TestRestoreMixedClockState();
  TestInvalidAndTimeoutInputs();
  puts("MT6765 SPI3 clock core tests passed");
  return 0;
}
