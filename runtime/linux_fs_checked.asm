; Stage 2 opt-in checked filesystem primitives, Linux x86_64.
; Return a normal list on success, a private list header with len=-errno on error.
; Only std/fs may consume these sentinel lists; callers must never index errors.
section .text
_fs_read_checked:
    push rbp
    mov rbp, rsp
    sub rsp, 256
    mov [rbp-8], rcx
    mov rdx, [rcx]
    mov r8, [rcx+8]
    cmp r8, 0
    je _fsr_bad_path
    xor r9, r9
_fsr_scan:
    cmp r9, r8
    jge _fsr_open
    cmp byte [rdx+r9], 0
    je _fsr_bad_path
    inc r9
    jmp _fsr_scan
_fsr_open:
    mov rcx, [rbp-8]
    mov rdi, [rcx]
    xor esi, esi
    xor edx, edx
    mov eax, 2
    syscall
    test rax, rax
    jl _fsr_error
    mov [rbp-16], rax
    ; fstat(fd) and reject directories explicitly, before SEEK_END (which
    ; otherwise may report EINVAL and misleadingly resemble a bad path).
    mov rdi, rax
    lea rsi, [rbp-240]      ; 144-byte x86_64 struct stat, no local overlap
    mov eax, 5              ; sys_fstat
    syscall
    test rax, rax
    jl _fsr_close_error
    mov eax, [rbp-216]      ; st_mode offset 24
    and eax, 0xf000         ; S_IFMT
    cmp eax, 0x4000         ; S_IFDIR
    je _fsr_is_dir
    mov rdi, [rbp-16]
    xor esi, esi
    mov edx, 2
    mov eax, 8
    syscall
    test rax, rax
    jl _fsr_close_error
    mov [rbp-24], rax
    mov rdi, [rbp-16]
    xor esi, esi
    xor edx, edx
    mov eax, 8
    syscall
    test rax, rax
    jl _fsr_close_error
    mov rcx, [rbp-24]
    inc rcx
    call _rt_alloc
    mov [rbp-32], rax
    mov qword [rbp-40], 0
    ; Even zero-length lseek results must be probed: directories return EISDIR,
    ; while procfs-like zero-stat pseudo-files must not appear to be empty.
    cmp qword [rbp-24], 0
    jne _fsr_loop
    mov rdi, [rbp-16]
    mov rsi, [rbp-32]
    mov edx, 1
    xor eax, eax
    syscall
    test rax, rax
    jl _fsr_close_error
    jz _fsr_success
    mov rax, -95          ; EOPNOTSUPP: non-regular zero-stat source
    jmp _fsr_close_error
_fsr_loop:
    mov rax, [rbp-40]
    cmp rax, [rbp-24]
    jge _fsr_success
    mov rdi, [rbp-16]
    mov rsi, [rbp-32]
    add rsi, rax
    mov rdx, [rbp-24]
    sub rdx, rax
    xor eax, eax
    syscall
    test rax, rax
    jl _fsr_close_error
    jz _fsr_short_read
    add [rbp-40], rax
    jmp _fsr_loop
_fsr_success:
    mov rdi, [rbp-16]
    mov eax, 3
    syscall
    mov rcx, 24
    call _rt_alloc
    mov rdx, [rbp-32]
    mov [rax], rdx
    mov rdx, [rbp-40]
    mov [rax+8], rdx
    mov [rax+16], rdx
    jmp _fsr_done
_fsr_is_dir:
    mov rax, -21            ; EISDIR
    jmp _fsr_close_error
_fsr_short_read:
    mov rax, -5           ; EIO: unexpected EOF during known-length read
_fsr_close_error:
    mov [rbp-48], rax
    mov rdi, [rbp-16]
    mov eax, 3
    syscall
    mov rax, [rbp-48]
    jmp _fsr_error
_fsr_bad_path:
    mov rax, -22          ; EINVAL for interior NUL
_fsr_error:
    mov [rbp-48], rax
    mov rcx, 24
    call _rt_alloc
    mov rdx, [rbp-48]
    mov [rax+8], rdx
_fsr_done:
    mov rsp, rbp
    pop rbp
    ret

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
