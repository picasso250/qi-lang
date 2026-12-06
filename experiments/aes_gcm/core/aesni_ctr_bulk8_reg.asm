; Independent 8-way AES-128 CTR counter-register experiment (A/B vs stack-store version).
; CPU feature requirement: AES-NI only. SSE2 movd/pslldq/por replaces
; 32-bit stack store followed by overlapping 128-bit load.
; Qi Win64 ABI: RCX=nonce counter, RDX=round keys, R8=input, R9=output,
; [rsp+40]=number of complete 16-byte blocks.
; Win64 nonvolatile XMM6-XMM9 are saved/restored; RBX/RSI too.
aesni_ctr_bulk8_reg:
    push rbx
    push rsi
    sub rsp, 96
    mov rbx, [rsp+152]
    mov rsi, rdx
    movdqu [rsp+32], xmm6
    movdqu [rsp+48], xmm7
    movdqu [rsp+64], xmm8
    movdqu [rsp+80], xmm9
    movdqu xmm9, [rcx]
    pslldq xmm9, 4
    psrldq xmm9, 4
    mov eax, 2
.loop8:
    cmp rbx, 8
    jl .loop4
    mov r10d, eax
    bswap r10d
    movd xmm0, r10d
    pslldq xmm0, 12
    por xmm0, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm1, r10d
    pslldq xmm1, 12
    por xmm1, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm2, r10d
    pslldq xmm2, 12
    por xmm2, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm3, r10d
    pslldq xmm3, 12
    por xmm3, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm4, r10d
    pslldq xmm4, 12
    por xmm4, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm5, r10d
    pslldq xmm5, 12
    por xmm5, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm6, r10d
    pslldq xmm6, 12
    por xmm6, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm7, r10d
    pslldq xmm7, 12
    por xmm7, xmm9
    inc eax
    movdqu xmm8, [rsi]
    pxor xmm0, xmm8
    pxor xmm1, xmm8
    pxor xmm2, xmm8
    pxor xmm3, xmm8
    pxor xmm4, xmm8
    pxor xmm5, xmm8
    pxor xmm6, xmm8
    pxor xmm7, xmm8
    movdqu xmm8, [rsi+16]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+32]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+48]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+64]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+80]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+96]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+112]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+128]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+144]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    aesenc xmm4, xmm8
    aesenc xmm5, xmm8
    aesenc xmm6, xmm8
    aesenc xmm7, xmm8
    movdqu xmm8, [rsi+160]
    aesenclast xmm0, xmm8
    aesenclast xmm1, xmm8
    aesenclast xmm2, xmm8
    aesenclast xmm3, xmm8
    aesenclast xmm4, xmm8
    aesenclast xmm5, xmm8
    aesenclast xmm6, xmm8
    aesenclast xmm7, xmm8
    movdqu xmm8, [r8]
    pxor xmm0, xmm8
    movdqu [r9], xmm0
    movdqu xmm8, [r8+16]
    pxor xmm1, xmm8
    movdqu [r9+16], xmm1
    movdqu xmm8, [r8+32]
    pxor xmm2, xmm8
    movdqu [r9+32], xmm2
    movdqu xmm8, [r8+48]
    pxor xmm3, xmm8
    movdqu [r9+48], xmm3
    movdqu xmm8, [r8+64]
    pxor xmm4, xmm8
    movdqu [r9+64], xmm4
    movdqu xmm8, [r8+80]
    pxor xmm5, xmm8
    movdqu [r9+80], xmm5
    movdqu xmm8, [r8+96]
    pxor xmm6, xmm8
    movdqu [r9+96], xmm6
    movdqu xmm8, [r8+112]
    pxor xmm7, xmm8
    movdqu [r9+112], xmm7
    add r8, 128
    add r9, 128
    sub rbx, 8
    jmp .loop8
.loop4:
    cmp rbx, 4
    jl .loop1
    mov r10d, eax
    bswap r10d
    movd xmm0, r10d
    pslldq xmm0, 12
    por xmm0, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm1, r10d
    pslldq xmm1, 12
    por xmm1, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm2, r10d
    pslldq xmm2, 12
    por xmm2, xmm9
    inc eax
    mov r10d, eax
    bswap r10d
    movd xmm3, r10d
    pslldq xmm3, 12
    por xmm3, xmm9
    inc eax
    movdqu xmm8, [rsi]
    pxor xmm0, xmm8
    pxor xmm1, xmm8
    pxor xmm2, xmm8
    pxor xmm3, xmm8
    movdqu xmm8, [rsi+16]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+32]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+48]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+64]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+80]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+96]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+112]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+128]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+144]
    aesenc xmm0, xmm8
    aesenc xmm1, xmm8
    aesenc xmm2, xmm8
    aesenc xmm3, xmm8
    movdqu xmm8, [rsi+160]
    aesenclast xmm0, xmm8
    aesenclast xmm1, xmm8
    aesenclast xmm2, xmm8
    aesenclast xmm3, xmm8
    movdqu xmm8, [r8]
    pxor xmm0, xmm8
    movdqu [r9], xmm0
    movdqu xmm8, [r8+16]
    pxor xmm1, xmm8
    movdqu [r9+16], xmm1
    movdqu xmm8, [r8+32]
    pxor xmm2, xmm8
    movdqu [r9+32], xmm2
    movdqu xmm8, [r8+48]
    pxor xmm3, xmm8
    movdqu [r9+48], xmm3
    add r8, 64
    add r9, 64
    sub rbx, 4
    jmp .loop4
.loop1:
    cmp rbx, 0
    je .done
    mov r10d, eax
    bswap r10d
    movd xmm0, r10d
    pslldq xmm0, 12
    por xmm0, xmm9
    movdqu xmm8, [rsi]
    pxor xmm0, xmm8
    movdqu xmm8, [rsi+16]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+32]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+48]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+64]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+80]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+96]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+112]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+128]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+144]
    aesenc xmm0, xmm8
    movdqu xmm8, [rsi+160]
    aesenclast xmm0, xmm8
    movdqu xmm8, [r8]
    pxor xmm0, xmm8
    movdqu [r9], xmm0
    add r8, 16
    add r9, 16
    inc eax
    dec rbx
    jmp .loop1
.done:
    movdqu xmm6, [rsp+32]
    movdqu xmm7, [rsp+48]
    movdqu xmm8, [rsp+64]
    movdqu xmm9, [rsp+80]
    add rsp, 96
    pop rsi
    pop rbx
    ret
