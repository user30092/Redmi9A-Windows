#include "MtkUart16550Core.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CHECK(Expression) do { if (!(Expression)) return __LINE__; } while (0)

#define UART_LSR_OFFSET 0x14U
#define UART_LSR_DR     0x01U
#define UART_LSR_THRE   0x20U

typedef struct {
    uintptr_t Base;
    bool TxReady;
    uint8_t RxData[16];
    size_t RxLength;
    size_t RxPosition;
    uint8_t TxData[16];
    size_t TxLength;
    uintptr_t LastLsrAddress;
    uintptr_t LastThrAddress;
    size_t LsrReads;
    size_t UnexpectedReads;
} MOCK_UART;

static uint32_t
MockRead32(void *Context, uintptr_t Address)
{
    MOCK_UART *Mock;

    Mock = (MOCK_UART *)Context;
    if (Address == Mock->Base + UART_LSR_OFFSET) {
        uint32_t Status;

        Mock->LastLsrAddress = Address;
        ++Mock->LsrReads;
        Status = Mock->TxReady ? UART_LSR_THRE : 0U;
        if (Mock->RxPosition < Mock->RxLength) {
            Status |= UART_LSR_DR;
        }
        return Status;
    }

    if (Address == Mock->Base) {
        if (Mock->RxPosition < Mock->RxLength) {
            return Mock->RxData[Mock->RxPosition++];
        }
        return 0U;
    }

    ++Mock->UnexpectedReads;
    return 0U;
}

static void
MockWrite32(void *Context, uintptr_t Address, uint32_t Value)
{
    MOCK_UART *Mock;

    Mock = (MOCK_UART *)Context;
    Mock->LastThrAddress = Address;
    if ((Address == Mock->Base) && (Mock->TxLength < sizeof(Mock->TxData))) {
        Mock->TxData[Mock->TxLength++] = (uint8_t)(Value & 0xFFU);
    } else {
        ++Mock->UnexpectedReads;
    }
}

static void
InitPort(
    MTK_UART_16550_PORT *Port,
    MOCK_UART *Mock,
    uint32_t PollLimit
    )
{
    memset(Mock, 0, sizeof(*Mock));
    Mock->Base = (uintptr_t)0x11002000U;
    Port->Context = Mock;
    Port->BaseAddress = Mock->Base;
    Port->RegisterShift = 2U;
    Port->PollLimit = PollLimit;
    Port->Read32 = MockRead32;
    Port->Write32 = MockWrite32;
}

static int
TestTransmitUsesShiftedLsrAndThr(void)
{
    MTK_UART_16550_PORT Port;
    MOCK_UART Mock;
    static const uint8_t Payload[] = { 'O', 'K', '\r', '\n' };

    InitPort(&Port, &Mock, 8U);
    Mock.TxReady = true;

    CHECK(MtkUart16550Write(&Port, Payload, sizeof(Payload)) == sizeof(Payload));
    CHECK(Mock.TxLength == sizeof(Payload));
    CHECK(memcmp(Mock.TxData, Payload, sizeof(Payload)) == 0);
    CHECK(Mock.LastLsrAddress == Mock.Base + 0x14U);
    CHECK(Mock.LastThrAddress == Mock.Base);
    CHECK(Mock.UnexpectedReads == 0U);
    return 0;
}

static int
TestTransmitTimeoutIsBounded(void)
{
    MTK_UART_16550_PORT Port;
    MOCK_UART Mock;
    static const uint8_t Payload[] = { 'X' };

    InitPort(&Port, &Mock, 3U);
    Mock.TxReady = false;

    CHECK(MtkUart16550Write(&Port, Payload, sizeof(Payload)) == 0U);
    CHECK(Mock.LsrReads == 3U);
    CHECK(Mock.TxLength == 0U);
    return 0;
}

static int
TestReceiveAndPoll(void)
{
    MTK_UART_16550_PORT Port;
    MOCK_UART Mock;
    uint8_t Buffer[4] = { 0U, 0U, 0U, 0U };

    InitPort(&Port, &Mock, 4U);
    Mock.RxData[0] = 'A';
    Mock.RxData[1] = 'B';
    Mock.RxLength = 2U;

    CHECK(MtkUart16550Poll(&Port));
    CHECK(MtkUart16550Read(&Port, Buffer, sizeof(Buffer)) == 2U);
    CHECK(Buffer[0] == 'A');
    CHECK(Buffer[1] == 'B');
    CHECK(!MtkUart16550Poll(&Port));
    CHECK(MtkUart16550Read(&Port, Buffer, sizeof(Buffer)) == 0U);
    return 0;
}

static int
TestInvalidAndOverflowingPortsFailClosed(void)
{
    MTK_UART_16550_PORT Port;
    MOCK_UART Mock;
    static const uint8_t Payload[] = { 'X' };

    InitPort(&Port, &Mock, 4U);
    CHECK(MtkUart16550Write(&Port, NULL, 1U) == 0U);
    CHECK(MtkUart16550Write(&Port, Payload, 0U) == 0U);

    Port.BaseAddress = UINTPTR_MAX - 0x10U;
    CHECK(MtkUart16550Write(&Port, Payload, sizeof(Payload)) == 0U);
    CHECK(Mock.LsrReads == 0U);
    CHECK(Mock.TxLength == 0U);
    return 0;
}

int
main(void)
{
    int Result;

    Result = TestTransmitUsesShiftedLsrAndThr();
    if (Result != 0) {
        fprintf(stderr, "TestTransmitUsesShiftedLsrAndThr failed at line %d\n", Result);
        return 1;
    }

    Result = TestTransmitTimeoutIsBounded();
    if (Result != 0) {
        fprintf(stderr, "TestTransmitTimeoutIsBounded failed at line %d\n", Result);
        return 1;
    }

    Result = TestReceiveAndPoll();
    if (Result != 0) {
        fprintf(stderr, "TestReceiveAndPoll failed at line %d\n", Result);
        return 1;
    }

    Result = TestInvalidAndOverflowingPortsFailClosed();
    if (Result != 0) {
        fprintf(stderr, "TestInvalidAndOverflowingPortsFailClosed failed at line %d\n", Result);
        return 1;
    }

    puts("MTK 16550 UART host tests: 4/4 passed");
    return 0;
}
