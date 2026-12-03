"""Focused static assertions complementing network runtime integration tests.

Actual WinSock and Linux system calls are also exercised by the native and
QEMU tests. These checks protect ABI details not deterministically observable
on every Windows build (especially shadow-space spills and high return bits).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def routine(asm: str, name: str) -> str:
    match = re.search(rf"(?m)^_{re.escape(name)}:\s*\n([\s\S]*?)(?=^_[a-zA-Z_][a-zA-Z_0-9]*:|\Z)", asm)
    if not match:
        raise AssertionError(f"Missing assembly routine: _{name}")
    return match.group(1)


def check() -> None:
    win = (ROOT / "runtime/windows_net.asm").read_text(encoding="utf-8")
    linux = (ROOT / "runtime/linux_net.asm").read_text(encoding="utf-8")

    port = routine(win, "net_tcp_local_port")
    frame = re.search(r"sub rsp,\s*(\d+)", port)
    sockaddr = re.search(r"lea rdx,\s*\[rbp-(\d+)\]", port)
    assert frame and sockaddr, "cannot locate Win64 stack frame and sockaddr"
    # 32-byte shadow area starts at rsp. sockaddr_in is 16 bytes.
    shadow_lo = -int(frame.group(1))
    shadow_hi = shadow_lo + 31
    addr_lo = -int(sockaddr.group(1))
    addr_hi = addr_lo + 15
    assert shadow_hi < addr_lo or addr_hi < shadow_lo, (
        f"Win64 shadow-space overlap: shadow [{shadow_lo},{shadow_hi}], sockaddr [{addr_lo},{addr_hi}]"
    )

    accept = routine(linux, "net_tcp_accept")
    assert re.search(r"push rsi\b", accept) and re.search(r"pop rsi\b", accept)
    assert accept.find("push rsi") < accept.find("xor esi") < accept.find("pop rsi"), (
        "Linux accept must preserve callee-saved RSI"
    )

    # Normalize all int-sized WinSock returns before treating them as Qi i64.
    for symbol in ("recv", "send", "closesocket", "WSAGetLastError"):
        assert re.search(rf"call {symbol}\s*\n\s*mov eax, eax\b", win), (
            f"WinSock {symbol} result missing explicit upper-half normalization"
        )
    init = routine(win, "net_wsa_init")
    assert re.search(r"_net_wsa_err:\s*\n\s*mov eax, eax", win), "WSAStartup error not normalized"
    print("PASS M8 ABI static contracts: Win64 shadow space, 32-bit returns, Linux RSI preserved")


if __name__ == "__main__":
    check()
