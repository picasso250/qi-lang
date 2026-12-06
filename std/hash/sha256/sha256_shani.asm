; Qi-native x86-64 SHA-NI compressor: readable instructions, no opcode blobs.
; SHA-NI sequence adapted from Go crypto/internal/fips140/sha256/sha256block_amd64.s (BSD-3-Clause).
; See tests/sha256_asm/GO_LICENSE.txt. Requires CPU SHA, SSSE3 and SSE4.1.
compress:
sub rsp, 104
movdqu [rsp+0], xmm6
movdqu [rsp+16], xmm7
movdqu [rsp+32], xmm8
movdqu [rsp+48], xmm9
movdqu [rsp+64], xmm10
movdqu [rsp+80], xmm11
mov r10, rcx
mov r9, rdx
test r8, r8
jz .done
movdqu xmm1, [r10]
movdqu xmm2, [r10+16]
pshufd xmm1, xmm1, 0xb1
pshufd xmm2, xmm2, 0x1b
movdqa xmm7, xmm1
palignr xmm1, xmm2, 0x08
pblendw xmm2, xmm7, 0xf0
movdqu xmm8, [rel .flip_mask]
lea r11, [rel .K256]
.round_loop:
movdqa xmm9, xmm1
movdqa xmm10, xmm2
movdqu xmm0, [r9]
pshufb xmm0, xmm8
movdqa xmm3, xmm0
movdqu xmm11, [r11]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
movdqu xmm0, [r9+16]
pshufb xmm0, xmm8
movdqa xmm4, xmm0
movdqu xmm11, [r11+32]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm3, xmm4
movdqu xmm0, [r9+32]
pshufb xmm0, xmm8
movdqa xmm5, xmm0
movdqu xmm11, [r11+64]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm4, xmm5
movdqu xmm0, [r9+48]
pshufb xmm0, xmm8
movdqa xmm6, xmm0
movdqu xmm11, [r11+96]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm6
palignr xmm7, xmm5, 0x04
paddd xmm3, xmm7
sha256msg2 xmm3, xmm6
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm5, xmm6
movdqa xmm0, xmm3
movdqu xmm11, [r11+128]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm3
palignr xmm7, xmm6, 0x04
paddd xmm4, xmm7
sha256msg2 xmm4, xmm3
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm6, xmm3
movdqa xmm0, xmm4
movdqu xmm11, [r11+160]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm4
palignr xmm7, xmm3, 0x04
paddd xmm5, xmm7
sha256msg2 xmm5, xmm4
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm3, xmm4
movdqa xmm0, xmm5
movdqu xmm11, [r11+192]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm5
palignr xmm7, xmm4, 0x04
paddd xmm6, xmm7
sha256msg2 xmm6, xmm5
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm4, xmm5
movdqa xmm0, xmm6
movdqu xmm11, [r11+224]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm6
palignr xmm7, xmm5, 0x04
paddd xmm3, xmm7
sha256msg2 xmm3, xmm6
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm5, xmm6
movdqa xmm0, xmm3
movdqu xmm11, [r11+256]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm3
palignr xmm7, xmm6, 0x04
paddd xmm4, xmm7
sha256msg2 xmm4, xmm3
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm6, xmm3
movdqa xmm0, xmm4
movdqu xmm11, [r11+288]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm4
palignr xmm7, xmm3, 0x04
paddd xmm5, xmm7
sha256msg2 xmm5, xmm4
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm3, xmm4
movdqa xmm0, xmm5
movdqu xmm11, [r11+320]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm5
palignr xmm7, xmm4, 0x04
paddd xmm6, xmm7
sha256msg2 xmm6, xmm5
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm4, xmm5
movdqa xmm0, xmm6
movdqu xmm11, [r11+352]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm6
palignr xmm7, xmm5, 0x04
paddd xmm3, xmm7
sha256msg2 xmm3, xmm6
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm5, xmm6
movdqa xmm0, xmm3
movdqu xmm11, [r11+384]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm3
palignr xmm7, xmm6, 0x04
paddd xmm4, xmm7
sha256msg2 xmm4, xmm3
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
sha256msg1 xmm6, xmm3
movdqa xmm0, xmm4
movdqu xmm11, [r11+416]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm4
palignr xmm7, xmm3, 0x04
paddd xmm5, xmm7
sha256msg2 xmm5, xmm4
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
movdqa xmm0, xmm5
movdqu xmm11, [r11+448]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
movdqa xmm7, xmm5
palignr xmm7, xmm4, 0x04
paddd xmm6, xmm7
sha256msg2 xmm6, xmm5
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
movdqa xmm0, xmm6
movdqu xmm11, [r11+480]
paddd xmm0, xmm11
sha256rnds2 xmm2, xmm1
pshufd xmm0, xmm0, 0x0e
sha256rnds2 xmm1, xmm2
paddd xmm1, xmm9
paddd xmm2, xmm10
add r9, 64
dec r8
jnz .round_loop
pshufd xmm1, xmm1, 0x1b
pshufd xmm2, xmm2, 0xb1
movdqa xmm7, xmm1
pblendw xmm1, xmm2, 0xf0
palignr xmm2, xmm7, 0x08
movdqu [r10], xmm1
movdqu [r10+16], xmm2
.done:
movdqu xmm11, [rsp+80]
movdqu xmm10, [rsp+64]
movdqu xmm9, [rsp+48]
movdqu xmm8, [rsp+32]
movdqu xmm7, [rsp+16]
movdqu xmm6, [rsp+0]
add rsp, 104
ret
.flip_mask:
dq 0x0405060700010203, 0x0c0d0e0f08090a0b
.K256:
dd 0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5
dd 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5
dd 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3
dd 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174
dd 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc
dd 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da
dd 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7
dd 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967
dd 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13
dd 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85
dd 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3
dd 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070
dd 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5
dd 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3
dd 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208
dd 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
