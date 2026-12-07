load_u8:
    movzx eax, byte [rcx]
    ret
load_u16:
    movzx eax, word [rcx]
    ret
load_u32:
    mov eax, dword [rcx]
    ret
load_i64:
    mov rax, qword [rcx]
    ret
store_u8:
    mov byte [rcx], dl
    ret
store_u16:
    mov word [rcx], dx
    ret
store_u32:
    mov dword [rcx], edx
    ret
store_i64:
    mov qword [rcx], rdx
    ret
