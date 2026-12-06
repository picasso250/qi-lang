force_aes_caps:
    mov [_qi_cpu_features], rcx
    ret

read_aes_caps:
    mov rax, [_qi_cpu_features]
    ret
