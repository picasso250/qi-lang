from pathlib import Path
import re,sys
root=Path(sys.argv[1])
src=(root/"tests/sha256_asm/shani_core.S").read_text(encoding="utf-8")
lines=[]
for raw in src.splitlines():
    row=raw.strip()
    if not row:
        lines.append("")
        continue
    if row.startswith((".intel_syntax",".text",".globl",".p2align")):
        continue
    if row.startswith("# SHA-256 scalar-API"):
        lines.append("; Qi-native x86-64 SHA-NI compressor: readable instructions, no opcode blobs.")
        continue
    if row.startswith("# SHA-NI instruction sequence"):
        lines.append("; SHA-NI sequence adapted from Go crypto/internal/fips140/sha256/sha256block_amd64.s (BSD-3-Clause).")
        lines.append("; See tests/sha256_asm/GO_LICENSE.txt. Requires CPU SHA, SSSE3 and SSE4.1.")
        continue
    if row.startswith("#"):
        lines.append(";"+row[1:])
        continue
    if row=="qi_shani:":
        row="compress:"
    row=re.sub(r"(?i)\bxmmword\s+ptr\s+", "", row)
    row=row.replace("[rip+.flip_mask]","[rel .flip_mask]").replace("[rip+.K256]","[rel .K256]")
    row=row.replace(".quad ", "dq ").replace(".long ", "dd ")
    lines.append(row)
out=root/"std/hash/sha256_shani/sha256_shani.asm"
out.write_text("\n".join(lines)+"\n",encoding="utf-8")
print(f"Source: {len(lines)} lines, {out.stat().st_size} bytes; SHA mnemonics={sum('sha256' in x for x in lines)}; generated db={'    db ' in out.read_text()}")
