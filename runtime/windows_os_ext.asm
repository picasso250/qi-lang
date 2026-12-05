; Linked only when the program calls a new std/os primitive.
extern GetEnvironmentVariableA
extern GetLastError
extern GetCurrentDirectoryA
extern SetCurrentDirectoryA
extern CreateDirectoryA
extern GetSystemTimeAsFileTime
extern Sleep
section .data
_os_env_empty:
    db 0
section .text

; Extended std/os primitives. Inputs are Qi str descriptors; _os_cstr
; supplies a validated NUL-terminated buffer regardless of str origin.
_os_getenv:
    push rbp
    mov rbp, rsp
    sub rsp, 96
    call _os_cstr
    test rax, rax
    jz _os_getenv_missing
    mov [rbp-8], rax                ; name
    mov rcx, rax
    xor edx, edx
    xor r8d, r8d
    call GetEnvironmentVariableA   ; required bytes incl NUL
    test eax, eax
    jz _os_getenv_check_empty
    mov [rbp-16], rax              ; capacity
    mov rcx, rax
    call _rt_alloc
    mov [rbp-24], rax              ; value data
    mov rcx, [rbp-8]
    mov rdx, rax
    mov r8, [rbp-16]
    call GetEnvironmentVariableA
    test eax, eax
    jz _os_getenv_missing
    cmp rax, [rbp-16]              ; concurrent environment mutation
    jge _os_getenv_missing
    mov [rbp-32], rax              ; length excludes NUL
    jmp _os_getenv_make
_os_getenv_check_empty:
    call GetLastError
    test eax, eax
    jne _os_getenv_missing
    lea rax, [_os_env_empty]
    mov [rbp-24], rax
    mov qword [rbp-32], 0
    jmp _os_getenv_make
_os_getenv_missing:
    lea rax, [_os_env_empty]
    mov [rbp-24], rax
    mov qword [rbp-32], -1
_os_getenv_make:
    mov rcx, 16
    call _rt_alloc
    mov rdx, [rbp-24]
    mov [rax], rdx
    mov rdx, [rbp-32]
    mov [rax+8], rdx
    mov rsp, rbp
    pop rbp
    ret

_os_cwd:
    push rbp
    mov rbp, rsp
    sub rsp, 96
    xor ecx, ecx
    xor edx, edx
    call GetCurrentDirectoryA      ; required size incl NUL
    test eax, eax
    jz _os_cwd_fail
    mov [rbp-16], rax              ; allocated capacity
    mov rcx, rax
    call _rt_alloc
    mov [rbp-8], rax
    mov rcx, [rbp-16]
    mov rdx, rax
    call GetCurrentDirectoryA
    test eax, eax
    jz _os_cwd_fail
    cmp rax, [rbp-16]
    jge _os_cwd_fail
    mov [rbp-24], rax
    jmp _os_cwd_make
_os_cwd_fail:
    call GetLastError
    neg rax
    test rax, rax
    jnz _os_cwd_negative
    mov rax, -1
_os_cwd_negative:
    mov [rbp-24], rax
    lea rax, [_os_env_empty]
    mov [rbp-8], rax
_os_cwd_make:
    mov rcx, 16
    call _rt_alloc
    mov rdx, [rbp-8]
    mov [rax], rdx
    mov rdx, [rbp-24]
    mov [rax+8], rdx
    mov rsp, rbp
    pop rbp
    ret

_os_chdir:
    push rbp
    mov rbp, rsp
    sub rsp, 48
    call _os_cstr
    test rax, rax
    jz _os_chdir_invalid
    mov rcx, rax
    call SetCurrentDirectoryA
    test eax, eax
    jz _os_chdir_error
    xor eax, eax
    jmp _os_chdir_done
_os_chdir_error:
    call GetLastError
    neg rax
    jmp _os_chdir_done
_os_chdir_invalid:
    mov rax, -87
_os_chdir_done:
    mov rsp, rbp
    pop rbp
    ret

_os_mkdir:
    push rbp
    mov rbp, rsp
    sub rsp, 48
    call _os_cstr
    test rax, rax
    jz _os_mkdir_invalid
    mov rcx, rax
    xor edx, edx
    call CreateDirectoryA
    test eax, eax
    jz _os_mkdir_error
    xor eax, eax
    jmp _os_mkdir_done
_os_mkdir_error:
    call GetLastError
    neg rax
    jmp _os_mkdir_done
_os_mkdir_invalid:
    mov rax, -87
_os_mkdir_done:
    mov rsp, rbp
    pop rbp
    ret

_os_sleep_ms:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    call Sleep                        ; DWORD milliseconds, high-level splits long waits
    xor eax, eax
    mov rsp, rbp
    pop rbp
    ret

_os_unix_ms:
    push rbp
    mov rbp, rsp
    sub rsp, 48
    lea rcx, [rbp-8]
    call GetSystemTimeAsFileTime     ; 100ns ticks since 1601 UTC
    mov rax, [rbp-8]
    xor edx, edx
    mov r10, 10000
    div r10
    mov r10, 11644473600000
    sub rax, r10                    ; milliseconds from 1601 to 1970
    mov rsp, rbp
    pop rbp
    ret

_os_stdin_read:
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx                ; data
    cmp rdx, 0
    jle _os_stdin_eof
    cmp rdx, 0x7fffffff
    jle _os_stdin_size_ok
    mov rdx, 0x7fffffff
_os_stdin_size_ok:
    mov [rbp-16], rdx               ; size
    mov ecx, -10                   ; STD_INPUT_HANDLE
    call GetStdHandle
    test rax, rax
    jz _os_stdin_invalid
    cmp rax, -1
    je _os_stdin_invalid
    mov rcx, rax
    mov rdx, [rbp-8]
    mov r8, [rbp-16]
    lea r9, [rbp-24]               ; DWORD bytes read
    mov qword [rsp+32], 0
    call ReadFile
    test eax, eax
    jz _os_stdin_error
    mov eax, [rbp-24]
    jmp _os_stdin_done
_os_stdin_error:
    call GetLastError
    cmp eax, 109                   ; broken pipe means EOF
    je _os_stdin_eof
    neg rax
    jmp _os_stdin_done
_os_stdin_invalid:
    mov rax, -6                    ; ERROR_INVALID_HANDLE
    jmp _os_stdin_done
_os_stdin_eof:
    xor eax, eax
_os_stdin_done:
    mov rsp, rbp
    pop rbp
    ret
