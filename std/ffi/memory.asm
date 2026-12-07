load_u8:
    movzx eax, byte [rcx]
    ret
load_u16:
    ; Current assembler emits byte MOVZX even for a word operand.
    db 0x0f, 0xb7, 0x01 ; movzx eax, word [rcx]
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
    ; Current assembler does not accept the 16-bit DX register.
    db 0x66, 0x89, 0x11 ; mov word [rcx], dx
    ret
store_u32:
    mov dword [rcx], edx
    ret
store_i64:
    mov qword [rcx], rdx
    ret
