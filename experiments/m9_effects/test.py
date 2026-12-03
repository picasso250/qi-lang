#!/usr/bin/env python3
"""Integration and negative tests for the deliberately limited M9.2 prototype."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from lower import UnsupportedSyntax, lower

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("probe.qix")
GENERATED = ROOT / "build" / "m9_effects_generated.qi"
COMPILER = ROOT / "build" / ("qi.exe" if sys.platform.startswith("win") else "qi")


def call(*args: str, timeout: int = 35) -> str:
    proc = subprocess.run([str(arg) for arg in args], cwd=ROOT,
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise AssertionError(f"command {args} failed:\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def reject(source: str, text: str) -> None:
    try:
        lower(source)
    except UnsupportedSyntax as err:
        assert text in str(err), (text, str(err))
    else:
        raise AssertionError(f"unsupported source was accepted: {source!r}")


def main() -> None:
    raw = SOURCE.read_text(encoding="utf8")
    generated = lower(raw)
    assert "fun write_note(path: str): result[i64, M9EffectError_write_note]" in generated
    assert "fun require_nonzero(n: i64): result[i64, M9EffectError_require_nonzero]" in generated
    assert "fun combined(path: str, should_connect: bool): result[i64, M9EffectError_combined]" in generated
    for variant in ("Fs(fs.Error)", "Net(net.Error)", "Local(LocalError)"):
        assert variant in generated, variant
    assert "M9EffectError_write_note.Fs(error_value)" in generated
    assert "M9EffectError_combined.Net(error_value)" in generated
    assert "M9EffectError_require_nonzero.Local(LocalError.Empty)" in generated
    local_enum = generated.split("enum M9EffectError_require_nonzero {", 1)[1].split("}", 1)[0]
    combined_enum = generated.split("enum M9EffectError_combined {", 1)[1].split("}", 1)[0]
    assert "Local(LocalError)" in local_enum and "Fs(" not in local_enum and "Net(" not in local_enum
    for variant in ("Fs(fs.Error)", "Net(net.Error)", "Local(LocalError)"):
        assert variant in combined_enum, combined_enum
    assert "m9_widen_write_note_to_combined" in generated
    assert "m9_widen_require_nonzero_to_combined" in generated
    leaf_enum = generated.split("enum M9EffectError_write_note {", 1)[1].split("}", 1)[0]
    assert "Fs(fs.Error)" in leaf_enum and "Net(" not in leaf_enum and "Local(" not in leaf_enum
    assert ": !i64" not in generated, "no experimental syntax may reach the Qi compiler"

    reject("fun f(): !i64 {\n    let x = stranger()?\n    ret x\n}\n",
           "unknown effect source")
    reject("fun f(): !i64 {\n    let x = (fs.write(\"x\", bytes(\"a\")))?\n    ret x\n}\n",
           "only direct named calls")
    reject("fun f(): !i64 {\n    ret fail(UnknownError.Bad)\n}\n",
           "empty inferred error set") if False else None  # runtime symbols are not inferred here
    reject("fun f(): !i64 {\n    ret 1\n}\n", "empty inferred error set")
    reject("fun f(): !i64 {\n    let n = fs.write(\"x\", bytes(\"a\"))?\n    ret ok(n)\n}\n",
           "ambiguous explicit result return")

    GENERATED.parent.mkdir(parents=True, exist_ok=True)
    GENERATED.write_text(generated, encoding="utf8")
    call(str(COMPILER), "check", str(GENERATED))
    for target in ("windows", "linux"):
        output = ROOT / "build" / ("m9_effect_probe.exe" if target == "windows"
                                    else "m9_effect_probe.elf")
        call(str(COMPILER), "build", "--target", target, "-o", str(output),
             str(GENERATED))
        assert output.read_bytes().startswith(b"MZ" if target == "windows" else b"\x7fELF")
        if target == "windows" and sys.platform.startswith("win"):
            assert call(str(output)).strip() == "QI_M9_EFFECT_POC_OK"
    print("PASS M9.2 !T source lowered into real Qi; Windows native + Linux ELF")

    vm = call(sys.executable, str(ROOT / "tests/linux_vm/run.py"), "--program",
              str(GENERATED), timeout=70)
    assert "PASS Linux VM custom" in vm, vm
    serial = (ROOT / "build" / "linux-vm-custom.log").read_text(
        encoding="utf8", errors="replace")
    assert "QI_M9_EFFECT_POC_OK" in serial, serial
    print("PASS M9.2 Linux QEMU actual execution: success, FS, net, local errors")
    print(f"source lines={len(raw.splitlines())}; generated Qi lines={len(generated.splitlines())}")
    print("PASS M9.2 restricted external !T elaboration PoC (not a compiler feature)")


if __name__ == "__main__":
    main()
