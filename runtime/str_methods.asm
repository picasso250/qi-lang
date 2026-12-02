; ── builtin str methods (M5.2) ──
; `str` is an immutable { data: &u8, len: i64 } descriptor. No routine creates
; an interior pointer: every returned str comes from _str_alloc (fresh copy).
; Every live heap pointer is kept in a [rbp-...] slot across _rt_alloc /
; _str_alloc / _arr_push so the conservative GC always sees a real base address.

; ── _str_contains: rcx = &str s, rdx = &str sub ──
; returns: rax = 1 when sub occurs in s (empty sub is always found), else 0
_str_contains:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov r10, [rdx]          ; sub.data
    mov r11, [rdx+8]        ; sub.len
    test r11, r11
    jz .yes
    mov r9, [rcx+8]         ; s.len
    cmp r11, r9
    jg .no
    sub r9, r11             ; last start index = s.len - sub.len
    mov r8, [rcx]           ; s.data
    xor ecx, ecx            ; i = 0
.outer:
    cmp rcx, r9
    jg .no
    xor edx, edx            ; j = 0
.inner:
    cmp rdx, r11
    jge .yes
    mov rax, rcx
    add rax, rdx
    mov al, [r8+rax]
    cmp al, [r10+rdx]
    jne .next
    inc rdx
    jmp .inner
.next:
    inc rcx
    jmp .outer
.yes:
    mov eax, 1
    mov rsp, rbp
    pop rbp
    ret
.no:
    xor eax, eax
    mov rsp, rbp
    pop rbp
    ret

; ── _str_starts_with: rcx = &str s, rdx = &str pre ──
; returns: rax = 1 when s begins with pre (empty pre returns 1), else 0
_str_starts_with:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov r8, [rcx]           ; s.data
    mov r11, [rcx+8]        ; s.len
    mov r9, [rdx]           ; pre.data
    mov r10, [rdx+8]        ; pre.len
    test r10, r10
    jz .yes
    cmp r10, r11
    jg .no
    xor ecx, ecx
.loop:
    cmp rcx, r10
    jge .yes
    mov al, [r8+rcx]
    cmp al, [r9+rcx]
    jne .no
    inc rcx
    jmp .loop
.yes:
    mov eax, 1
    mov rsp, rbp
    pop rbp
    ret
.no:
    xor eax, eax
    mov rsp, rbp
    pop rbp
    ret

; ── _str_ends_with: rcx = &str s, rdx = &str suf ──
; returns: rax = 1 when s ends with suf (empty suf returns 1), else 0
_str_ends_with:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov r8, [rcx]           ; s.data
    mov r11, [rcx+8]        ; s.len
    mov r9, [rdx]           ; suf.data
    mov r10, [rdx+8]        ; suf.len
    test r10, r10
    jz .yes
    cmp r10, r11
    jg .no
    sub r11, r10            ; offset = s.len - suf.len
    add r8, r11
    xor ecx, ecx
.loop:
    cmp rcx, r10
    jge .yes
    mov al, [r8+rcx]
    cmp al, [r9+rcx]
    jne .no
    inc rcx
    jmp .loop
.yes:
    mov eax, 1
    mov rsp, rbp
    pop rbp
    ret
.no:
    xor eax, eax
    mov rsp, rbp
    pop rbp
    ret

; ── _str_find: rcx = &str s, rdx = &str sub ──
; returns: rax = &option[i64] { tag, payload } -> some(first index) or none
_str_find:
    push rbp
    mov rbp, rsp
    sub rsp, 64
    mov [rbp-8], rcx        ; rooted s
    mov [rbp-16], rdx       ; rooted sub
    mov r10, [rdx]          ; sub.data
    mov r11, [rdx+8]        ; sub.len
    mov qword [rbp-24], 0   ; found index
    test r11, r11
    jz .some
    mov r9, [rcx+8]         ; s.len
    cmp r11, r9
    jg .none
    sub r9, r11
    mov r8, [rcx]           ; s.data
    xor ecx, ecx
.outer:
    cmp rcx, r9
    jg .none
    xor edx, edx
.inner:
    cmp rdx, r11
    jge .some_at
    mov rax, rcx
    add rax, rdx
    mov al, [r8+rax]
    cmp al, [r10+rdx]
    jne .next
    inc rdx
    jmp .inner
.next:
    inc rcx
    jmp .outer
.some_at:
    mov [rbp-24], rcx
.some:
    mov ecx, 16
    call _rt_alloc
    mov qword [rax], 1
    mov rdx, [rbp-24]
    mov [rax+8], rdx
    mov rsp, rbp
    pop rbp
    ret
.none:
    mov ecx, 16
    call _rt_alloc
    mov qword [rax], 0
    mov qword [rax+8], 0
    mov rsp, rbp
    pop rbp
    ret

; ── _str_trim: rcx = &str s ──
; returns: rax = &str with leading and trailing ASCII whitespace removed
; (space 32, tab 9, CR 13, LF 10). Always a fresh _str_alloc copy.
_str_trim:
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx        ; rooted s
    mov rax, [rcx]
    mov [rbp-16], rax       ; data
    mov rax, [rcx+8]
    mov [rbp-24], rax       ; len
    mov qword [rbp-32], 0   ; start
    mov [rbp-40], rax       ; end (exclusive)
.start_loop:
    mov rax, [rbp-32]
    cmp rax, [rbp-40]
    jge .end_loop
    mov rdx, [rbp-16]
    movzx ecx, byte [rdx+rax]
    cmp ecx, 32
    je .start_adv
    cmp ecx, 9
    je .start_adv
    cmp ecx, 10
    je .start_adv
    cmp ecx, 13
    je .start_adv
    jmp .end_loop
.start_adv:
    inc qword [rbp-32]
    jmp .start_loop
.end_loop:
    mov rax, [rbp-40]
    cmp rax, [rbp-32]
    jle .alloc
    dec rax
    mov rdx, [rbp-16]
    movzx ecx, byte [rdx+rax]
    cmp ecx, 32
    je .end_adv
    cmp ecx, 9
    je .end_adv
    cmp ecx, 10
    je .end_adv
    cmp ecx, 13
    je .end_adv
    jmp .alloc
.end_adv:
    dec qword [rbp-40]
    jmp .end_loop
.alloc:
    mov rcx, [rbp-16]
    add rcx, [rbp-32]
    mov rdx, [rbp-40]
    sub rdx, [rbp-32]
    call _str_alloc
    mov rsp, rbp
    pop rbp
    ret

; ── _str_split: rcx = &str s, rdx = &str sep ──
; returns: rax = &list[str] of freshly allocated pieces.
; Non-overlapping split from left to right; an empty sep splits into 1-byte
; strings ("".split("") -> []).
_str_split:
    push rbp
    mov rbp, rsp
    sub rsp, 128
    mov [rbp-8], rcx        ; rooted s
    mov [rbp-16], rdx       ; rooted sep
    mov rax, [rcx]
    mov [rbp-56], rax       ; s.data
    mov rax, [rcx+8]
    mov [rbp-64], rax       ; s.len
    mov rax, [rdx]
    mov [rbp-72], rax       ; sep.data
    mov rax, [rdx+8]
    mov [rbp-80], rax       ; sep.len
    mov ecx, 24
    call _rt_alloc
    mov qword [rax], 0
    mov qword [rax+8], 0
    mov qword [rax+16], 0
    mov [rbp-24], rax       ; rooted out list[str]
    mov qword [rbp-32], 0   ; i
    mov qword [rbp-40], 0   ; start
    mov rax, [rbp-80]
    test rax, rax
    jz .bytes
    mov rcx, [rbp-64]
    sub rcx, rax
    mov [rbp-88], rcx       ; last start index
.scan:
    mov rcx, [rbp-32]
    cmp rcx, [rbp-88]
    jg .tail
    xor edx, edx
    mov r8, [rbp-56]
    mov r9, [rbp-72]
.match:
    cmp rdx, [rbp-80]
    jge .hit
    mov rax, rcx
    add rax, rdx
    mov al, [r8+rax]
    cmp al, [r9+rdx]
    jne .miss
    inc rdx
    jmp .match
.miss:
    inc qword [rbp-32]
    jmp .scan
.hit:
    mov rcx, [rbp-56]
    add rcx, [rbp-40]
    mov rdx, [rbp-32]
    sub rdx, [rbp-40]
    call _str_alloc
    mov [rbp-48], rax       ; root the piece across _arr_push
    mov rcx, [rbp-24]
    mov rdx, [rbp-48]
    mov r8, 8
    call _arr_push
    mov rcx, [rbp-32]
    add rcx, [rbp-80]
    mov [rbp-32], rcx
    mov [rbp-40], rcx
    jmp .scan
.tail:
    mov rcx, [rbp-56]
    add rcx, [rbp-40]
    mov rdx, [rbp-64]
    sub rdx, [rbp-40]
    call _str_alloc
    mov [rbp-48], rax
    mov rcx, [rbp-24]
    mov rdx, [rbp-48]
    mov r8, 8
    call _arr_push
    mov rax, [rbp-24]
    mov rsp, rbp
    pop rbp
    ret
.bytes:
    mov rax, [rbp-64]
    test rax, rax
    jz .done
    mov qword [rbp-32], 0
.byte_loop:
    mov rcx, [rbp-32]
    cmp rcx, [rbp-64]
    jge .done
    mov rcx, [rbp-56]
    add rcx, [rbp-32]
    mov rdx, 1
    call _str_alloc
    mov [rbp-48], rax
    mov rcx, [rbp-24]
    mov rdx, [rbp-48]
    mov r8, 8
    call _arr_push
    inc qword [rbp-32]
    jmp .byte_loop
.done:
    mov rax, [rbp-24]
    mov rsp, rbp
    pop rbp
    ret
