probe:
    movdqu xmm11, [r11+32]
    movdqu [rsp+80], xmm11
    movdqa xmm9, xmm10
    paddd xmm0, xmm11
    pshufb xmm0, xmm8
    sha256rnds2 xmm2, xmm1
    sha256msg1 xmm3, xmm4
    sha256msg2 xmm3, xmm6
    pshufd xmm0, xmm0, 14
    palignr xmm1, xmm2, 8
    pblendw xmm2, xmm7, 240
    ret