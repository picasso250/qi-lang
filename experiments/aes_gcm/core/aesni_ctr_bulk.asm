; Independent AES-CTR, block-at-once API: 16-byte initial nonce+counter (J2),
; AES-128 round keys, input, output, whole 16-byte block count.
; Win64-style Qi ABI: RCX counter, RDX keys, R8 src, R9 dst, [rsp+40] count.
; Uses only XMM0/XMM1/XMM3 and volatile GPRs; preserves RBX/R12.
aesni_ctr_bulk:
    push rbx
    push rsi
    mov rbx, [rsp+56]
    mov rsi, rdx
    sub rsp, 32
    movdqu xmm3, [rcx]
    movdqu [rsp], xmm3
    mov eax, 2
.loop:
    cmp rbx, 0
    je .done
    mov r10d, eax
    bswap r10d
    mov [rsp+12], r10d
    movdqu xmm0, [rsp]
    movdqu xmm1, [rsi]
    pxor xmm0, xmm1
    movdqu xmm1, [rsi+16]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+32]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+48]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+64]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+80]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+96]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+112]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+128]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+144]
    aesenc xmm0, xmm1
    movdqu xmm1, [rsi+160]
    aesenclast xmm0, xmm1
    movdqu xmm1, [r8]
    pxor xmm0, xmm1
    movdqu [r9], xmm0
    add r8, 16
    add r9, 16
    inc eax
    dec rbx
    jmp .loop
.done:
    add rsp, 32
    pop rsi
    pop rbx
    ret
