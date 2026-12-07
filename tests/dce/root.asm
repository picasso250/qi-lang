asm_root:
    sub rsp, 40
    call $qi$asm_only_target
    add rsp, 40
    ret
asm_data_root:
    sub rsp, 40
    mov rax, [root_table]
    call rax
    add rsp, 40
    ret
section .data
root_table:
    dq $qi$data_only_target
section .text
