sqrt_bits:
    movq xmm0, rcx
    sqrtsd xmm0, xmm0
    movq rax, xmm0
    ret
