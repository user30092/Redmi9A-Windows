#ifndef MTK_SPI3_CLOCK_CORE_H_
#define MTK_SPI3_CLOCK_CORE_H_

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MTK_SPI3_TOPCKGEN_CLK_CFG_UPDATE_OFFSET 0x004U
#define MTK_SPI3_TOPCKGEN_CLK_CFG_2_OFFSET      0x060U
#define MTK_SPI3_TOPCKGEN_CLK_CFG_2_SET_OFFSET  0x064U
#define MTK_SPI3_TOPCKGEN_CLK_CFG_2_CLR_OFFSET  0x068U
#define MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT         24U
#define MTK_SPI3_TOPCKGEN_SPI_SEL_MASK          (3U << MTK_SPI3_TOPCKGEN_SPI_SEL_SHIFT)
#define MTK_SPI3_TOPCKGEN_SPI_SEL_GATE_BIT      (1U << 31)
#define MTK_SPI3_TOPCKGEN_SPI_SEL_UPDATE_BIT    (1U << 11)
#define MTK_SPI3_TOPCKGEN_SPI_SEL_SYSPLL3_D2    1U

#define MTK_SPI3_INFRACFG_IFR4_SET_OFFSET       0x0A4U
#define MTK_SPI3_INFRACFG_IFR4_CLR_OFFSET       0x0A8U
#define MTK_SPI3_INFRACFG_IFR4_STA_OFFSET       0x0ACU
#define MTK_SPI3_INFRACFG_SPI3_GATE_BIT         (1U << 10)
#define MTK_SPI3_CLOCK_POLL_LIMIT               1000U

typedef uint32_t (*MTK_SPI3_CLOCK_READ32)(void *Context, uint64_t Address);
typedef void (*MTK_SPI3_CLOCK_WRITE32)(void *Context, uint64_t Address, uint32_t Value);

typedef struct {
  uint64_t TopckgenBase;
  uint64_t InfraCfgBase;
  void *Context;
  MTK_SPI3_CLOCK_READ32 Read32;
  MTK_SPI3_CLOCK_WRITE32 Write32;
} MTK_SPI3_CLOCK_IO;

typedef struct {
  uint8_t ParentIndex;
  uint8_t MuxEnabled;
  uint8_t GateEnabled;
} MTK_SPI3_CLOCK_STATE;

typedef enum {
  MtkSpi3ClockStatusOk = 0,
  MtkSpi3ClockStatusInvalidArgument,
  MtkSpi3ClockStatusTimeout,
  MtkSpi3ClockStatusReadbackMismatch
} MTK_SPI3_CLOCK_STATUS;

MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockGetState(
  const MTK_SPI3_CLOCK_IO *Io,
  MTK_SPI3_CLOCK_STATE *State
  );

/* Select the Linux-described SPI parent CLK_TOP_SYSPLL3_D2 (index 1). */
MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockConfigure(
  const MTK_SPI3_CLOCK_IO *Io
  );

/* Enable/disable both the SPI selector mux and the SPI3 infra gate. */
MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockSetEnabled(
  const MTK_SPI3_CLOCK_IO *Io,
  uint8_t Enabled
  );

/* Restore independently observed mux/gate states, including mixed states. */
MTK_SPI3_CLOCK_STATUS
MtkSpi3ClockRestoreState(
  const MTK_SPI3_CLOCK_IO *Io,
  const MTK_SPI3_CLOCK_STATE *State
  );

#ifdef __cplusplus
}
#endif
#endif
