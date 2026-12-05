; Shared OS adapter helper, linked only for __os_* calls.
; OS adapter helper: copy a Qi str descriptor to a NUL-terminated buffer.
; Returns 0 on embedded NUL / negative length. GC owns returned bytes.
; Unlike a literal, a sliced or concatenated Qi str need not be NUL terminated.
_os_cstr:
    push rbp
    mov rbp, rsp
    sub rsp, 64
    mov [rbp-8], rcx
    mov r8, [rcx+8]
    cmp r8, 0
    jl _os_cstr_bad
    mov r9, [rcx]
    xor r10, r10
_os_cstr_check:
    cmp r10, r8
    jge _os_cstr_copy
    cmp byte [r9+r10], 0
    je _os_cstr_bad
    inc r10
    jmp _os_cstr_check
_os_cstr_copy:
    mov rcx, r8
    inc rcx
    call _rt_alloc
    mov r9, [rbp-8]
    mov r8, [r9+8]
    mov r9, [r9]
    xor r10, r10
_os_cstr_loop:
    cmp r10, r8
    jge _os_cstr_terminate
    mov dl, [r9+r10]
    mov [rax+r10], dl
    inc r10
    jmp _os_cstr_loop
_os_cstr_terminate:
    mov byte [rax+r8], 0
    jmp _os_cstr_done
_os_cstr_bad:
    xor eax, eax
_os_cstr_done:
    mov rsp, rbp
    pop rbp
    ret
