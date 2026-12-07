; Test-only raw native memory access. Callers own validation and lifetime.
load16:
    movzx eax, word [rcx]
    ret
load32:
    mov eax, dword [rcx]
    ret
load64:
    mov rax, qword [rcx]
    ret
store64:
    mov qword [rcx], rdx
    ret
