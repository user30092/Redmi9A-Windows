#include "MtkUart16550Core.h"

#include <limits.h>

#define MTK_UART_REG_RBR 0U
#define MTK_UART_REG_THR 0U
#define MTK_UART_REG_LSR 5U

#define MTK_UART_LSR_DATA_READY 0x01U
#define MTK_UART_LSR_THR_EMPTY  0x20U

static bool
MtkUart16550RegisterAddress(
    const MTK_UART_16550_PORT *Port,
    uint32_t RegisterIndex,
    uintptr_t *Address
    )
{
    uintptr_t Offset;

    if ((Port == NULL) || (Address == NULL) ||
        (Port->RegisterShift >= (uint32_t)(sizeof(uintptr_t) * CHAR_BIT))) {
        return false;
    }

    Offset = (uintptr_t)RegisterIndex << Port->RegisterShift;
    if ((Offset >> Port->RegisterShift) != (uintptr_t)RegisterIndex) {
        return false;
    }

    if (Port->BaseAddress > (UINTPTR_MAX - Offset)) {
        return false;
    }

    *Address = Port->BaseAddress + Offset;
    return true;
}

bool
MtkUart16550Poll(const MTK_UART_16550_PORT *Port)
{
    uintptr_t LsrAddress;

    if ((Port == NULL) || (Port->Read32 == NULL) ||
        !MtkUart16550RegisterAddress(Port, MTK_UART_REG_LSR, &LsrAddress)) {
        return false;
    }

    return ((Port->Read32(Port->Context, LsrAddress) &
             MTK_UART_LSR_DATA_READY) != 0U);
}

size_t
MtkUart16550Read(
    const MTK_UART_16550_PORT *Port,
    uint8_t *Buffer,
    size_t NumberOfBytes
    )
{
    uintptr_t LsrAddress;
    uintptr_t RbrAddress;
    size_t ReadCount;

    if (NumberOfBytes == 0U) {
        return 0U;
    }

    if ((Port == NULL) || (Buffer == NULL) || (Port->Read32 == NULL) ||
        !MtkUart16550RegisterAddress(Port, MTK_UART_REG_LSR, &LsrAddress) ||
        !MtkUart16550RegisterAddress(Port, MTK_UART_REG_RBR, &RbrAddress)) {
        return 0U;
    }

    ReadCount = 0U;
    while (ReadCount < NumberOfBytes) {
        if ((Port->Read32(Port->Context, LsrAddress) &
             MTK_UART_LSR_DATA_READY) == 0U) {
            break;
        }

        Buffer[ReadCount] =
            (uint8_t)(Port->Read32(Port->Context, RbrAddress) & 0xFFU);
        ++ReadCount;
    }

    return ReadCount;
}

size_t
MtkUart16550Write(
    const MTK_UART_16550_PORT *Port,
    const uint8_t *Buffer,
    size_t NumberOfBytes
    )
{
    uintptr_t LsrAddress;
    uintptr_t ThrAddress;
    size_t WrittenCount;
    size_t Index;

    if (NumberOfBytes == 0U) {
        return 0U;
    }

    if ((Port == NULL) || (Buffer == NULL) ||
        (Port->Read32 == NULL) || (Port->Write32 == NULL) ||
        (Port->PollLimit == 0U) ||
        !MtkUart16550RegisterAddress(Port, MTK_UART_REG_LSR, &LsrAddress) ||
        !MtkUart16550RegisterAddress(Port, MTK_UART_REG_THR, &ThrAddress)) {
        return 0U;
    }

    WrittenCount = 0U;
    for (Index = 0U; Index < NumberOfBytes; ++Index) {
        uint32_t Attempt;
        bool Ready;

        Ready = false;
        for (Attempt = 0U; Attempt < Port->PollLimit; ++Attempt) {
            if ((Port->Read32(Port->Context, LsrAddress) &
                 MTK_UART_LSR_THR_EMPTY) != 0U) {
                Ready = true;
                break;
            }
        }

        if (!Ready) {
            break;
        }

        Port->Write32(Port->Context, ThrAddress, (uint32_t)Buffer[Index]);
        ++WrittenCount;
    }

    return WrittenCount;
}
