; Independent AES-128 round schedule: FIPS 197, 10 rounds.
; Qi internal ABI: RCX=input ptr, RDX=176-byte round keys, R8=output ptr.
; XMM0/XMM1 volatile on Windows; no heap allocations or external calls.
aesni_block:
    movdqu xmm0, [rcx]
    movdqu xmm1, [rdx]
    pxor xmm0, xmm1
    movdqu xmm1, [rdx+16]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+32]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+48]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+64]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+80]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+96]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+112]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+128]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+144]
    aesenc xmm0, xmm1
    movdqu xmm1, [rdx+160]
    aesenclast xmm0, xmm1
    movdqu [r8], xmm0
    ret
