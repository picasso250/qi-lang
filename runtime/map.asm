; ── Builtin open-addressing hash map[K, V] runtime (GC-managed) ──
; Header layout (64 bytes, 8-byte aligned):
;   +0  states:  &u8   (0=empty, 1=occupied, 2=tombstone)
;   +8  len:     i64   (live entry count)
;   +16 cap:     i64   (power of 2; 0 when empty)
;   +24 keys:    &u64  (GC-scanned key slots)
;   +32 vals:    &u64  (GC-scanned value slots)
;   +40 used:    i64   (occupied + tombstone count)
;   +48 hash_fn: fn(rcx=key) -> rax=u64
;   +56 eq_fn:   fn(rcx=k1, rdx=k2) -> rax=0|1

section .text

; ── _hash_i64: fast 64-bit integer mixer ──
; rcx = key, returns rax = hash
_hash_i64:
    mov rax, rcx
    mov rdx, rax
    mov cl, 30
    shr rdx, cl
    xor rax, rdx
    mov r8, 1099511628211
    imul rax, r8
    mov rdx, rax
    mov cl, 27
    shr rdx, cl
    xor rax, rdx
    imul rax, r8
    mov rdx, rax
    mov cl, 31
    shr rdx, cl
    xor rax, rdx
    ret

; ── _hash_str: FNV-1a 64-bit hash over str { data, len } ──
; rcx = &str, returns rax = hash
_hash_str:
    mov r8, [rcx]           ; data
    mov r9, [rcx+8]         ; len
    mov rax, 1469598103934665603
    mov r10, 1099511628211
    xor edx, edx
_hash_str_loop:
    cmp rdx, r9
    jge _hash_str_done
    movzx r11d, byte [r8+rdx]
    xor rax, r11
    imul rax, r10
    inc rdx
    jmp _hash_str_loop
_hash_str_done:
    ret

; ── _hash_combine: mix two 64-bit hashes ──
; rcx = h1, rdx = h2, returns rax = mixed hash
_hash_combine:
    mov rax, rcx
    xor rax, rdx
    mov r8, 1099511628211
    imul rax, r8
    mov r8, 1469598103934665603
    add rax, r8
    ret

; ── _eq_i64: scalar equality callback ──
; rcx = a, rdx = b, returns rax = 0 or 1
_eq_i64:
    xor eax, eax
    cmp rcx, rdx
    sete al
    ret

; ── _eq_str: string equality callback ──
_eq_str:
    jmp _str_equal

; ── _map_new: allocate empty 64B map header ──
; rcx = hash_fn, rdx = eq_fn, returns rax = &map
_map_new:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov [rbp-8], rcx
    mov [rbp-16], rdx
    mov rcx, 64
    call _rt_alloc
    mov rcx, [rbp-8]
    mov [rax+48], rcx
    mov rdx, [rbp-16]
    mov [rax+56], rdx
    mov rsp, rbp
    pop rbp
    ret

; ── _map_rehash: resize/rebuild map to new_cap (power of 2) ──
; rcx = &map, rdx = new_cap
_map_rehash:
    push rbp
    mov rbp, rsp
    sub rsp, 128
    mov [rbp-8], rcx        ; map
    mov [rbp-16], rdx       ; new_cap
    mov rax, [rcx]
    mov [rbp-24], rax       ; old_states
    mov rax, [rcx+16]
    mov [rbp-32], rax       ; old_cap
    mov rax, [rcx+24]
    mov [rbp-40], rax       ; old_keys
    mov rax, [rcx+32]
    mov [rbp-48], rax       ; old_vals

    ; Allocate new states, keys, vals
    mov rcx, [rbp-16]
    call _rt_alloc
    mov [rbp-56], rax       ; new_states
    mov rcx, [rbp-16]
    imul rcx, 8
    call _rt_alloc
    mov [rbp-64], rax       ; new_keys
    mov rcx, [rbp-16]
    imul rcx, 8
    call _rt_alloc
    mov [rbp-72], rax       ; new_vals

    mov qword [rbp-80], 0   ; i = 0
    mov qword [rbp-88], 0   ; inserted count
_map_rehash_loop:
    mov rax, [rbp-80]
    cmp rax, [rbp-32]
    jge _map_rehash_commit
    mov r8, [rbp-24]
    movzx ecx, byte [r8+rax]
    cmp ecx, 1
    jne _map_rehash_next
    mov r8, [rbp-40]
    mov rcx, [r8+rax*8]
    mov [rbp-96], rcx       ; key
    mov r8, [rbp-48]
    mov rdx, [r8+rax*8]
    mov [rbp-104], rdx      ; val
    mov r8, [rbp-8]
    mov rax, [r8+48]        ; hash_fn
    call rax
    mov r8, [rbp-16]
    dec r8                  ; mask = new_cap - 1
    and rax, r8             ; idx
_map_rehash_probe:
    mov r9, [rbp-56]
    movzx ecx, byte [r9+rax]
    test ecx, ecx
    jz _map_rehash_place
    inc rax
    and rax, r8
    jmp _map_rehash_probe
_map_rehash_place:
    mov byte [r9+rax], 1
    mov r9, [rbp-64]
    mov r10, [rbp-96]
    mov [r9+rax*8], r10
    mov r9, [rbp-72]
    mov r10, [rbp-104]
    mov [r9+rax*8], r10
    inc qword [rbp-88]
_map_rehash_next:
    inc qword [rbp-80]
    jmp _map_rehash_loop
_map_rehash_commit:
    mov rcx, [rbp-8]
    mov rax, [rbp-56]
    mov [rcx], rax
    mov rax, [rbp-88]
    mov [rcx+8], rax        ; len
    mov [rcx+40], rax       ; used = len (tombstones purged)
    mov rax, [rbp-16]
    mov [rcx+16], rax       ; cap
    mov rax, [rbp-64]
    mov [rcx+24], rax       ; keys
    mov rax, [rbp-72]
    mov [rcx+32], rax       ; vals
    mov rsp, rbp
    pop rbp
    ret

; ── _map_find_slot: locate occupied slot for key, or -1 ──
; rcx = &map, rdx = key, returns rax = slot index or -1
_map_find_slot:
    push rbp
    mov rbp, rsp
    sub rsp, 64
    mov [rbp-8], rcx        ; map
    mov [rbp-16], rdx       ; key
    cmp qword [rcx+8], 0
    je _map_find_miss
    cmp qword [rcx+16], 0
    je _map_find_miss
    mov rax, [rcx+48]       ; hash_fn
    mov rcx, rdx
    call rax
    mov rcx, [rbp-8]
    mov r8, [rcx+16]
    dec r8                  ; mask
    and rax, r8
    mov [rbp-24], rax       ; idx
    mov [rbp-32], r8        ; mask
_map_find_probe:
    mov rcx, [rbp-8]
    mov r9, [rcx]           ; states
    mov rax, [rbp-24]
    movzx edx, byte [r9+rax]
    test edx, edx
    jz _map_find_miss
    cmp edx, 1
    jne _map_find_advance
    mov r9, [rcx+24]        ; keys
    mov r9, [r9+rax*8]      ; stored key
    mov r10, [rcx+56]       ; eq_fn
    mov rcx, r9
    mov rdx, [rbp-16]
    call r10
    test rax, rax
    jnz _map_find_hit
_map_find_advance:
    mov rax, [rbp-24]
    inc rax
    and rax, [rbp-32]
    mov [rbp-24], rax
    jmp _map_find_probe
_map_find_hit:
    mov rax, [rbp-24]
    mov rsp, rbp
    pop rbp
    ret
_map_find_miss:
    mov rax, -1
    mov rsp, rbp
    pop rbp
    ret

; ── _map_set: insert or overwrite key -> val ──
; rcx = &map, rdx = key, r8 = val
_map_set:
    push rbp
    mov rbp, rsp
    sub rsp, 80
    mov [rbp-8], rcx        ; map
    mov [rbp-16], rdx       ; key
    mov [rbp-24], r8        ; val

    ; Ensure capacity with load factor < 0.7
    mov rax, [rcx+16]       ; cap
    test rax, rax
    jnz _map_set_check_load
    mov rdx, 8
    call _map_rehash
    jmp _map_set_ready
_map_set_check_load:
    mov r9, [rcx+40]        ; used
    inc r9
    imul r9, 10
    mov r10, rax
    imul r10, 7
    cmp r9, r10
    jl _map_set_ready
    mov r9, [rcx+8]         ; len
    add r9, r9
    cmp r9, rax
    jl _map_set_rehash_same
    add rax, rax
_map_set_rehash_same:
    mov rdx, rax
    call _map_rehash
_map_set_ready:
    mov rcx, [rbp-8]
    mov rax, [rcx+48]       ; hash_fn
    mov rcx, [rbp-16]       ; key
    call rax
    mov rcx, [rbp-8]
    mov r8, [rcx+16]
    dec r8
    and rax, r8
    mov [rbp-32], rax       ; idx
    mov [rbp-40], r8        ; mask
    mov qword [rbp-48], -1  ; first_tomb
_map_set_probe:
    mov rcx, [rbp-8]
    mov r9, [rcx]           ; states
    mov rax, [rbp-32]
    movzx edx, byte [r9+rax]
    test edx, edx
    jz _map_set_insert
    cmp edx, 2
    jne _map_set_check_eq
    cmp qword [rbp-48], -1
    jne _map_set_advance
    mov [rbp-48], rax
    jmp _map_set_advance
_map_set_check_eq:
    mov r9, [rcx+24]        ; keys
    mov r9, [r9+rax*8]
    mov r10, [rcx+56]       ; eq_fn
    mov rcx, r9
    mov rdx, [rbp-16]
    call r10
    test rax, rax
    jz _map_set_advance
    ; Existing key found -> overwrite val
    mov rcx, [rbp-8]
    mov r9, [rcx+32]        ; vals
    mov rax, [rbp-32]
    mov r10, [rbp-24]
    mov [r9+rax*8], r10
    jmp _map_set_done
_map_set_advance:
    mov rax, [rbp-32]
    inc rax
    and rax, [rbp-40]
    mov [rbp-32], rax
    jmp _map_set_probe
_map_set_insert:
    mov rcx, [rbp-8]
    mov rax, [rbp-48]       ; first_tomb
    cmp rax, -1
    jne _map_set_use_tomb
    mov rax, [rbp-32]
    inc qword [rcx+40]      ; used++
_map_set_use_tomb:
    mov r9, [rcx]
    mov byte [r9+rax], 1
    mov r9, [rcx+24]
    mov r10, [rbp-16]
    mov [r9+rax*8], r10
    mov r9, [rcx+32]
    mov r10, [rbp-24]
    mov [r9+rax*8], r10
    inc qword [rcx+8]       ; len++
_map_set_done:
    xor eax, eax
    mov rsp, rbp
    pop rbp
    ret

; ── _map_has: return bool (0 or 1) if key exists ──
; rcx = &map, rdx = key
_map_has:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    call _map_find_slot
    cmp rax, 0
    jl _map_has_no
    mov rax, 1
    jmp _map_has_done
_map_has_no:
    xor eax, eax
_map_has_done:
    mov rsp, rbp
    pop rbp
    ret

; ── _map_get: return option[V] ({ tag=0 } for none, { tag=1, val } for some) ──
; rcx = &map, rdx = key
_map_get:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov [rbp-8], rcx        ; map
    call _map_find_slot
    mov [rbp-16], rax       ; slot or -1
    mov rcx, 16
    call _rt_alloc          ; opt { tag, val }
    mov rdx, [rbp-16]
    cmp rdx, 0
    jl _map_get_done        ; tag already 0 (none)
    mov qword [rax], 1      ; tag = 1 (some)
    mov rcx, [rbp-8]
    mov r8, [rcx+32]        ; vals
    mov r9, [r8+rdx*8]
    mov [rax+8], r9
_map_get_done:
    mov rsp, rbp
    pop rbp
    ret

; ── _map_del: remove key if present, return bool (1 if deleted, 0 otherwise) ──
; rcx = &map, rdx = key
_map_del:
    push rbp
    mov rbp, rsp
    sub rsp, 32
    mov [rbp-8], rcx
    call _map_find_slot
    cmp rax, 0
    jl _map_del_no
    mov rcx, [rbp-8]
    mov r8, [rcx]           ; states
    mov byte [r8+rax], 2    ; tombstone
    mov r8, [rcx+24]        ; clear key & val pointers for GC
    mov qword [r8+rax*8], 0
    mov r8, [rcx+32]
    mov qword [r8+rax*8], 0
    dec qword [rcx+8]       ; len--
    mov rax, 1
    jmp _map_del_done
_map_del_no:
    xor eax, eax
_map_del_done:
    mov rsp, rbp
    pop rbp
    ret

; ── _map_keys: collect all live keys into a new list[K] ──
; rcx = &map, rdx = key elem_size (1, 2 or 4 for narrow unsigned, 8 otherwise)
_map_keys:
    push rbp
    mov rbp, rsp
    sub rsp, 64
    mov [rbp-8], rcx        ; map
    mov [rbp-16], rdx       ; elem_size
    mov rcx, 24
    call _rt_alloc
    mov [rbp-24], rax       ; list header
    mov qword [rbp-32], 0   ; i = 0
_map_keys_loop:
    mov rcx, [rbp-8]
    mov rax, [rbp-32]
    cmp rax, [rcx+16]       ; i < cap
    jge _map_keys_done
    mov r8, [rcx]           ; states
    movzx edx, byte [r8+rax]
    cmp edx, 1
    jne _map_keys_next
    mov r8, [rcx+24]        ; keys
    mov rdx, [r8+rax*8]     ; key value
    mov rcx, [rbp-24]       ; list
    mov r8, [rbp-16]        ; elem_size
    call _arr_push
_map_keys_next:
    inc qword [rbp-32]
    jmp _map_keys_loop
_map_keys_done:
    mov rax, [rbp-24]
    mov rsp, rbp
    pop rbp
    ret
