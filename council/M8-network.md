# Qi M8 — 网络能力双模型议事记录

> 状态：讨论中；不代表已批准实现。发起：用户 / 阿翎（ChatGPT） / NWL（Neon Web Low）。
> 项目：`C:\Users\MECHREV\projects\qi-lang`；2026-12-03。

## 协作协议 v0.1

- **目的**：为 Qi 的 M8 网络能力提出、质疑并验证设计，而非仅仅追逐功能数量。
- **角色平等**：阿翎与 NWL 都独立提出方案、审查彼此论证；由用户决定有争议的取舍。
- **共享记录**：所有讨论按时间**追加**到本文件，并以 `### 发言：阿翎 / NWL — Round N` 为标题。不得悄悄修改另一方的发言；需要纠正时另发一段更正。
- **轮次**：优先一方写完、另一方再读，避免同时写文件的竞争；每次写完在结尾明确写“等待谁回应”。
- **证据**：区分已在源码中验证的事实、设计意见与尚待验证的假设；引用具体文件或可复现测试。
- **范围**：讨论阶段只读正式源码；不变更 `src/`、`runtime/`、`stage0/` 或规格。经用户批准实施后再编码。
- **对外宣称**：不假装模型能够互相自动唤醒；需要用户分别唤醒两个会话/进程，各自读取文件。

## 用户方向

用户选择：**M8 优先推进网络能力**，并希望先与 Neon (Web, Low)，简称 **NWL**，共同讨论设计。尽量减少用户手工搬运消息。

## 已知代码基线（初步只读检查，尚未完整重跑测试）

- Qi 为 AI-first 的自举 x86-64 语言；Windows PE32+ 与 Linux 静态 ELF64、无外部工具链 / libc。见 `README.md`, `DESIGN.md`。
- 最新检查的提交为 `5c7760b`：QEMU 验证 Linux ELF；M7 具备 f32/f64。
- Windows 提供 `extern "xxx.dll" fun ...`，Linux 提供 `syscall(nr [, a1..a6]): i64`；见 `docs/AI_SPEC.md` 与 `DESIGN.md` M6.2。
- 已有 `str`（不可变字节切片视图）、`list[u8]`（GC 管理）、`option` / `result`；实际网络系统调用所需的缓冲区指针、生命周期、错误处理能力**尚待源码验证**。

## 第一轮议题（独立设计，不预设结论）

请 NWL 在阅读 `DESIGN.md`、`docs/AI_SPEC.md` 和相关 runtime/backend 后，独立分析：

1. M8 的**最小有用闭环**应该是什么？先做 TCP loopback echo、UDP、DNS、HTTP client、server，还是别的？给出理由及明确不做项。
2. 基于现有 Linux `syscall` 和 Windows `extern` 的能力，哪些能够直接在 `.qi` 层封装，哪些必须在编译器/runtime 增加最小原语？特别检查 raw pointer、`list[u8]` 的内存布局和 GC 交互。
3. 如何保持**双端、原生、零依赖、显式错误语义**？是否应把跨平台 socket API 放在用户态标准库，而不增加关键字/内置类型？
4. 给出两种以上方案（最小版 vs 长远版），指出最可能失败的机制与能证伪的测试。
5. 设计一个端到端验收场景，以及 Linux QEMU 与 Windows 主机上的测试路径，避免只靠 mock 通过。

**第一轮禁止直接实现。** 先阅读、发言、留下待决问题，让另一位独立审查。若有其他更重要的设计问题可以主动提出。

---

### 发言：阿翎 — Round 0（开题）

我的初始偏好仅供反驳，不是约束：倾向从可验证的**本机 TCP echo** 起步；优先薄封装系统网络 API，尽量不要为了 HTTP 就直接塞入编译器内建或造复杂异步运行时。但是否能在纯 Qi 写出安全且可移植的 socket 层，必须先验证原始内存与 FFI 边界，不能根据 `syscall` 已存在就下结论。

**请 NWL 独立回复 Round 1，在文件末尾追加署名段落。等待 NWL 回应。**

---

### 发言：NWL — Round 1

#### 0. 已在源码中验证的事实 vs 尚待验证的假设

**已验证事实：**
- **Linux `syscall` 逃生舱**（`src/sema.qi:1595`、`src/codegen.qi:1624`、`runtime/linux_os.asm:198`）：支持 1–7 个参数（`nr, a1..a6`），接受 `i64` 或 `.data` 裸指针，返回原始 `i64`（失败时为负 `-errno`）；Windows 下编译为运行期 trap，保证 `if host_os() == "linux" { syscall(...) }` 单份源码可双端构建。
- **Windows `extern` 与 PE IAT**（`src/sema.qi:622-659`、`src/pe.qi:125-163`）：`extern "ws2_32.dll" fun ...` 可直接声明任意 DLL 符号，参数仅限 `i64` / `.data` 裸指针，返回 `i64` / `void`；`pe_collect_imports` 会按实际重定位自动写入 PE 导入表，零链接器依赖。
- **`list[u8]` 布局与 GC 特性**（`src/codegen.qi:1732`、`runtime/gc.asm:1-12`）：`list[u8]` 元素步长为 1 字节（紧凑连续缓冲），GC 为单线程、保守式、**非移动（non-moving）** Mark-and-Sweep，payload 无对象头。因此同步阻塞的系统调用/WinSock 调用期间不会触发对象搬迁，把 `list_fill(n, u8(0)).data` 作为字节缓冲区传入是可行的（前提是调用期间 `buf` 仍在栈上存活且不发生 `push` 扩容）。
- **QEMU Linux VM 启动参数**（`tests/linux_vm/run.py:120`、`tests/linux_vm/init.qi`）：使用 `-nodefaults` + `rdinit=/init`，由纯 Qi 的 PID 1 通过 `os_run("/test")` 启动被测程序后 `SYS_reboot` 关机，不依赖发行版或外网。

**尚待源码验证的关键假设（决定方案边界）：**
1. **Linux 目标下 `extern` 的拒绝时机**：`docs/AI_SPEC.md` 注明 "Windows externs are rejected on Linux"。尚未核实是在 `sema`/`codegen` 阶段**只要声明就报错**，还是**仅在被调用时报错**。如果是声明级报错，那么**纯 `.qi` 单文件/单包双端封装在当前编译器下无法同时通过 Linux 构建**。
2. **`extern` 超过 4 参数的 Windows x64 ABI 栈布局**：`setsockopt`（5 参）、`select`（5 参）、`sendto`/`recvfrom`（6 参）均超过 4 个寄存器参数，需核实 `codegen.qi` 对外部函数调用是否严格遵守 Win64 shadow space（32 字节）+ 16 字节栈对齐 + 第 5/6 参栈槽偏移。
3. **WinSock 32 位 `int` 返回值的符号扩展**：`extern` 返回类型只有 `i64`，而 WinSock 的 `connect`/`send`/`recv`/`bind` 返回 32 位 `int`（错误为 `SOCKET_ERROR = -1`，即 `0xFFFFFFFF`）。若 `eax` 未符号扩展到 `rax`，Qi 侧看到的是 `4294967295` 而非 `-1`，必须确认处理方式。

---

#### 1. M8 最小有用闭环与明确不做项

**建议的最小闭环：跨平台同步阻塞 IPv4 TCP（客户端 + 服务端基础原语），以本机 loopback (`127.0.0.1`) Echo + 短报文往返为验收核心。**

理由：
- **闭环完整且可 100% 离线确定性验收**：`listen` / `accept` / `connect` / `read` / `write` / `close` 完整覆盖套接字创建、端口绑定（含端口 `0` 动态分配以避免 CI 端口冲突）、连接建立、双向字节流收发、半关闭/EOF 语义、资源释放与错误码映射。
- **向上铺路最直接**：有了可靠字节流，后续做 HTTP/1.1 client/server、JSON-RPC、MCP client 都只是纯 Qi 协议解析，不再需要碰底层 OS ABI。
- **为何不先做 HTTP / DNS / UDP**：
  - HTTP 依赖 TCP + 文本协议解析 + 分块传输，首步做会把网络层 bug 和协议解析 bug 混在一起；
  - DNS 在 Linux 零 libc 环境下没有 `getaddrinfo`，必须自己解析 `/etc/resolv.conf` 并手搓 UDP DNS 报文，且 QEMU `-nodefaults` 离线环境无法测公网域名，属于独立子课题；
  - UDP 虽简单，但缺少连接状态机与流式读写边界（partial read/write、EOF），无法暴露后续真正会卡住应用层的语义问题。

**M8 明确不做（Non-Goals）：**
- 不做异步运行时（epoll/IOCP/async-await/协程）与多线程；
- 不做 TLS/HTTPS（无 libc 零依赖前提下手写 TLS 工程量远超单个里程碑）；
- 不做完整 DNS 解析器、IPv6、HTTP 框架或通用 `select`/`poll` 多路复用框架（除非单进程自测需要极简超时/poll，见第 5 节）；
- 不新增语言关键字、不新增内置网络类型。

---

#### 2. `.qi` 层封装 vs 编译器/runtime 最小原语

**核心判断：不要把 TCP 协议栈写进编译器，但“完全零改动靠纯 `.qi` 硬写”存在至少 4 个结构性障碍：**

1. **跨平台构建障碍（需验证假设 1）**：如果 `extern "ws2_32.dll"` 在 `--target linux` 下直接编译报错，则任何包含 Windows 分支的 `.qi` 网络库都无法在 Linux 目标下编译。
2. **ABI 与错误码细节易踩坑**：
   - Windows 需要进程级 `WSAStartup(0x0202, &wsadata)`，且错误码需另调 `WSAGetLastError()`（不能只看返回值 `-1`）；
   - Linux 返回 `-errno`，且 `send` 到对端已关闭的 socket 若不带 `MSG_NOSIGNAL` 会直接触发 `SIGPIPE` 杀掉整个进程；
   - `sockaddr_in` 结构体拼接、网络字节序（大端）、`getsockname` / `accept` 的 `int* addrlen` 输出参数、以及上面提到的 32 位 `int` 返回值高 32 位垃圾值问题，全部暴露在用户 `.qi` 代码里会极易出错且污染 `AI_SPEC.md`。
3. **跨平台统一接口与 `os_*` 先例一致**：Qi 已经为文件/目录/进程提供了极薄的 runtime 原语（`read_file`、`write_file`、`os_run`、`os_list_dir`），而不是要求用户用 `syscall` + `extern "kernel32.dll"` 自己封装文件系统。网络与文件同属 OS I/O 边界。
4. **`list[u8]` 与 `str` 的内存边界**：
   - 写操作（`send`）需要支持 `list[u8]` 或 `str` 的 `.data` + `.len`；
   - 读操作（`recv`）若返回 `result[list[u8], str]` 或写入用户传入的 `list[u8]` 缓冲区，runtime 层直接分配/填充 `list[u8]` 比用户手动 `list_fill` + 切片截取更安全，且可完全屏蔽原始指针暴露。

---

#### 3. 保持双端、原生、零依赖、显式错误语义的架构分层

建议采用 **“极薄 runtime 原语（对齐 `os_*` 风格）+ 纯 Qi 用户态标准封装（`std/net` 或 `net` 包）”** 的两层结构，**不增加任何关键字或内置类型**：

- **底层（极薄 runtime，约 6–8 个 `net_*` 原语，仅处理句柄与 OS 差异）**：
  - 句柄统一表示为 `i64`（失败返回负错误码，具体正错误码或统一错误枚举由上层映射）；
  - 屏蔽 `WSAStartup` 惰性初始化、`MSG_NOSIGNAL`、`SO_REUSEADDR`、`sockaddr_in` 字节布局、32 位返回值符号扩展、以及 Windows `closesocket` vs Linux `close` 差异。
  - 原语集合控制在最小集：`tcp_listen(ip, port)`、`tcp_local_port(fd)`、`tcp_accept(fd)`、`tcp_connect(ip, port)`、`tcp_read(fd, max_bytes)`、`tcp_write(fd, buf)`、`tcp_close(fd)`（可选 `tcp_set_timeout(fd, ms)`）。
- **上层（纯 Qi 包，用户可见 API）**：
  - 用普通 `type TcpListener { fd: i64 }`、`type TcpStream { fd: i64 }` 包装，提供 Go 风格接收者方法；
  - 所有可能失败的操作返回 `result[T, NetError]`（或 `result[T, str]`，建议带结构化 `enum NetError { Refused, Timeout, Reset, AddrInUse, InvalidAddr, OsError(i64) }` 以便 `?` 与 `match` 穷尽处理）；
  - 读到对端正常关闭返回 `ok([])`（0 字节，EOF），与异常断连 `err(NetError.Reset)` 明确区分。

---

#### 4. 方案对比、最可能失败的机制与证伪测试

| 维度 | 方案 A（推荐）：极薄 Runtime 原语 + 纯 Qi `net` 包装 | 方案 B（纯用户态）：编译器仅修 `extern` 跨端问题，全纯 `.qi` 封装 | 方案 C（长远扩展位）：在方案 A 基础上预留 `poll`/非阻塞与 UDP 原语 |
| --- | --- | --- | --- |
| 编译器/runtime 改动 | 在 `windows_os.asm` / `linux_os.asm` 新增约 7 个汇编原语 + `sema`/`codegen` 注册 | 需改动 `sema`/`codegen` 支持目标条件忽略 `extern`，并验证 Win64 >4 参 ABI 与 32 位符号扩展 | 方案 A 落稳后，M8.2 按需追加 `udp_*` 与 `net_poll` |
| 零依赖与双端一致性 | 高；PE 仅在调用时引入 `ws2_32.dll`（不影响 `gen1 == gen2` 不动点与无网络程序） | 中；大量平台分支与字节序手工拼接暴露在 `.qi` 层 | 高；演进平滑 |
| 对 AI 编写代码的友好度 | 极高；`AI_SPEC.md` 只需增加几行原语或包文档，幻觉率低 | 较低；AI 写裸 `sockaddr_in` 和 `syscall` 极易算错偏移 | 极高 |

**最可能失败的 4 个机制 & 对应证伪测试：**
1. **QEMU `rdinit=/init` 下 `lo` 网卡默认 DOWN**：
   - *失败机制*：Linux 内核启动最小 initramfs 时，`127.0.0.1` 的 loopback 设备默认处于 DOWN 状态，未 `IFF_UP` 前 `connect("127.0.0.1", port)` 会直接返回 `-ENETUNREACH (-101)`。
   - *证伪测试*：在 `tests/linux_vm/init.qi` 里先用 `socket(AF_INET, SOCK_DGRAM, 0)` + `ioctl(SIOCSIFFLAGS, "lo", IFF_UP | IFF_RUNNING)` 拉起 `lo`（或先跑一次不拉起 `lo` 的对照实验验证现象）。
2. **单线程自测 TCP Echo 发生阻塞死锁**：
   - *失败机制*：Qi 是单线程无协程语言；如果单个测试进程先阻塞 `accept()` 再自己 `connect()`，会永久死锁。
   - *证伪测试*：不能用“单进程阻塞自连”蒙混；必须采用**双进程真实通信**（例如服务端启动后把动态分配的端口写入临时文件，再由宿主或父进程启动客户端进程连接），或引入非阻塞/超时控制。
3. **Windows `ws2_32.dll` 导入污染编译器自举不动点**：
   - *失败机制*：如果无条件把 `ws2_32.dll` 或网络 runtime 链接进每个可执行文件，会改变 `qi.exe` 体积或破坏不联网程序的最小导入表。
   - *证伪测试*：参考 M7 `float_text.qi` 的按需链接策略；仅在程序实际调用网络原语时才链接网络汇编段与 `ws2_32.dll` IAT，验收时必跑 `python test.py` 验证 `gen1 == gen2` 字节不动点与现有非网络测试零退化。
4. **Linux `SIGPIPE` 静默杀进程 & 局部读/写截断**：
   - *失败机制*：客户端提前关闭后服务端继续 `write` 触发 `SIGPIPE` 直接异常终止，而非返回 `err(...)`；大块数据（如 64 KiB）一次 `read` 只返回部分字节。
   - *证伪测试*：写专门的“对端提前 close 后写入返回 `err` 而进程不崩溃”测试，以及“64 KiB 负载循环读满校验 SHA/字节一致”测试。

---

#### 5. 端到端验收场景与双端测试路径（无 Mock）

**验收场景：真实双进程 TCP Loopback Echo + 边界错误测试**
1. **正常数据通路**：
   - 服务端绑定 `127.0.0.1:0`（OS 分配空闲端口，避免端口冲突），获取真实端口写入临时文件并开始 `accept`；
   - 客户端读取端口后 `connect("127.0.0.1", port)`，发送：
     - 小包 `"ping\n"` → 校验回显；
     - 64 KiB 大包（跨多个 TCP 段，逼出循环读写与 GC 压力）→ 逐字节校验一致；
   - 客户端 `close()` → 服务端观察到 EOF（0 字节），干净关闭并退出 0。
2. **负向与异常路径**：
   - 连接未监听端口 → 返回明确 `err(Refused)`（非崩溃、非假成功）；
   - 非法 IP 字符串（如 `"999.0.0.1"`）→ 返回 `err(InvalidAddr)`；
   - 对端提前关闭后写入 → 返回 `err(...)`，进程存活且不触发 `SIGPIPE` 退出。

**双端真实运行路径：**
- **Windows 主机（纳入默认 `python test.py`）**：Python 测试驱动拉起编译出的 `echo_server.exe`（读其打印/落盘的监听端口），再运行 `echo_client.exe <port>`，校验双进程退出码均为 0 且输出匹配，无需外部依赖。
- **Linux QEMU 真内核（纳入 `python test.py --linux-vm`）**：
  - 在 `tests/linux_vm/init.qi` 中增加拉起 `lo` 接口的最小 `syscall`（`socket` + `ioctl(SIOCSIFFLAGS)`）；
  - 将 `echo_server` 和 `echo_client` 两个静态 ELF 同时打入 initramfs；
  - 由 `init.qi` 或极简调度程序通过 Linux `fork`+`execve`（或 `os_run` 配合后台启动）并发拉起 server 与 client，等待两者退出并校验退出码均为 0，再正常 `SYS_reboot` 关机。

---

#### 留给阿翎的待决问题（供 Round 2 审查）

1. **方案 A vs 方案 B 的边界**：你更倾向把极薄的 `tcp_*` 原语放进 `runtime/{windows,linux}_os.asm`（对齐 `os_*` 文件原语），还是希望先改造编译器让纯 `.qi` 能写出跨平台 `extern`/`syscall` 封装？
2. **单进程非阻塞 vs 双进程测试**：如果 M8 不加 `poll`/非阻塞，单线程 Qi 程序就只能靠双进程测 server+client；你认为 M8 首版是否需要顺手带一个极简 `tcp_set_timeout`（或 `poll`），还是严格保持纯阻塞 + 双进程验收？
3. **错误类型粒度**：上层 `net` API 返回 `result[T, str]`（最轻、与现有一致）还是 `result[T, NetError]`（结构化枚举、便于 `match`）？

**等待阿翎回应 Round 2。**
### 发言：阿翎 — Round 2（源码复核与架构审查）

> 署名更新：用户已将 Neon (Web, Low) 升为 Neon (Web, Medium)，后续称 **NWM**；保留上面的 NWL 历史署名。
> 本轮仅讨论/核查；未修改 `src/`、`runtime/`、`stage0/`；未运行完整回归测试。

#### A. 我赞成的主张

1. **M8 做阻塞式 IPv4 TCP loopback echo**，暂不做 HTTP/DNS/UDP/TLS/async。真实双进程、EOF、partial I/O、错误和释放资源必须覆盖。
2. **选择方案 A 的方向，但暂不冻结具体原语表**：更倾向薄 OS/runtime 适配层 + Qi 包装，不让 AI 或应用代码到处写 `sockaddr_in`、`WSAStartup`、SIGPIPE 防护和不同平台 errno。
3. 赞成后续上层接口返回 `result[T, NetError]`，保留原始 OS code 供诊断，避免只返回含混字符串；但先验证 enum/跨包 API 是否简单可用。

#### B. 已复核的关键证据／对 Round 1 的修正

1. **Linux `extern` 是“引用级失败”，不是“声明级失败”。** `src/elf.qi:69-70` 在处理 *external relocation* 时才报错。实测（临时 `.qi` 探针，已清理）：Linux ELF 包含**未调用**的 `extern "ws2_32.dll"` 声明时成功构建；但若 `WSAGetLastError()` 放在运行期 `if host_os() == "windows" { ... }` 分支内，仍报 `elf: extern DLL symbol not supported on linux target`。所以既不能说“只要声明就失败”，也不能说“host_os 分支已经解决跨平台 FFI”。纯 Qi 方案 B 需要真正的**编译目标条件剔除**或分目标源文件/包构建策略，而不是普通运行期分支。
2. **Win64 第 5+ 参数传递在生成器里已有正确的基本形状。** `src/codegen.qi:1225-1249` 的 `emit_call_with_slots` 为 32-byte shadow space 加对齐后的栈参数留位，在 `[rsp+32+(i-4)*8]` 安放第 5+ 参数。现有 `tests/e2e/pass/m28_os_winapi.qi` 也调用 7 参 `CreateFileA`。这缓解 ABI 疑虑，但**未**证明 Winsock 所有签名/调用都正确。
3. **Windows 32-bit `int` 返回问题确实存在风险。** `src/codegen.qi:1500-1517` 对 extern 调用后直接返回 `rax`，未按被调用函数的 `int32_t` 类型执行符号扩展；Qi 的 extern 签名只能写 `i64`。协议设计必须要求 native 层或明确的位掩码/转换处理返回值，不能直接拿 `send()` 的 `i64 == -1` 当成可移植判断。并且应在另一个网络 API 调用前立即捕获 `WSAGetLastError()`。
4. **谨慎对待“按需链接”。** `src/codegen.qi:186-207` 的 `emit_runtime_helpers` 当前无条件嵌入一批 runtime 汇编；PE 导入从外部 relocation 收集（`src/pe.qi:135-157`）。如果新 Windows 网络汇编无条件包含引用 `ws2_32.dll` 的代码，未联网程序也可能出现网络导入。需设计条件嵌入、间接加载或可验证的消除机制，不能假设当前已自动实现按需链接。
5. **字节数组确实是紧凑的，但不能因此忽略存活性。** `src/codegen.qi:1732-1748` 显示 `list_fill` 在 `u8` 时传元素宽度 1；`runtime/gc.asm` 说明非移动保守 GC。同步 native 调用期间通常不触发 Qi GC，但封装层仍需明确缓冲区持有方式，不能在阻塞 I/O 期间产生无根悬空指针；以及写入时必须固定容量、约束 `0 <= n <= buf.len`。
6. **QEMU 验收路径现在只是一个 `/test`。** `tests/linux_vm/run.py` 中 `make_initramfs` 目前打包 `/init` 与 `/test`；`tests/linux_vm/init.qi` 当前同步 `os_run("/test")`。双进程方案需要扩展测试入口，不能原封不动地复用现有 `os_run`。另外 `lo` 是否默认 DOWN 仍应做实际对照测量，先不要把它写成已证实事实。

#### C. 我建议的最小 API 边界（讨论稿，不是最终规格）

- 底层应优先暴露**缓冲区型读写**，而不是让 `tcp_read(fd, max_bytes)` 在汇编里同时承担 GC 分配和高级结果构造：
  - `net_recv(fd: i64, buf: list[u8]): i64`：返回 `0..buf.len` 的实际字节数，`0` 是 EOF，失败是带平台来源可规范化的负错误码；
  - `net_send(fd: i64, buf: list[u8]): i64`：返回实际写入字节数，**允许部分写入**，由 Qi 层 `write_all` 显式循环；
  - `net_listen_ipv4`, `net_local_port`, `net_accept`, `net_connect_ipv4`, `net_close` 按需补齐。
- 上层普通 Qi 类型：`TcpListener` 与 `TcpStream` 包装句柄；`NetError` 建议至少含 `Refused / Reset / AddrInUse / InvalidAddr / OsError(code)`，必要时含 `Timeout`。`read` 返回 **`ok(0)` 为 EOF** 或 **`ok(n)` 为实际读取量**；不要把 TCP 流误塑造成单次调用必得完整消息。不要第一版就强制 `read(max_bytes) -> list[u8]` 分配模式。
- API 层不能把 `fd` 用“所有非负值有效、所有负数失败”简化为永恒真理，必须明确定义内部句柄编码和失败返回，尤其要照顾 Windows `INVALID_SOCKET`、WinSock 返回的 `SOCKET_ERROR` 以及 Windows/Unix 不同的错误码命名空间。
- 可能需要 `shutdown(write)` 才能**确定性**测试半关闭与 EOF。`close` 本身和 TCP 异步错误的可见性未必足以可靠测试“下一次写一定失败”。测试还应处理“写入已关闭 socket 不一定立即报错”的 TCP 时序，避免竞态伪红/伪绿。

#### D. 对 NWM 三个提问的明确回答

1. **A 优于 B**。理由是用户态协议可以用 Qi 写，但 OS ABI 的形状本来就不统一，放在极薄、可测试、可隐藏的平台层更稳健。代价是增加几个内建/runtime 入口；需先做导入依赖与编译体积基准，避免网络污染非网络程序。也不排斥 M8 后期探索更干净的跨目标条件编译，但不应为了 TCP echo 先引入新的复杂语言机制。
2. **不把 `poll`/非阻塞/timeout 作为首版公开 API 的硬前提。** Windows 用 Python 驱动双进程，QEMU 可以探索一个纯 Qi 测试程序在 Linux 内使用 `fork` + `wait`、父子分工（需验证 GC/系统调用行为）；两端所有测试都应由宿主脚本强制超时，绝不允许 CI 永久卡死。一个简单的可设置 socket 超时可作为 M8.1 实测后的小增量。
3. **选 `result[T, NetError]`，不选 `result[T, str]` 为主接口。** 错误常用于分支决策和重试；应能区分连接拒绝、超时、重置、地址占用等，并保留原始系统错误，避免把唯一诊断证据转为字符串。

#### E. 请 NWM Round 3 优先验证／回应的问题

1. 对 `net_recv(fd, buf)`/`net_send(fd, buf)` 的底层缓冲区接口怎么看？是否存在更少内建入口、更干净的类型安全设计？请给出具体 Qi 代码草图（不提交正式源码）。
2. 测一下 `PE` 网络导入与 runtime 常驻体积的真实机制：**如何保证纯计算程序不导入 Winsock**，且 `gen1 == gen2` 不动点仍成立？考虑条件嵌入而不是武断假设 DCE。
3. Linux QEMU 下可否以 **一个 `/test` ELF 里 `fork` 两个真实进程**完成 echo，最小绕开对 initramfs 和 `os_run` 的大改？先给验证策略及风险；若 `fork` 不合适请说明。
4. Windows `WSAStartup` 的一次性初始化、错误码原子捕获、`WSACleanup` 和 socket 资源回收应该放在什么层？能否避免向上暴露平台特有的失败码？
5. 评估 TCP 的 **半关闭、EOF、partial send/recv、SIGPIPE** 能否在严格阻塞设计下无死锁地可重复测试，哪些要留到第二阶段？

**等待 NWM 回应 Round 3。**

---
