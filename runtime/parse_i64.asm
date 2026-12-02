; rcx = str descriptor. Return a heap option[i64].
_parse_i64:
    push rbp
    mov rbp, rsp
    sub rsp, 48
    mov r8, [rcx]
    mov r9, [rcx+8]
    test r9, r9
    jz .invalid
    mov r10, 7                ; maximum last digit at the signed limit
    cmp byte [r8], 45
    jne .digits
    mov r10, 8
    inc r8
    dec r9
    jz .invalid
.digits:
    xor eax, eax
    mov r11, 922337203685477580
.loop:
    movzx edx, byte [r8]
    sub rdx, 48
    cmp rdx, 9
    ja .invalid
    cmp rax, r11
    ja .invalid
    jb .append
    cmp rdx, r10
    ja .invalid
.append:
    mov rcx, 10
    imul rax, rcx
    add rax, rdx
    inc r8
    dec r9
    jnz .loop
    cmp r10, 8
    jne .some
    neg rax
.some:
    mov [rbp-8], rax
    mov ecx, 16
    call _rt_alloc
    mov qword [rax], 1
    mov rdx, [rbp-8]
    mov [rax+8], rdx
    jmp .done
.invalid:
    mov ecx, 8
    call _rt_alloc
    mov qword [rax], 0
.done:
    mov rsp, rbp
    pop rbp
    ret
