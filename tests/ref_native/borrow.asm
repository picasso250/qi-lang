foreign_call:
    ; Raw stack storage, not a managed Qi object. Win64 fifth argument.
    sub rsp, 88
    mov r11, rcx
    mov rax, 0xfedcba98cdef00ab
    mov [rsp+48], rax
    mov qword [rsp+56], -7
    mov rax, 0x3ff8000000000000
    mov [rsp+64], rax
    mov rax, 0x123456789abcdef0
    mov [rsp+72], rax
    lea rax, [rsp+48]
    mov [rsp+32], rax
    mov ecx, 1
    mov edx, 2
    mov r8d, 3
    mov r9d, 4
    call r11
    cmp rax, 123
    jne foreign_bad
    mov rax, 0x87654321123400ab
    cmp [rsp+48], rax
    jne foreign_bad
    cmp qword [rsp+56], 42
    jne foreign_bad
    mov rax, 0x3ff8000000000000
    cmp [rsp+64], rax
    jne foreign_bad
    mov rax, 0x123456789abcdef0
    cmp [rsp+72], rax
    jne foreign_bad
    mov eax, 1
    add rsp, 88
    ret
foreign_bad:
    xor eax, eax
    add rsp, 88
    ret
