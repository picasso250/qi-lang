; Stage 2 opt-in checked filesystem primitives, Linux x86_64.
; Return a normal list on success, a private list header with len=-errno on error.
; Only std/fs may consume these sentinel lists; callers must never index errors.
section .text
_fs_list_dir_checked:
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx
    mov rcx, 24
    call _rt_alloc
    mov [rbp-16], rax
    mov rcx, [rbp-8]
    mov rdx, [rcx]
    mov r8, [rcx+8]
    cmp r8, 0
    je _fsld_bad_path
    xor r9, r9
_fsld_scan:
    cmp r9, r8
    jge _fsld_open
    cmp byte [rdx+r9], 0
    je _fsld_bad_path
    inc r9
    jmp _fsld_scan
_fsld_open:
    mov rcx, [rbp-8]
    mov rdi, [rcx]
    mov esi, 65536
    xor edx, edx
    mov eax, 2
    syscall
    test rax, rax
    jl _fsld_error
    mov [rbp-24], rax
    mov rcx, 4096
    call _rt_alloc
    mov [rbp-32], rax
_fsld_chunk:
    mov rdi, [rbp-24]
    mov rsi, [rbp-32]
    mov edx, 4096
    mov eax, 217
    syscall
    test rax, rax
    jl _fsld_close_error
    jz _fsld_success
    mov [rbp-40], rax
    mov qword [rbp-48], 0
_fsld_entry:
    mov rax, [rbp-48]
    cmp rax, [rbp-40]
    jge _fsld_chunk
    mov r8, [rbp-32]
    add r8, rax
    movzx r9d, byte [r8+16]
    movzx r10d, byte [r8+17]
    mov cl, 8
    shl r10, cl
    or r9, r10
    mov [rbp-56], r9
    add r8, 19
    xor r9, r9
_fsld_strlen:
    cmp byte [r8+r9], 0
    je _fsld_dot
    inc r9
    jmp _fsld_strlen
_fsld_dot:
    cmp r9, 1
    jne _fsld_dotdot
    cmp byte [r8], 46
    je _fsld_next
_fsld_dotdot:
    cmp r9, 2
    jne _fsld_push
    cmp byte [r8], 46
    jne _fsld_push
    cmp byte [r8+1], 46
    je _fsld_next
_fsld_push:
    mov rcx, r8
    mov rdx, r9
    call _str_alloc
    mov rcx, [rbp-16]
    mov rdx, rax
    mov r8, 8
    call _arr_push
_fsld_next:
    mov rax, [rbp-48]
    add rax, [rbp-56]
    mov [rbp-48], rax
    jmp _fsld_entry
_fsld_success:
    mov rdi, [rbp-24]
    mov eax, 3
    syscall
    jmp _fsld_done
_fsld_close_error:
    mov [rbp-64], rax
    mov rdi, [rbp-24]
    mov eax, 3
    syscall
    mov rax, [rbp-64]
    jmp _fsld_error
_fsld_bad_path:
    mov rax, -22
_fsld_error:
    mov rcx, [rbp-16]
    mov [rcx+8], rax
    mov qword [rcx+16], 0
_fsld_done:
    mov rax, [rbp-16]
    mov rsp, rbp
    pop rbp
    ret
