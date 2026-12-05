; Linked only when the program calls a new std/os primitive.
section .data
_os_empty:
    db 0
section .text

; Extended std/os: &str getters use len=-errno for failure, len=-1 for
; missing getenv. Native calls return 0 or -errno.
_os_getenv:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 64
    call _os_cstr
    test rax, rax
    jz _os_getenv_missing
    mov [rbp-24], rax
    mov rsi, [_gc_stack_high]
    mov rdx, [rsi]                 ; initial argc
    lea rsi, [rsi+rdx*8+16]       ; original envp on process stack
_os_getenv_next:
    mov rdi, [rsi]
    test rdi, rdi
    jz _os_getenv_missing
    mov r9, [rbp-24]
_os_getenv_compare:
    mov al, [r9]
    test al, al
    jz _os_getenv_endkey
    movzx edx, byte [rdi]
    movzx eax, al
    cmp eax, edx
    jne _os_getenv_skip
    inc r9
    inc rdi
    jmp _os_getenv_compare
_os_getenv_endkey:
    cmp byte [rdi], 61
    jne _os_getenv_skip
    lea rdx, [rdi+1]
    mov [rbp-32], rdx
    xor r10, r10
_os_getenv_strlen:
    cmp byte [rdx+r10], 0
    je _os_getenv_found
    inc r10
    jmp _os_getenv_strlen
_os_getenv_found:
    mov [rbp-40], r10
    jmp _os_getenv_make
_os_getenv_skip:
    add rsi, 8
    jmp _os_getenv_next
_os_getenv_missing:
    lea rdx, [_os_empty]
    mov [rbp-32], rdx
    mov qword [rbp-40], -1
_os_getenv_make:
    mov rcx, 16
    call _rt_alloc
    mov rdx, [rbp-32]
    mov [rax], rdx
    mov rdx, [rbp-40]
    mov [rax+8], rdx
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_cwd:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 64
    mov rcx, 4096
    call _rt_alloc
    mov [rbp-24], rax
    mov rdi, rax
    mov esi, 4096
    mov eax, 79                      ; sys_getcwd
    syscall
    test rax, rax
    jl _os_cwd_error
    dec rax                          ; kernel length includes trailing NUL
_os_cwd_error:
    mov [rbp-32], rax
    mov rcx, 16
    call _rt_alloc
    mov rdx, [rbp-24]
    mov [rax], rdx
    mov rdx, [rbp-32]
    mov [rax+8], rdx
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_chdir:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 32
    call _os_cstr
    test rax, rax
    jz _os_chdir_invalid
    mov rdi, rax
    mov eax, 80                     ; sys_chdir
    syscall
    jmp _os_chdir_done
_os_chdir_invalid:
    mov rax, -22                     ; EINVAL
_os_chdir_done:
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_mkdir:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 32
    call _os_cstr
    test rax, rax
    jz _os_mkdir_invalid
    mov rdi, rax
    mov esi, 493                    ; 0755 subject to umask
    mov eax, 83                     ; sys_mkdir
    syscall
    jmp _os_mkdir_done
_os_mkdir_invalid:
    mov rax, -22
_os_mkdir_done:
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_sleep_ms:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 64
    mov rax, rcx
    xor edx, edx
    mov r10, 1000
    div r10
    mov [rbp-24], rax               ; requested seconds
    imul rdx, 1000000
    mov [rbp-32], rdx               ; requested nanoseconds
_os_sleep_retry:
    mov eax, 35                     ; sys_nanosleep(req, rem)
    lea rdi, [rbp-24]
    lea rsi, [rbp-56]              ; nonoverlapping remainder buffer
    syscall
    cmp rax, -4                     ; EINTR: retry remaining duration
    jne _os_sleep_done
    mov r10, [rbp-56]
    mov [rbp-24], r10
    mov r10, [rbp-48]
    mov [rbp-32], r10
    jmp _os_sleep_retry
_os_sleep_done:
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_unix_ms:
    push rbp
    mov rbp, rsp
    push rdi
    push rsi
    sub rsp, 48
    mov eax, 228                    ; clock_gettime(CLOCK_REALTIME)
    xor edi, edi
    lea rsi, [rbp-32]
    syscall
    test rax, rax
    jl _os_unix_done
    mov rax, [rbp-32]
    imul rax, 1000
    mov r10, rax
    mov rax, [rbp-24]
    xor edx, edx
    mov r8, 1000000
    div r8
    add rax, r10
_os_unix_done:
    lea rsp, [rbp-16]
    pop rsi
    pop rdi
    pop rbp
    ret

_os_stdin_read:
    push rdi
    push rsi
    mov rsi, rcx
    test rdx, rdx
    jle _os_stdin_empty
    mov rdi, 0
_os_stdin_retry:
    xor eax, eax                     ; read(0, buf, len)
    syscall
    cmp rax, -4
    je _os_stdin_retry
    jmp _os_stdin_done
_os_stdin_empty:
    xor eax, eax
_os_stdin_done:
    pop rsi
    pop rdi
    ret
