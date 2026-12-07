word_roundtrip:
    mov word [rcx+1], dx
    movzx eax, word [rcx+1]
    ret

word_compare:
    xor eax, eax
    cmp word [rcx], 0
    jne .done
    mov eax, 1
.done:
    ret

word_alu:
    mov word [rcx], 0x1234
    cmp word [rcx], 0x1234
    jne .bad
    mov r8w, word [rcx]
    add r8w, 1
    mov word [rcx], r8w
    movzx rax, word [rcx]
    ret
.bad:
    mov eax, 0
    ret