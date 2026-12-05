pick:
    jmp .body
.body:
    mov rax, rcx
    add rax, rdx
    add rax, 200
    ret

pick5:
    mov rax, [rsp+40]
    add rax, 200
    ret