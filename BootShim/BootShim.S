/*
 * Experimental ARM64 Image-compatible handoff shim.
 * Derived from the ajejdsn/edk2-blossom handoff design and adapted to keep
 * the framebuffer write out of the first dandelion diagnostic build.
 *
 * UEFI_BASE and UEFI_SIZE are mandatory build inputs. The dandelion profile
 * currently reserves a 16 MiB FD at 0x50000000; the build script verifies
 * that the generated FV is exactly that size before packaging.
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

_Entry:
    /*
     * The copied FV must be visible to instruction fetch before branching.
     * Cortex-A53 uses 64-byte cache lines; clean each line to PoU, then
     * invalidate the instruction cache and synchronize the pipeline.
     */
    ldr     x5, _ImageStart + 8
    ldr     x6, _ImageStart + 16
    mov     x7, x5
    add     x8, x5, x6
    bic     x7, x7, #63

_CleanDataCache:
    dc      cvau, x7
    add     x7, x7, #64
    cmp     x7, x8
    b.lo    _CleanDataCache

    dsb     sy
    ic      iallu
    dsb     sy
    isb
    br      x5

_Dead:
    b       _Dead

    .balign 16
_Payload:
    .size _ImageStart, . - _ImageStart
