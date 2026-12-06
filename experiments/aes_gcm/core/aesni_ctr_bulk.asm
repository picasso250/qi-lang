; Independently developed 4-way AES-NI counter-mode pipeline.
; Each round processes four independent counters before the next key load,
; hiding the AESENC dependency latency. Remaining 0..3 blocks use scalar loop.
; Qi internal Win64 ABI: RCX=J0-derived counter*, RDX=round keys*,
; R8=src*, R9=dst*, [rsp+40]=number of complete 16-byte blocks.
; Rbx/rsi preserved. XMM0-5 are volatile on Win64; no XMM6+ used.
; The input counter is the 96-bit nonce, big-endian final word overwritten.
aesni_ctr_bulk:
    push rbx
    push rsi
    mov rbx, [rsp+56]
    mov rsi, rdx
    sub rsp, 32
    movdqu xmm5, [rcx]
    movdqu [rsp], xmm5
    mov eax, 2
.loop4:
    cmp rbx, 4
    jl .loop1
    mov r10d, eax
    bswap r10d
    mov [rsp+12], r10d
    movdqu xmm0, [rsp]
    inc eax
    mov r10d, eax
    bswap r10d
    mov [rsp+12], r10d
    movdqu xmm1, [rsp]
    inc eax
    mov r10d, eax
    bswap r10d
    mov [rsp+12], r10d
    movdqu xmm2, [rsp]
    inc eax
    mov r10d, eax
    bswap r10d
    mov [rsp+12], r10d
    movdqu xmm3, [rsp]
    inc eax
    movdqu xmm4, [rsi]
    pxor xmm0, xmm4
    pxor xmm1, xmm4
    pxor xmm2, xmm4
    pxor xmm3, xmm4
    movdqu xmm4, [rsi+16]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+32]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+48]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+64]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+80]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+96]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+112]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+128]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+144]
    aesenc xmm0, xmm4
    aesenc xmm1, xmm4
    aesenc xmm2, xmm4
    aesenc xmm3, xmm4
    movdqu xmm4, [rsi+160]
    aesenclast xmm0, xmm4
    aesenclast xmm1, xmm4
    aesenclast xmm2, xmm4
    aesenclast xmm3, xmm4
    movdqu xmm5, [r8]
    pxor xmm0, xmm5
    movdqu [r9], xmm0
    movdqu xmm5, [r8+16]
    pxor xmm1, xmm5
    movdqu [r9+16], xmm1
    movdqu xmm5, [r8+32]
    pxor xmm2, xmm5
    movdqu [r9+32], xmm2
    movdqu xmm5, [r8+48]
    pxor xmm3, xmm5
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
    mov [rsp+12], r10d
    movdqu xmm0, [rsp]
    movdqu xmm4, [rsi]
    pxor xmm0, xmm4
    movdqu xmm4, [rsi+16]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+32]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+48]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+64]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+80]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+96]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+112]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+128]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+144]
    aesenc xmm0, xmm4
    movdqu xmm4, [rsi+160]
    aesenclast xmm0, xmm4
    movdqu xmm5, [r8]
    pxor xmm0, xmm5
    movdqu [r9], xmm0
    add r8, 16
    add r9, 16
    inc eax
    dec rbx
    jmp .loop1
.done:
    add rsp, 32
    pop rsi
    pop rbx
    ret
