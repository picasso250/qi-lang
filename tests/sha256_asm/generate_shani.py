#!/usr/bin/env python3
"""Experimental Go SHA-NI block core translation into Qi-linkable raw opcode source.

The SHA compression algorithm and instruction sequence is adapted from Go
src/crypto/internal/fips140/sha256/sha256block_amd64.s (BSD-3-Clause).
GCC/binutils is used ONLY here to assemble a one-time Qi .asm byte blob;
compiling the Qi program subsequently requires no GCC/linker.
"""
from pathlib import Path
import os,re,sys,subprocess,struct
root=Path(sys.argv[1])
gopath=Path(sys.argv[2])
f=gopath/"src/crypto/internal/fips140/sha256/sha256block_amd64.s"
src=f.read_text()
start=src.index("TEXT ·blockSHANI(SB)")
end=src.index("\ndone:\n\tRET",start)+len("\ndone:\n\tRET")
go=src[start:end]
body=go.split("roundLoop:",1)[1].split("// add current hash values with previously saved",1)[0].splitlines()
out=[
"# SHA-256 scalar-API SHA-NI compressor -- temporary prototype",
"# SHA-NI instruction sequence adapted from Go crypto/internal/fips140/sha256/sha256block_amd64.s (BSD-3-Clause).",
".intel_syntax noprefix",".text",".globl qi_shani",
"qi_shani:",
"    sub rsp, 104",
]
for i,x in enumerate(range(6,12)):
    out.append(f"    movdqu xmmword ptr [rsp+{i*16}], xmm{x}")
out.extend([
"    mov r10, rcx",  # packed state32 ptr
"    mov r9, rdx",   # padded data ptr
"    test r8, r8",
"    jz .done",
"    movdqu xmm1, xmmword ptr [r10]",
"    movdqu xmm2, xmmword ptr [r10+16]",
"    pshufd xmm1, xmm1, 0xb1",
"    pshufd xmm2, xmm2, 0x1b",
"    movdqa xmm7, xmm1",
"    palignr xmm1, xmm2, 0x08",
"    pblendw xmm2, xmm7, 0xf0",
"    movdqu xmm8, xmmword ptr [rip+.flip_mask]",
"    lea r11, [rip+.K256]",
".round_loop:"
])
remap=lambda text:re.sub(r'\bX(\d+)\b',lambda m:'xmm'+m.group(1),text)
labels=[]
roundOps={}
for line in body:
    l=line.strip()
    if not l or l.startswith("//"): continue
    if l.startswith("roundLoop:"):continue
    if l.startswith("done:"):break
    if l.startswith("TEXT "):continue
    if l.endswith(":"):
        labels.append(l)
        raise RuntimeError("unexpected label "+l)
    if "//" in l:l=l.split("//",1)[0].strip()
    if not l:continue
    match=re.match(r'([A-Za-z0-9]+)\s+(.*)',l)
    if not match:raise RuntimeError("unparseable "+l)
    op,args=match.groups()
    if op in ("MOVQ","SHRQ","SHLQ","CMPQ","JEQ","ADDQ","LEAQ"):
        # All state and length setup is handled by our ABI wrapper
        continue
    if op=="VMOVDQU" and "flip_mask" in args:
        continue
    if op=="VMOVDQA" and "flip_mask" in args:
        continue
    if op=="VMOVDQU" and "K256" in args:
        continue
    if op=="VMOVDQA":
        a,b=[remap(x.strip()) for x in args.split(",")]
        inst=f"movdqa {b}, {a}"
    elif op=="VMOVDQU":
        a,b=[remap(x.strip()) for x in args.split(",")]
        def cvt_addr(x):
            m=re.fullmatch(r'(\d+)?\((SI|DI)\)',x)
            if m:
                base='r9' if m.group(2)=='SI' else 'r10'
                delta=int(m.group(1) or "0")
                return f"xmmword ptr [{base}{'+'+str(delta) if delta else ''}]"
            return x
        inst=f"movdqu {cvt_addr(b)}, {cvt_addr(a)}"
    elif op=="PADDD":
        a,b=[remap(x.strip()) for x in args.split(",")]
        if m:=re.fullmatch(r'(\d+)?\(AX\)',a):
            ofs=int(m.group(1) or '0')
            a=f"xmmword ptr [r11{('+'+str(ofs)) if ofs else ''}]"
        inst=(f"movdqu xmm11, {a}\n    paddd {b}, xmm11" if "ptr [" in a else f"paddd {b}, {a}")
    elif op in ("SHA256RNDS2","SHA256MSG1","SHA256MSG2","PSHUFB"):
        arr=[remap(x.strip()) for x in args.split(",")]
        if op=="SHA256RNDS2":
            a,b,c=arr
            assert a=="xmm0"
            inst=f"sha256rnds2 {c}, {b}"
        else:
            a,b=arr
            inst=f"{op.lower()} {b}, {a}"
    elif op in ("PSHUFD","PALIGNR","PBLENDW"):
        a,b,c=[remap(x.strip()) for x in args.split(",")]
        assert a.startswith("$")
        inst=f"{op.lower()} {c}, {b}, {a[1:]}"
    else:
        raise RuntimeError("unsupported Go SHA-NI instruction "+l)
    roundOps[op]=roundOps.get(op,0)+1
    out.append("    "+inst)
out.extend([
"    paddd xmm1, xmm9",
"    paddd xmm2, xmm10",
"    add r9, 64",
"    dec r8",
"    jnz .round_loop",
"    pshufd xmm1, xmm1, 0x1b",
"    pshufd xmm2, xmm2, 0xb1",
"    movdqa xmm7, xmm1",
"    pblendw xmm1, xmm2, 0xf0",
"    palignr xmm2, xmm7, 0x08",
"    movdqu xmmword ptr [r10], xmm1",
"    movdqu xmmword ptr [r10+16], xmm2",
".done:"
])
for i,x in reversed(list(enumerate(range(6,12)))):
    out.append(f"    movdqu xmm{x}, xmmword ptr [rsp+{i*16}]")
out.extend(["    add rsp, 104","    ret",
".p2align 4",".flip_mask:",
"    .quad 0x0405060700010203, 0x0c0d0e0f08090a0b",
".p2align 4",".K256:"
])
# Go constant table has 128 little-endian words, repeated once per group.
ks=[]
for k in re.finditer(r'DATA K256<>\+(\d+)\(SB\)/4, \$(0x[0-9a-f]+)',src):
    ks.append((int(k.group(1)),int(k.group(2),16)))
ks.sort()
assert len(ks)==128 and all(k[0]==i*4 for i,k in enumerate(ks))
for i in range(0,len(ks),8):
    out.append("    .long "+", ".join(f"0x{k[1]:08x}" for k in ks[i:i+8]))
target=root/"tests/sha256_asm/shani_core.S"
target.write_text("\n".join(out)+"\n")
obj=root/"tests/sha256_asm/shani_core.obj"
binary=root/"tests/sha256_asm/shani_core.bin"
subprocess.run(["gcc","-c","-x","assembler",str(target),"-o",str(obj)],check=True)
rel=subprocess.run(["objdump","-r",str(obj)],check=True,capture_output=True,text=True)
print("Relocations: ",rel.stdout.strip()[:900])
subprocess.run(["objcopy","-O","binary","-j",".text",str(obj),str(binary)],check=True)
code=binary.read_bytes()
assert len(code)>800
qi=root/"tests/sha256_asm/reference_db.asm"
qi.write_text(
    "; SHA-NI compressor (experimental; packed little-endian u32[8] state, padded byte blocks).\n"
    "; The following opcodes were assembled from tests/sha256_asm/shani_core.S.\n"
    "; SHA-NI instruction sequence adapted from Go crypto/internal/fips140/sha256/sha256block_amd64.s (BSD-3-Clause).\n"
    "; Qi build needs no external assembler: all bytes are encoded by Qi's native assembler.\n"
    "reference_sha256_compress:\n" +
    "".join("    db "+", ".join(str(b) for b in code[i:i+24])+"\n" for i in range(0,len(code),24))
)
print("Generated core: ",len(code),"bytes; ",len(out),"GAS instructions and directives",roundOps)
print("Qi SHA asm:",qi,qi.stat().st_size)
