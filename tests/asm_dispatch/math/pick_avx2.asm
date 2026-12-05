pick: ; comment after entry label must not break symbol rewriting
    jmp .body
.body:
    mov rax, rcx
    add rax, rdx
    add rax, 100
    ret

pick5:
    mov rax, [rsp+40]
    add rax, 100
    ret