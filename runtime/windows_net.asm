; M8 optional WinSock2 TCP: all imports added only when network builtins are used.
; Internal result: >=0 success, <0 negative WSA error code. WinSock int returns
; checked as 32-bit eax (SOCKET_ERROR) before converting to Qi i64.
extern WSAStartup
extern WSAGetLastError
extern socket
extern bind
extern listen
extern accept
extern connect
extern getsockname
extern recv
extern send
extern closesocket

section .data
_net_wsa_started:
    dq 0

section .text

_net_wsa_init:
    push rbp
    mov rbp, rsp
    sub rsp, 544              ; 32 byte home + 512 byte WSADATA storage
    cmp qword [_net_wsa_started], 1
    je _net_wsa_ok
    mov ecx, 514              ; MAKEWORD(2,2)
    lea rdx, [rsp+32]
    call WSAStartup
    test eax, eax
    jnz _net_wsa_err
    mov qword [_net_wsa_started], 1
_net_wsa_ok:
    xor eax, eax
    jmp _net_wsa_end
_net_wsa_err:
    mov eax, eax              ; WinSock int return: upper half of rax is unspecified
    neg rax                   ; WSAStartup itself returns the positive error code
_net_wsa_end:
    mov rsp, rbp
    pop rbp
    ret

_net_wsa_error:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    call WSAGetLastError
    mov eax, eax              ; zero-extend the 32-bit WinSock error code
    test eax, eax
    jnz _net_wsa_error_nonzero
    mov eax, 1                ; never return success on a failed WinSock call
_net_wsa_error_nonzero:
    neg rax
    mov rsp, rbp
    pop rbp
    ret

; rcx=&sockaddr_in[16], rdx=IPv4 numeric big-endian, r8=port.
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
    push rbp
    mov rbp, rsp
    sub rsp, 128
    mov [rbp-8], rcx
    mov [rbp-16], rdx
    call _net_wsa_init
    test rax, rax
    jl _net_tcp_listen_done
    mov ecx, 2               ; AF_INET
    mov edx, 1               ; SOCK_STREAM
    xor r8d, r8d
    call socket
    cmp rax, -1              ; INVALID_SOCKET = all ones
    je _net_tcp_listen_error
    mov [rbp-24], rax
    lea rcx, [rbp-80]
    mov rdx, [rbp-8]
    mov r8, [rbp-16]
    call _net_tcp_make_addr
    mov rcx, [rbp-24]
    lea rdx, [rbp-80]
    mov r8d, 16
    call bind
    cmp eax, -1
    je _net_tcp_listen_cleanup
    mov rcx, [rbp-24]
    mov edx, 128             ; backlog
    call listen
    cmp eax, -1
    je _net_tcp_listen_cleanup
    mov rax, [rbp-24]
    jmp _net_tcp_listen_done
_net_tcp_listen_cleanup:
    call _net_wsa_error
    mov [rbp-32], rax
    mov rcx, [rbp-24]
    call closesocket
    mov rax, [rbp-32]
    jmp _net_tcp_listen_done
_net_tcp_listen_error:
    call _net_wsa_error
_net_tcp_listen_done:
    mov rsp, rbp
    pop rbp
    ret

_net_tcp_connect:
    push rbp
    mov rbp, rsp
    sub rsp, 128
    mov [rbp-8], rcx
    mov [rbp-16], rdx
    call _net_wsa_init
    test rax, rax
    jl _net_tcp_connect_done
    mov ecx, 2
    mov edx, 1
    xor r8d, r8d
    call socket
    cmp rax, -1
    je _net_tcp_connect_error
    mov [rbp-24], rax
    lea rcx, [rbp-80]
    mov rdx, [rbp-8]
    mov r8, [rbp-16]
    call _net_tcp_make_addr
    mov rcx, [rbp-24]
    lea rdx, [rbp-80]
    mov r8d, 16
    call connect
    cmp eax, -1
    je _net_tcp_connect_cleanup
    mov rax, [rbp-24]
    jmp _net_tcp_connect_done
_net_tcp_connect_cleanup:
    call _net_wsa_error
    mov [rbp-32], rax
    mov rcx, [rbp-24]
    call closesocket
    mov rax, [rbp-32]
    jmp _net_tcp_connect_done
_net_tcp_connect_error:
    call _net_wsa_error
_net_tcp_connect_done:
    mov rsp, rbp
    pop rbp
    ret

_net_tcp_accept:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    xor edx, edx
    xor r8d, r8d
    call accept
    cmp rax, -1
    jne _net_tcp_accept_done
    call _net_wsa_error
_net_tcp_accept_done:
    mov rsp, rbp
    pop rbp
    ret

_net_tcp_local_port:
    push rbp
    mov rbp, rsp
    sub rsp, 112              ; shadow space [rbp-112..rbp-81]; sockaddr starts rbp-80
    mov dword [rbp-16], 16
    lea rdx, [rbp-80]
    lea r8, [rbp-16]
    call getsockname
    cmp eax, -1
    jne _net_tcp_port_ok
    call _net_wsa_error
    jmp _net_tcp_port_done
_net_tcp_port_ok:
    movzx rax, byte [rbp-78]
    mov cl, 8
    shl rax, cl
    movzx rdx, byte [rbp-77]
    add rax, rdx
_net_tcp_port_done:
    mov rsp, rbp
    pop rbp
    ret

_net_tcp_recv:
    test r8, r8
    jle _net_tcp_recv_bad_length
    cmp r8, 2147483647
    jg _net_tcp_recv_bad_length
    push rbp
    mov rbp, rsp
    sub rsp, 32
    xor r9d, r9d             ; flags=0
    call recv
    mov eax, eax              ; normalize 32-bit int result to Qi i64
    cmp eax, -1
    jne _net_tcp_recv_end
    call _net_wsa_error
_net_tcp_recv_end:
    mov rsp, rbp
    pop rbp
    ret
_net_tcp_recv_bad_length:
    mov rax, -22
    ret

_net_tcp_send:
    test r8, r8
    jl _net_tcp_send_bad_length
    cmp r8, 2147483647
    jg _net_tcp_send_bad_length
    push rbp
    mov rbp, rsp
    sub rsp, 32
    xor r9d, r9d             ; flags=0
    call send
    mov eax, eax              ; normalize 32-bit int result to Qi i64
    cmp eax, -1
    jne _net_tcp_send_end
    call _net_wsa_error
_net_tcp_send_end:
    mov rsp, rbp
    pop rbp
    ret
_net_tcp_send_bad_length:
    mov rax, -22
    ret

_net_tcp_close:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    call closesocket
    mov eax, eax              ; normalize 32-bit int result to Qi i64
    cmp eax, -1
    jne _net_tcp_close_end
    call _net_wsa_error
_net_tcp_close_end:
    mov rsp, rbp
    pop rbp
    ret
