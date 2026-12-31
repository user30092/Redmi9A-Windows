#include <Base.h>

#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/SerialPortLib.h>

#include "MtkUart16550Core.h"

STATIC
UINT32
MtkUartMmioRead32(
    VOID *Context,
    uintptr_t Address
    )
{
    (VOID)Context;
    return MmioRead32((UINTN)Address);
}

STATIC
VOID
MtkUartMmioWrite32(
    VOID *Context,
    uintptr_t Address,
    UINT32 Value
    )
{
    (VOID)Context;
    MmioWrite32((UINTN)Address, Value);
}

STATIC
MTK_UART_16550_PORT
MtkUartGetPort(VOID)
{
    MTK_UART_16550_PORT Port;

    Port.Context       = NULL;
    Port.BaseAddress   = (uintptr_t)FixedPcdGet64(PcdMtkUartBaseAddress);
    Port.RegisterShift = (uint32_t)FixedPcdGet8(PcdMtkUartRegisterShift);
    Port.PollLimit     = (uint32_t)FixedPcdGet32(PcdMtkUartPollLimit);
    Port.Read32        = MtkUartMmioRead32;
    Port.Write32       = MtkUartMmioWrite32;

    return Port;
}

RETURN_STATUS
EFIAPI
SerialPortInitialize(VOID)
{
    /*
     * Do not probe or reprogram the peripheral before its LK handoff state
     * has been characterized. Only validate the static configuration here.
     */
    if ((FixedPcdGet64(PcdMtkUartBaseAddress) == 0U) ||
        (FixedPcdGet32(PcdMtkUartPollLimit) == 0U) ||
        (FixedPcdGet8(PcdMtkUartRegisterShift) > 4U)) {
        return RETURN_DEVICE_ERROR;
    }

    return RETURN_SUCCESS;
}

UINTN
EFIAPI
SerialPortWrite(
    IN UINT8 *Buffer,
    IN UINTN NumberOfBytes
    )
{
    MTK_UART_16550_PORT Port;

    if ((NumberOfBytes == 0U) || (Buffer == NULL)) {
        return 0U;
    }

    Port = MtkUartGetPort();
    return (UINTN)MtkUart16550Write(
        &Port,
        (const uint8_t *)Buffer,
        (size_t)NumberOfBytes
        );
}

UINTN
EFIAPI
SerialPortRead(
    OUT UINT8 *Buffer,
    IN UINTN NumberOfBytes
    )
{
    MTK_UART_16550_PORT Port;

    if ((NumberOfBytes == 0U) || (Buffer == NULL)) {
        return 0U;
    }

    Port = MtkUartGetPort();
    return (UINTN)MtkUart16550Read(
        &Port,
        (uint8_t *)Buffer,
        (size_t)NumberOfBytes
        );
}

BOOLEAN
EFIAPI
SerialPortPoll(VOID)
{
    MTK_UART_16550_PORT Port;

    Port = MtkUartGetPort();
    return MtkUart16550Poll(&Port) ? TRUE : FALSE;
}

RETURN_STATUS
EFIAPI
SerialPortSetControl(IN UINT32 Control)
{
    (VOID)Control;
    return RETURN_UNSUPPORTED;
}

RETURN_STATUS
EFIAPI
SerialPortGetControl(OUT UINT32 *Control)
{
    if (Control == NULL) {
        return RETURN_INVALID_PARAMETER;
    }

    /* Modem-control routing is unknown; do not synthesize signal values. */
    return RETURN_UNSUPPORTED;
}

RETURN_STATUS
EFIAPI
SerialPortSetAttributes(
    IN OUT UINT64 *BaudRate,
    IN OUT UINT32 *ReceiveFifoDepth,
    IN OUT UINT32 *Timeout,
    IN OUT EFI_PARITY_TYPE *Parity,
    IN OUT UINT8 *DataBits,
    IN OUT EFI_STOP_BITS_TYPE *StopBits
    )
{
    /*
     * MediaTek requires a nonstandard high-speed/fractional divisor setup
     * above 115200 baud. Keep the LK-configured line format untouched until
     * its clock tree and exact divisor state are known.
     */
    (VOID)BaudRate;
    (VOID)ReceiveFifoDepth;
    (VOID)Timeout;
    (VOID)Parity;
    (VOID)DataBits;
    (VOID)StopBits;

    return RETURN_UNSUPPORTED;
}
