section .data
aslr_data:
    dq 123
aslr_data_ptr:
    dq aslr_data
times 4096 db 0
aslr_fn_ptr:
    dq aslr_target
section .text
aslr_text_ptr:
    dq aslr_data
aslr_target:
    mov eax, 73
    ret
verify_relocs:
    mov rax, [aslr_data_ptr]
    lea rcx, [aslr_data]
    cmp rax, rcx
    jne aslr_bad
    cmp qword [rax], 123
    jne aslr_bad
    mov rax, [aslr_text_ptr]
    cmp rax, rcx
    jne aslr_bad
    mov rax, [aslr_fn_ptr]
    lea rcx, [aslr_target]
    cmp rax, rcx
    jne aslr_bad
    sub rsp, 40
    call rax
    add rsp, 40
    cmp rax, 73
    jne aslr_bad
    mov eax, 1
    ret
aslr_bad:
    xor eax, eax
    ret
