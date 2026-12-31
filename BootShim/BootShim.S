/*
 * Experimental ARM64 Image-compatible handoff shim.
 * Source-level port of the audited MT6765 reference mechanism.
 * NOT complete platform firmware; target memory and LK handoff remain unverified.
 * UEFI_BASE and UEFI_SIZE are deliberately mandatory.
 */
#ifndef UEFI_BASE
#error "UEFI_BASE must be supplied explicitly"
#endif
#ifndef UEFI_SIZE
#error "UEFI_SIZE must be supplied explicitly"
#endif
#if UEFI_SIZE == 0
#error "UEFI_SIZE must be non-zero"
#endif
#if (UEFI_SIZE & 0xF) != 0
#error "UEFI_SIZE must be a multiple of 16 for the copy loop"
#endif

    .section .text, "ax"
    .balign 4
    .global _ImageStart
    .type _ImageStart, %function
_ImageStart:
    adr     x1, _Payload
    b       _Start

    /* Linux arm64 Image-compatible header. */
    .quad   UEFI_BASE
    .quad   UEFI_SIZE
    .quad   0
    .quad   0
    .quad   0
    .quad   0
    .ascii  "ARM\x64"
    .long   0

_Start:
    mov     x4, x1
    ldr     x5, _ImageStart + 8
    cmp     x4, x5
    b.eq    _Entry
    ldr     x6, _ImageStart + 16

_CopyLoop:
    ldp     x2, x3, [x4], #16
    stp     x2, x3, [x5], #16
    subs    x6, x6, #16
    b.ne    _CopyLoop
    ldr     x5, _ImageStart + 8
_Entry:
    br      x5
_Dead:
    b       _Dead

    .balign 16
_Payload:
    .size _ImageStart, . - _ImageStart
