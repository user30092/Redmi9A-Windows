#include <Library/MtkSpi3ClockCore.h>

static int
MtkSpi3ClockIoValid(const MTK_SPI3_CLOCK_IO *Io)
{
  return (Io != NULL) && (Io->TopckgenBase != 0U) &&
         (Io->InfraCfgBase != 0U) && (Io->Read32 != NULL) &&
         (Io->Write32 != NULL);
}

static MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockSetMuxEnabled(const MTK_SPI3_CLOCK_IO *Io, uint8_t Enabled)
{
  uint32_t Value;
  uint32_t Expected;
  uint32_t Index;

  if (Enabled != 0U) {
    Io->Write32(Io->Context,
                Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_CLR_OFFSET,
                MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT);
    Expected = 0U;
  } else {
    Io->Write32(Io->Context,
                Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_SET_OFFSET,
                MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT);
    Expected = MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT;
  }

  for (Index = 0U; Index < MTK_SPI3_CLOCK_POLL_LIMIT; ++Index) {
    Value = Io->Read32(Io->Context,
                       Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET);
    if ((Value & MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT) == Expected) {
      return MtkSpi3ClockStatusOk;
    }
  }
  return MtkSpi3ClockStatusTimeout;
}

static MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockSetGateEnabled(const MTK_SPI3_CLOCK_IO *Io, uint8_t Enabled)
{
  uint32_t Value;
  uint32_t Expected;
  uint32_t Index;

  if (Enabled != 0U) {
    Io->Write32(Io->Context,
                Io->InfraCfgBase + MTK_SPI3_INFRACFG_IFR4_CLR_OFFSET,
                MTK_SPI3_INFRACFG_SPI3_GATE_BIT);
    Expected = 0U;
  } else {
    Io->Write32(Io->Context,
                Io->InfraCfgBase + MTK_SPI3_INFRACFG_IFR4_SET_OFFSET,
                MTK_SPI3_INFRACFG_SPI3_GATE_BIT);
    Expected = MTK_SPI3_INFRACFG_SPI3_GATE_BIT;
  }

  for (Index = 0U; Index < MTK_SPI3_CLOCK_POLL_LIMIT; ++Index) {
    Value = Io->Read32(Io->Context,
                       Io->InfraCfgBase + MTK_SPI3_INFRACFG_IFR4_STA_OFFSET);
    if ((Value & MTK_SPI3_INFRACFG_SPI3_GATE_BIT) == Expected) {
      return MtkSpi3ClockStatusOk;
    }
  }
  return MtkSpi3ClockStatusTimeout;
}

MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockGetState(
  const MTK_SPI3_CLOCK_IO *Io,
  MTK_SPI3_CLOCK_STATE *State
  )
{
  uint32_t TopValue;
  uint32_t InfraValue;

  if (!MtkSpi3ClockIoValid(Io) || (State == NULL)) {
    return MtkSpi3ClockStatusInvalidArgument;
  }

  TopValue = Io->Read32(Io->Context,
                        Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET);
  InfraValue = Io->Read32(Io->Context,
                          Io->InfraCfgBase + MTK_SPI3_INFRACFG_IFR4_STA_OFFSET);
  State->ParentIndex = (uint8_t)((TopValue & MTK_SPI3_TOPCKGEN_SPI_SEL_MASK) >>
                                 MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT);
  State->MuxEnabled = (uint8_t)((TopValue & MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT) == 0U);
  State->GateEnabled = (uint8_t)((InfraValue & MTK_SPI3_INFRACFG_SPI3_GATE_BIT) == 0U);
  return MtkSpi3ClockStatusOk;
}

static MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockSetParentSyspll3D2(const MTK_SPI3_CLOCK_IO *Io)
{
  uint32_t TopValue;
  uint32_t Parent;

  TopValue = Io->Read32(Io->Context,
                        Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET);
  Parent = (TopValue & MTK_SPI3_TOPCKGEN_SPI_SEL_MASK) >>
           MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT;
  if (Parent != MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2) {
    Io->Write32(Io->Context,
                Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_CLR_OFFSET,
                MTK_SPI3_TOPCKGEN_SPI_SEL_MASK);
    Io->Write32(Io->Context,
                Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_SET_OFFSET,
                (MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2 <<
                 MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT));
    Io->Write32(Io->Context,
                Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_UPDATE_OFFSET,
                MTK_SPI3_TOPCKGEN_SPI_SEL_UPDATE_BIT);
  }

  TopValue = Io->Read32(Io->Context,
                        Io->TopckgenBase + MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET);
  Parent = (TopValue & MTK_SPI3_TOPCKGEN_SPI_SEL_MASK) >>
           MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT;
  return (Parent == MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2) ?
         MtkSpi3ClockStatusOk : MtkSpi3ClockStatusReadbackMismatch;
}

MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockConfigure(
  const MTK_SPI3_CLOCK_IO *Io
  )
{
  MTK_SPI3_CLOCK_STATE Original;
  MTK_SPI3_CLOCK_STATUS Status;

  if (!MtkSpi3ClockIoValid(Io)) {
    return MtkSpi3ClockStatusInvalidArgument;
  }
  Status = MtkSpi3ClockGetState(Io, &Original);
  if (Status != MtkSpi3ClockStatusOk) {
    return Status;
  }

  if (Original.MuxEnabled == 0U) {
    Status = MtkSpi3ClockSetMuxEnabled(Io, 1U);
    if (Status != MtkSpi3ClockStatusOk) {
      return Status;
    }
  }
  if (Original.GateEnabled == 0U) {
    Status = MtkSpi3ClockSetGateEnabled(Io, 1U);
    if (Status != MtkSpi3ClockStatusOk) {
      if (Original.MuxEnabled == 0U) {
        (void)MtkSpi3ClockSetMuxEnabled(Io, 0U);
      }
      return Status;
    }
  }

  Status = MtkSpi3ClockSetParentSyspll3D2(Io);

  /* Restore the exact gate state observed before configuration. */
  if (Original.GateEnabled == 0U) {
    (void)MtkSpi3ClockSetGateEnabled(Io, 0U);
  }
  if (Original.MuxEnabled == 0U) {
    (void)MtkSpi3ClockSetMuxEnabled(Io, 0U);
  }
  return Status;
}

MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockSetEnabled(
  const MTK_SPI3_CLOCK_IO *Io,
  uint8_t Enabled
  )
{
  MTK_SPI3_CLOCK_STATUS Status;

  if (!MtkSpi3ClockIoValid(Io) || (Enabled > 1U)) {
    return MtkSpi3ClockStatusInvalidArgument;
  }

  if (Enabled != 0U) {
    Status = MtkSpi3ClockSetMuxEnabled(Io, 1U);
    if (Status != MtkSpi3ClockStatusOk) {
      return Status;
    }
    return MtkSpi3ClockSetGateEnabled(Io, 1U);
  }

  Status = MtkSpi3ClockSetGateEnabled(Io, 0U);
  if (Status != MtkSpi3ClockStatusOk) {
    return Status;
  }
  return MtkSpi3ClockSetMuxEnabled(Io, 0U);
}

MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockRestoreState(
  const MTK_SPI3_CLOCK_IO *Io,
  const MTK_SPI3_CLOCK_STATE *State
  )
{
  MTK_SPI3_CLOCK_STATUS Status;

  if (!MtkSpi3ClockIoValid(Io) || (State == NULL) ||
      (State->MuxEnabled > 1U) || (State->GateEnabled > 1U)) {
    return MtkSpi3ClockStatusInvalidArgument;
  }

  if (State->MuxEnabled != 0U) {
    Status = MtkSpi3ClockSetMuxEnabled(Io, 1U);
    if (Status != MtkSpi3ClockStatusOk) {
      return Status;
    }
  }

  Status = MtkSpi3ClockSetGateEnabled(Io, State->GateEnabled);
  if (Status != MtkSpi3ClockStatusOk) {
    return Status;
  }

  return MtkSpi3ClockSetMuxEnabled(Io, State->MuxEnabled);
}
