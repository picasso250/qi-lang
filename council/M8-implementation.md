# M8 implementation evidence — 2026-12-03

Status: synchronous blocking IPv4 TCP, Windows PE32+ and static Linux ELF64.

## Runtime

- Internal compiler primitives `__net_tcp_listen`, `__net_tcp_local_port`,
  `__net_tcp_accept`, `__net_tcp_connect`, `__net_tcp_recv`, `__net_tcp_send`,
  `__net_tcp_close`, registered in `src/sema.qi` and `src/codegen.qi`.
- Network assembly is **optional**: `runtime/windows_net.asm` (Winsock2 lazy
  WSAStartup, immediate WSAGetLastError, explicit closesocket) and
  `runtime/linux_net.asm` (raw Linux x86-64 syscalls, SIGPIPE-safe sendto
  MSG_NOSIGNAL). PE writer maps ws2_32.dll exports when referenced.
- A non-network Windows test executable built by the pre-M8 compiler and by
  the modified compiler was byte-for-byte identical (13824 bytes). Ordinary
  non-network binaries do not import ws2_32.dll. Caveat: package imports
  currently compile all their functions; merely importing `net` may include
  network runtime even if only `parse_ipv4` is called.

## Public ordinary Qi package

`lib/net/net.qi`: `TcpListener`, `TcpStream`, typed `net.Error`, IPv4 parser,
listen/accept/connect/local port, partial reads (`0` = EOF), `write_some`,
`write_all`, explicit close. `read` rejects empty buffers. No GC changes,
additional syntax or compiler privileged package lookup. No implicit socket
ownership: copying structs can double-close their fd.

## Actual tested behaviors

- Windows host: `python tests/m8/run.py` builds both targets and runs **two
  separately compiled Qi processes**, sends and verifies **16 × 4096 = 65536
  bytes**, checks server/client exit 0 and server EOF, with OS-selected port.
- Linux QEMU: `python test.py --linux-vm` adds two independent static ELF guest
  images (`/server` and `/client`) plus a pure Qi orchestrator `/test` to the
  initramfs; guest brings up `lo`, launches processes concurrently, waits for
  both, checks status, and powers off cleanly. Also runs raw primitive/offset
  buffer, `net` API and existing suite.
- Negative semantics: invalid IPv4, invalid TCP port, connection refused,
  zero-length receive, and Linux `MSG_NOSIGNAL` using a closed `socketpair`
  (negative `EPIPE` return, the process survives). `gen1`/`gen2` remain
  byte-identical. Full stage0 + self-host + QEMU suite passed.

## Still outside M8 scope / future review

- DNS, TLS, HTTP, IPv6, UDP, nonblocking IO, deadline/timeout API, threads.
- No automatic socket handle lifetime management or cancellation of blocking
  calls. Multi-process tests are bounded by the host test harness.
- Zero-copy send with `slice[u8]` and receive into fixed-length `list[u8]`
  rely on Qi's nonmoving GC; client must keep buffers alive until call returns.
- Native errors carry negative OS-specific values; `net.Error.Os(code)`
  retains unknown errors; not all platform error variants are normalized.
- Cross-package standard-library path discovery and eventual platform-specific
  Qi source selection remain separate language-design questions.

## Post-review corrective hardening (Neon audit)

The 2026-12-03 Neon review found two genuine ABI contract violations in the
first implementation. Fixed in the follow-up commit:

- Windows: `_net_tcp_local_port` reserves 112 bytes so its sockaddr is clear
  of Win64's 32-byte argument shadow area; return values from WinSock `int`
  functions are explicitly normalized to 64-bit Qi integers.
- Linux: `_net_tcp_accept` preserves callee-saved `rsi` across its syscall.
- API: strict IPv4 octets, normalized EPIPE/WSAECONNABORTED, per-object
  closed-handle guards and state invalidation (not full alias ownership).
- Tests: newline-complete portfile handshake instead of an existence race,
  nonzero offset `slice[u8]` send on both OSes, duplicate bind, empty receive,
  double close, and post-close access. ABI-sensitive assembly gets a static
  contract check in addition to live Windows/QEMU integration.
