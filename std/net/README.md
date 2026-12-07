# Qi std/net: synchronous IPv4 TCP

`std/net` is shipped with Qi. Import it by its standard-library path.
A user program can import it using a relative package path. For example, from
`tests/m8/net_client.qi`:

```qi
import "std/net"

fun main(): void {
    let stream = net.connect("127.0.0.1", 8080) ?? panic("connect failed")
    let payload = bytes("hello")
    match stream.write_all(payload[..]) {
        ok(_) => {}
        err(e) => panic(e.message())
    }
    let buffer = list_fill(512, u8(0))
    let n = stream.read(buffer) ?? panic("read failed")
    println(itoa(n)) # n == 0 means EOF
    match stream.close() {
        ok(_) => {}
        err(e) => panic(e.message())
    }
}
```

API:

- `net.parse_ipv4(s): !i64`: strict dotted decimal IPv4,
  four 1–3 digit octets, no sign, whitespace or leading zeros (except `0`).
- `net.listen(ip, port): !net.TcpListener`, port 0 requests
  an ephemeral port; `listener.local_port()`, `listener.accept()`.
- `net.connect(ip, port): !net.TcpStream`.
- `stream.read(buffer: list[u8]): !i64` receives **up to**
  `buffer.len` bytes, returning 0 for EOF. Empty receive buffers are rejected.
- `stream.write_some(data: view[u8]): !i64` may return fewer
  bytes than requested; `stream.write_all(data: view[u8])` loops to completion
  or returns an error (including zero-progress send). A `list[u8]` or `str`
  becomes a view with `view(data)`.
- `stream.close()` and `listener.close()` return `!void`.
  A successful `close()` sets the receiver's handle to `-1`; further operations
  on **that same receiver** return `net.Error.Closed`. This does **not** provide
  exclusive ownership: copied or manually duplicated `TcpStream` / `TcpListener`
  handles can still refer to the same OS socket, so do not close aliases twice.
  There is no destructor or automatic resource closing.
- `net.Error` distinguishes InvalidAddr, InvalidPort, InvalidBuffer, Closed,
  Refused, Reset (including Linux EPIPE / Windows WSAECONNABORTED), AddrInUse,
  TimedOut, WouldBlock, ZeroProgress, and unrecognized `Os(code)`;
  `.message(): str` formats a diagnostic. On sockets explicitly switched
  to nonblocking mode, Linux `EAGAIN`/`EWOULDBLOCK` (`-11`) and Windows
  `WSAEWOULDBLOCK` (`-10035`) become `net.Error.WouldBlock`, not `Os(code)`.
  `std/net` does not switch sockets to nonblocking mode itself.

The internal `__net_tcp_*` compiler intrinsics are **unstable implementation
plumbing**, not recommended application APIs. They are included and linked on
the target OS only if their calls are emitted into the program. This compiler
currently emits all functions of an imported package, even unreachable ones,
so importing `std/net` may bring in WinSock even if only `parse_ipv4` is used.
Programs that never import/call networking do not acquire WinSock imports.
Linux uses zero-libc raw syscalls and MSG_NOSIGNAL for writes; Windows uses
lazy WSAStartup + ws2_32.dll. Linux TCP listen/connect sockets use
SOCK_CLOEXEC and accepted sockets use accept4(SOCK_CLOEXEC), so these
descriptors do not leak across a child execve. This has been verified by
a native Linux QEMU test, including checks from inside the executed child.
There is no automatic WSACleanup; handles are explicitly closed and the
system unloads Winsock on process exit.

Non-goals: DNS, TLS, IPv6, UDP, async IO, timeouts, socket ownership tracking,
thread-safety, and HTTP in the TCP layer (the separate pure-Qi `lib/http`
package now implements a small HTTP/1.1 GET/HEAD close-after-response server). Network operations block until the OS completes or
errors. Multi-process tests are externally bounded by a host-side timeout.
Raw error codes are negative and OS-specific; even categorized errors may
need platform-specific handling for less-common failures.

Reproduce both OS builds and Windows native two-process 64 KiB echo:

```shell
python tests/m8/run.py
```

Run independent Linux ELF server/client from initramfs QEMU via the standard
suite, including SIGPIPE/MSG_NOSIGNAL and error-negative tests:

```shell
python test.py --linux-vm
```
