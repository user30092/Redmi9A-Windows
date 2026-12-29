#ifndef MTK_UART_16550_CORE_H_
#define MTK_UART_16550_CORE_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef uint32_t (*MTK_UART_MMIO_READ32)(void *Context, uintptr_t Address);
typedef void (*MTK_UART_MMIO_WRITE32)(
    void *Context,
    uintptr_t Address,
    uint32_t Value
);

typedef struct {
    void *Context;
    uintptr_t BaseAddress;
    uint32_t RegisterShift;
    uint32_t PollLimit;
    MTK_UART_MMIO_READ32 Read32;
    MTK_UART_MMIO_WRITE32 Write32;
} MTK_UART_16550_PORT;

/*
 * Standard 16550 data/status transport only. These helpers do not initialize
 * the UART, set baud rate, or change any control registers.
 */
size_t MtkUart16550Write(
    const MTK_UART_16550_PORT *Port,
    const uint8_t *Buffer,
    size_t NumberOfBytes
);

size_t MtkUart16550Read(
    const MTK_UART_16550_PORT *Port,
    uint8_t *Buffer,
    size_t NumberOfBytes
);

bool MtkUart16550Poll(const MTK_UART_16550_PORT *Port);

#ifdef __cplusplus
}
#endif

#endif
