; Independent streaming GHASH over full 16-byte blocks.
; State and H in reflected 128-bit little-endian GF(2) polynomial form.
; RCX=state*, RDX=H*, R8=src*, R9=block_count, [rsp+40]=2 masks*16.
; PCLMULQDQ, SSSE3 pshufb, SSE2; caller guards AESGCM CPUID combo.
; Nonvolatile RBX/RSI/RDI/RBP preserved; XMM0..XMM5 only (volatile).
ghash_bulk:
    push rbx
    push rsi
    push rdi
    push rbp
    mov rbx, r9
    mov rsi, r8
    mov rdi, rcx
    mov rbp, [rsp+72]
    movdqu xmm2, [rdi]
    movdqu xmm3, [rdx]
.loop:
    cmp rbx, 0
    je .done
    movdqu xmm0, [rsi]
    movdqa xmm1, xmm0
    movdqu xmm4, [rbp]
    pand xmm0, xmm4
    psrlw xmm1, 4
    pand xmm1, xmm4
    movdqu xmm5, [rbp+16]
    ; PSHUFB uses destination as the lookup table, source as indices.
    pshufb xmm5, xmm1
    movdqu xmm1, [rbp+16]
    pshufb xmm1, xmm0
    psllw xmm1, 4
    por xmm1, xmm5
    pxor xmm2, xmm1
    movdqa xmm0, xmm2
    pclmulqdq xmm0, xmm3, 0
    movdqa xmm1, xmm2
    pclmulqdq xmm1, xmm3, 17
    movdqa xmm4, xmm2
    pclmulqdq xmm4, xmm3, 1
    movdqa xmm5, xmm2
    pclmulqdq xmm5, xmm3, 16
    pxor xmm4, xmm5
    movdqa xmm5, xmm4
    pslldq xmm4, 8
    pxor xmm0, xmm4
    psrldq xmm5, 8
    pxor xmm1, xmm5
    movq rax, xmm0
    psrldq xmm0, 8
    movq r8, xmm0
    movq r9, xmm1
    psrldq xmm1, 8
    movq r10, xmm1
    xor rax, r9
    mov r11, r9
    shl r11, 1
    xor rax, r11
    mov r11, r9
    shl r11, 2
    xor rax, r11
    mov r11, r9
    shl r11, 7
    xor rax, r11
    xor r8, r10
    mov r11, r10
    shl r11, 1
    xor r8, r11
    mov r11, r10
    shl r11, 2
    xor r8, r11
    mov r11, r10
    shl r11, 7
    xor r8, r11
    mov r11, r9
    shr r11, 63
    xor r8, r11
    mov r11, r9
    shr r11, 62
    xor r8, r11
    mov r11, r9
    shr r11, 57
    xor r8, r11
    mov r11, r10
    shr r11, 63
    mov rcx, r10
    shr rcx, 62
    xor r11, rcx
    mov rcx, r10
    shr rcx, 57
    xor r11, rcx
    xor rax, r11
    mov rcx, r11
    shl rcx, 1
    xor rax, rcx
    mov rcx, r11
    shl rcx, 2
    xor rax, rcx
    mov rcx, r11
    shl rcx, 7
    xor rax, rcx
    movq xmm2, rax
    movq xmm5, r8
    pslldq xmm5, 8
    pxor xmm2, xmm5
    add rsi, 16
    dec rbx
    jmp .loop
.done:
    movdqu [rdi], xmm2
    pop rbp
    pop rdi
    pop rsi
    pop rbx
    ret
