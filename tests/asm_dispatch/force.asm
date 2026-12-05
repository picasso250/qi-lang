force_caps:
    mov [_qi_cpu_features], rcx
    ret

read_caps:
    mov rax, [_qi_cpu_features]
    ret