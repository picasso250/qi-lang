native_i32:
    mov eax, 0x80000001
    ret
native_callback:
    sub rsp, 56
    mov r11, rcx
    mov ecx, 0xffffffff
    mov edx, 0xfffffffe
    mov r8d, 0xfffffffd
    mov r9d, 0xfffffffc
    mov qword [rsp+32], 0xfffffffb
    call r11
    cmp eax, 0xfffffffa
    jne native_callback_bad
    mov eax, 1
    add rsp, 56
    ret
native_callback_bad:
    xor eax, eax
    add rsp, 56
    ret
native_echo:
    mov eax, ecx
    ret
