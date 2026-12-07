; Stage 2 opt-in checked filesystem primitives, Windows x64.
; Success => ordinary list. Error => private list header with len=-GetLastError().
; Interior NUL => -87 (ERROR_INVALID_PARAMETER). Never expose error lists.
extern GetLastError
section .text
_fs_list_dir_checked:
    push rbp
    mov rbp, rsp
    sub rsp, 112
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
    jge _fsld_pattern
    cmp byte [rdx+r9], 0
    je _fsld_bad_path
    inc r9
    jmp _fsld_scan
_fsld_pattern:
    mov rcx, r8
    add rcx, 3
    call _rt_alloc
    mov [rbp-24], rax
    mov rcx, [rbp-8]
    mov rdx, [rcx]
    mov r8, [rcx+8]
    xor r9, r9
_fsld_copy:
    cmp r9, r8
    jge _fsld_copy_end
    mov r10b, [rdx+r9]
    mov [rax+r9], r10b
    inc r9
    jmp _fsld_copy
_fsld_copy_end:
    mov byte [rax+r8], 92
    mov byte [rax+r8+1], 42
    mov byte [rax+r8+2], 0
    mov rcx, 320
    call _rt_alloc
    mov [rbp-32], rax
    mov rcx, [rbp-24]
    mov rdx, rax
    call FindFirstFileA
    cmp rax, -1
    je _fsld_first_error
    mov [rbp-40], rax
_fsld_loop:
    mov r8, [rbp-32]
    add r8, 44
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
    mov rcx, [rbp-40]
    mov rdx, [rbp-32]
    call FindNextFileA
    test eax, eax
    jnz _fsld_loop
    call GetLastError
    mov [rbp-48], rax
    mov rcx, [rbp-40]
    call FindClose
    mov rax, [rbp-48]
    cmp eax, 18          ; ERROR_NO_MORE_FILES
    je _fsld_done
    neg rax
    jmp _fsld_error
_fsld_first_error:
    call GetLastError
    mov [rbp-48], rax
    cmp eax, 2
    jne _fsld_first_fail
    mov rcx, [rbp-8]
    mov rcx, [rcx]
    call GetFileAttributesA
    cmp eax, -1
    je _fsld_first_fail
    and eax, 16
    jnz _fsld_done
_fsld_first_fail:
    mov rax, [rbp-48]
    neg rax
    jmp _fsld_error
_fsld_bad_path:
    mov rax, -87
_fsld_error:
    mov rcx, [rbp-16]
    mov [rcx+8], rax
    mov qword [rcx+16], 0
_fsld_done:
    mov rax, [rbp-16]
    mov rsp, rbp
    pop rbp
    ret
