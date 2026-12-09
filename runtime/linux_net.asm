; M8 optional IPv4/TCP runtime. qi internal convention: rcx,rdx,r8 => rax.
; Linux x86_64 raw syscalls return -errno. No libc and no SIGPIPE on send.
section .text

; rcx=&sockaddr_in[16], rdx=IPv4 in conventional numeric order, r8=port.
_net_tcp_make_addr:
    mov r11, rcx
    mov qword [r11], 0
    mov qword [r11+8], 0
    mov byte [r11], 2
    mov r9, r8
    mov cl, 8
    shr r9, cl
    mov byte [r11+2], r9b
    mov byte [r11+3], r8b
    mov r9, rdx
    mov cl, 24
    shr r9, cl
    mov byte [r11+4], r9b
    mov r9, rdx
    mov cl, 16
    shr r9, cl
    mov byte [r11+5], r9b
    mov r9, rdx
    mov cl, 8
    shr r9, cl
    mov byte [r11+6], r9b
    mov byte [r11+7], dl
    ret

_net_tcp_listen:
    push rdi
    push rsi
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx
    mov [rbp-16], rdx
    mov eax, 41             ; socket(AF_INET, SOCK_STREAM|SOCK_CLOEXEC, 0)
    mov edi, 2
    mov esi, 524289         ; SOCK_STREAM=1, SOCK_CLOEXEC=0x80000
    xor edx, edx
    syscall
    test rax, rax
    jl _net_tcp_listen_end
    mov [rbp-24], rax
    lea rcx, [rbp-80]
    mov rdx, [rbp-8]
    mov r8, [rbp-16]
    call _net_tcp_make_addr
    mov eax, 49             ; bind
    mov rdi, [rbp-24]
    lea rsi, [rbp-80]
    mov edx, 16
    syscall
    test rax, rax
    jl _net_tcp_listen_cleanup
    mov eax, 50             ; listen(fd, 128)
    mov rdi, [rbp-24]
    mov esi, 128
    syscall
    test rax, rax
    jl _net_tcp_listen_cleanup
    mov rax, [rbp-24]
    jmp _net_tcp_listen_end
_net_tcp_listen_cleanup:
    mov [rbp-32], rax
    mov eax, 3
    mov rdi, [rbp-24]
    syscall
    mov rax, [rbp-32]
_net_tcp_listen_end:
    mov rsp, rbp
    pop rbp
    pop rsi
    pop rdi
    ret

_net_tcp_connect:
    push rdi
    push rsi
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx
    mov [rbp-16], rdx
    mov eax, 41             ; socket(AF_INET, SOCK_STREAM|SOCK_CLOEXEC, 0)
    mov edi, 2
    mov esi, 524289
    xor edx, edx
    syscall
    test rax, rax
    jl _net_tcp_connect_end
    mov [rbp-24], rax
    lea rcx, [rbp-80]
    mov rdx, [rbp-8]
    mov r8, [rbp-16]
    call _net_tcp_make_addr
    mov eax, 42             ; connect
    mov rdi, [rbp-24]
    lea rsi, [rbp-80]
    mov edx, 16
    syscall
    test rax, rax
    jl _net_tcp_connect_cleanup
    mov rax, [rbp-24]
    jmp _net_tcp_connect_end
_net_tcp_connect_cleanup:
    mov [rbp-32], rax
    mov eax, 3
    mov rdi, [rbp-24]
    syscall
    mov rax, [rbp-32]
_net_tcp_connect_end:
    mov rsp, rbp
    pop rbp
    pop rsi
    pop rdi
    ret

_net_tcp_accept:
    push rdi
    push rsi                 ; rsi is callee-saved in Qi's x64 calling convention
    mov rdi, rcx
    mov eax, 288            ; accept4(fd, NULL, NULL, SOCK_CLOEXEC)
    xor esi, esi
    xor edx, edx
    mov r10d, 524288        ; accepted socket never survives execve
    syscall
    pop rsi
    pop rdi
    ret

_net_tcp_local_port:
    push rdi
    push rsi
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov dword [rbp-40], 16
    mov rdi, rcx
    lea rsi, [rbp-80]
    lea rdx, [rbp-40]
    mov eax, 51             ; getsockname
    syscall
    test rax, rax
    jl _net_tcp_port_end
    movzx rax, byte [rbp-78]
    mov cl, 8
    shl rax, cl
    movzx rdx, byte [rbp-77]
    add rax, rdx
_net_tcp_port_end:
    mov rsp, rbp
    pop rbp
    pop rsi
    pop rdi
    ret

_net_tcp_recv:
    test r8, r8
    jle _net_tcp_recv_bad_len
    push rdi
    push rsi
    mov rdi, rcx
    mov rsi, rdx
    mov rdx, r8
    xor eax, eax            ; read
    syscall
    pop rsi
    pop rdi
    ret
_net_tcp_recv_bad_len:
    mov rax, -22
    ret

_net_tcp_send:
    test r8, r8
    jl _net_tcp_send_bad_len
    push rdi
    push rsi
    mov rdi, rcx
    mov rsi, rdx
    mov rdx, r8
    mov r10d, 16384         ; MSG_NOSIGNAL
    xor r8d, r8d
    xor r9d, r9d
    mov eax, 44             ; sendto(fd, buf, len, MSG_NOSIGNAL, NULL, 0)
    syscall
    pop rsi
    pop rdi
    ret
_net_tcp_send_bad_len:
    mov rax, -22
    ret

_net_tcp_close:
    push rdi
    mov rdi, rcx
    mov eax, 3
    syscall
    pop rdi
    ret
