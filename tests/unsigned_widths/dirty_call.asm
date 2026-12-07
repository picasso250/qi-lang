dirty_call:
    sub rsp, 56
    mov r11, rcx
    mov rcx, 0x123456789abcffff
    mov rdx, 0x12345678ffffffff
    mov r8, 0x123456789abcc350
    mov r9, 0x12345678b2d05e00
    mov rax, 0x123456789abcea60
    mov [rsp+32], rax
    mov rax, 0x12345678ee6b2800
    mov [rsp+40], rax
    call r11
    add rsp, 56
    ret