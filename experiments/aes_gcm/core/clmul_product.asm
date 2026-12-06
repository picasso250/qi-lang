; Four independent 64x64 carryless products, per Intel PCLMULQDQ opcode definition.
; Input little-endian polynomial halves, result four 128-bit words at output.
; No Go algorithm or GHASH implementation is used here.
clmul_product:
    movdqu xmm0, [rcx]
    movdqu xmm1, [rdx]
    movdqa xmm2, xmm0
    pclmulqdq xmm2, xmm1, 0
    movdqu [r8], xmm2
    movdqa xmm2, xmm0
    pclmulqdq xmm2, xmm1, 16
    movdqu [r8+16], xmm2
    movdqa xmm2, xmm0
    pclmulqdq xmm2, xmm1, 1
    movdqu [r8+32], xmm2
    movdqa xmm2, xmm0
    pclmulqdq xmm2, xmm1, 17
    movdqu [r8+48], xmm2
    ret
