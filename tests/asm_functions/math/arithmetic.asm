; Values use Qi internal integer ABI: rcx, rdx -> rax.
asm_add:
    mov rax, rcx
    add rax, rdx
    ret

asm_twice:
    mov rax, rcx
    add rax, rcx
    ret

asm_ror32:
    mov eax, ecx
    mov ecx, edx
    ror eax, cl
    ret

asm_add3:
    mov rax, rcx
    add rax, rdx
    add rax, r8
    ret

asm_void3:
    ret