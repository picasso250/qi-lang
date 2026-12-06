; Four-block GHASH accumulator: (S xor C1)*H^4 xor C2*H^3 xor C3*H^2 xor C4*H.
; XOR carryless 256-bit products first, then reduce ONCE per 4 blocks.
; Fixed x86-64 baseline AES-GCM feature mask (AES-NI + PCLMUL + SSSE3).
; Internal Qi Win64 ABI: state, reflected H powers*, source, 4-block group count,
; [rsp+40]=two 16-byte bit-reversal lookup/mask arrays.
; Preserve nonvolatile GPRs and XMM6/XMM7 (Win64 callee-save).
ghash_quad:
    push rbx
    push rsi
    push rdi
    push rbp
    sub rsp, 32
    movdqu [rsp], xmm6
    movdqu [rsp+16], xmm7
    mov rbx, r9
    mov rsi, r8
    mov rdi, rcx
    mov rbp, [rsp+104]
    movdqu xmm2, [rdi]
.loop:
    cmp rbx, 0
    je .done
    pxor xmm6, xmm6
    pxor xmm7, xmm7
    ; block 1: H^4
    movdqu xmm0, [rsi]
    movdqa xmm1, xmm0
    movdqu xmm4, [rbp]
    pand xmm0, xmm4
    psrlw xmm1, 4
    pand xmm1, xmm4
    movdqu xmm5, [rbp+16]
    pshufb xmm5, xmm1
    movdqu xmm1, [rbp+16]
    pshufb xmm1, xmm0
    psllw xmm1, 4
    por xmm1, xmm5
    pxor xmm2, xmm1
    movdqu xmm3, [rdx]
    movdqa xmm0, xmm2
    pclmulqdq xmm0, xmm3, 0
    movdqa xmm1, xmm2
    pclmulqdq xmm1, xmm3, 17
    ; Karatsuba cross term: (a_lo xor a_hi)*(b_lo xor b_hi) xor p00 xor p11
    movdqa xmm4, xmm2
    psrldq xmm4, 8
    pxor xmm4, xmm2
    movdqa xmm5, xmm3
    psrldq xmm5, 8
    pxor xmm5, xmm3
    pclmulqdq xmm4, xmm5, 0
    pxor xmm4, xmm0
    pxor xmm4, xmm1
    movdqa xmm5, xmm4
    pslldq xmm4, 8
    pxor xmm0, xmm4
    psrldq xmm5, 8
    pxor xmm1, xmm5
    pxor xmm6, xmm0
    pxor xmm7, xmm1
    ; block 2: H^3
    movdqu xmm0, [rsi+16]
    movdqa xmm1, xmm0
    movdqu xmm4, [rbp]
    pand xmm0, xmm4
    psrlw xmm1, 4
    pand xmm1, xmm4
    movdqu xmm5, [rbp+16]
    pshufb xmm5, xmm1
    movdqu xmm1, [rbp+16]
    pshufb xmm1, xmm0
    psllw xmm1, 4
    por xmm1, xmm5
    movdqa xmm2, xmm1
    movdqu xmm3, [rdx+16]
    movdqa xmm0, xmm2
    pclmulqdq xmm0, xmm3, 0
    movdqa xmm1, xmm2
    pclmulqdq xmm1, xmm3, 17
    ; Karatsuba cross term: (a_lo xor a_hi)*(b_lo xor b_hi) xor p00 xor p11
    movdqa xmm4, xmm2
    psrldq xmm4, 8
    pxor xmm4, xmm2
    movdqa xmm5, xmm3
    psrldq xmm5, 8
    pxor xmm5, xmm3
    pclmulqdq xmm4, xmm5, 0
    pxor xmm4, xmm0
    pxor xmm4, xmm1
    movdqa xmm5, xmm4
    pslldq xmm4, 8
    pxor xmm0, xmm4
    psrldq xmm5, 8
    pxor xmm1, xmm5
    pxor xmm6, xmm0
    pxor xmm7, xmm1
    ; block 3: H^2
    movdqu xmm0, [rsi+32]
    movdqa xmm1, xmm0
    movdqu xmm4, [rbp]
    pand xmm0, xmm4
    psrlw xmm1, 4
    pand xmm1, xmm4
    movdqu xmm5, [rbp+16]
    pshufb xmm5, xmm1
    movdqu xmm1, [rbp+16]
    pshufb xmm1, xmm0
    psllw xmm1, 4
    por xmm1, xmm5
    movdqa xmm2, xmm1
    movdqu xmm3, [rdx+32]
    movdqa xmm0, xmm2
    pclmulqdq xmm0, xmm3, 0
    movdqa xmm1, xmm2
    pclmulqdq xmm1, xmm3, 17
    ; Karatsuba cross term: (a_lo xor a_hi)*(b_lo xor b_hi) xor p00 xor p11
    movdqa xmm4, xmm2
    psrldq xmm4, 8
    pxor xmm4, xmm2
    movdqa xmm5, xmm3
    psrldq xmm5, 8
    pxor xmm5, xmm3
    pclmulqdq xmm4, xmm5, 0
    pxor xmm4, xmm0
    pxor xmm4, xmm1
    movdqa xmm5, xmm4
    pslldq xmm4, 8
    pxor xmm0, xmm4
    psrldq xmm5, 8
    pxor xmm1, xmm5
    pxor xmm6, xmm0
    pxor xmm7, xmm1
    ; block 4: H^1
    movdqu xmm0, [rsi+48]
    movdqa xmm1, xmm0
    movdqu xmm4, [rbp]
    pand xmm0, xmm4
    psrlw xmm1, 4
    pand xmm1, xmm4
    movdqu xmm5, [rbp+16]
    pshufb xmm5, xmm1
    movdqu xmm1, [rbp+16]
    pshufb xmm1, xmm0
    psllw xmm1, 4
    por xmm1, xmm5
    movdqa xmm2, xmm1
    movdqu xmm3, [rdx+48]
    movdqa xmm0, xmm2
    pclmulqdq xmm0, xmm3, 0
    movdqa xmm1, xmm2
    pclmulqdq xmm1, xmm3, 17
    ; Karatsuba cross term: (a_lo xor a_hi)*(b_lo xor b_hi) xor p00 xor p11
    movdqa xmm4, xmm2
    psrldq xmm4, 8
    pxor xmm4, xmm2
    movdqa xmm5, xmm3
    psrldq xmm5, 8
    pxor xmm5, xmm3
    pclmulqdq xmm4, xmm5, 0
    pxor xmm4, xmm0
    pxor xmm4, xmm1
    movdqa xmm5, xmm4
    pslldq xmm4, 8
    pxor xmm0, xmm4
    psrldq xmm5, 8
    pxor xmm1, xmm5
    pxor xmm6, xmm0
    pxor xmm7, xmm1
    movdqa xmm0, xmm6
    movdqa xmm1, xmm7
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
    add rsi, 64
    dec rbx
    jmp .loop
.done:
    movdqu [rdi], xmm2
    movdqu xmm6, [rsp]
    movdqu xmm7, [rsp+16]
    add rsp, 32
    pop rbp
    pop rdi
    pop rsi
    pop rbx
    ret
