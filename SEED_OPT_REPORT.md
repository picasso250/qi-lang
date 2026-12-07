# Qi 冷启动性能实验报告（bootstrap/seed.py）

分支：`experiment/wb-ds-seed-opt`（独立 worktree，未合并、未 push）
基线提交：`00f595a`
环境：Windows 10 Pro，Python 3.12.10；主机目标 windows，另交叉生成 linux 目标。
约束遵守：未改动 `src/`、`runtime/`、`std/`、`lib/`；仅用 Python 标准库；始终执行真实转译与真实编译；未使用旧二进制、缓存或跳过编译。

## 结论

Python seed 的冷启动中位数从 **31.44 s 降到 9.36 s（3.36×）**；完整 `build.py --cold`（含原生 Gen 1→Gen 2）从 **32.36 s 降到 10.28 s（3.15×）**。
最终 `python verify.py --cold` 通过：Gen 1 / Gen 2 / Gen 3 / 发布编译器四者 SHA256 完全一致。

转译本身仍约 **0.41 s**，几乎未变；收益全部来自让“Python 执行 Qi 编译器”这一阶段的模拟层变薄。优化后剩余约 8.5 s 是编译器本身（词法、语法、语义、汇编器）的真实 Python 执行时间。

## 基准与逐字节比对

所有计时均为同一 worktree、同一源码、同一参数，至少 3 次取中位数。产物与校验和保存在 `build/seed-opt-evidence/`（`build/` 已被 gitignore）。

Windows `python build.py --cold`：

| | seed 阶段中位数 | cold 总时间中位数 |
|---|---:|---:|
| 基线 | 31.443 s | 32.358 s |
| 优化后 | 9.360 s | 10.278 s |

Linux 目标（`--target linux` 单跑 seed）：

| | 中位数 |
|---|---:|
| 基线 | 31.294 s |
| 优化后 | 8.950 s |

逐字节结果（每次运行都核对）：

| 产物 | SHA256 |
|---|---|
| 基线 / 优化后 Windows Gen 1 | `a8a06c6be9b989eec25106b6b13cd8f1fb708db75e81c407d0f196a696af295e` |
| 基线 / 优化后 Linux Gen 1 | `4373a508d7180382d059c080b346f19d8ff0fec48b6da7d2e91064a19c643ddf` |

优化后的 `build/seed-translated.py` 与基线不同（生成代码形态变了），但两端 Gen 1 二进制均逐字节相同。最终验证：

```
$ python verify.py --cold
...
Python seed finished in 9.005s
OK: build\qi.exe; cold bootstrap, generations identical; 9.909s
VERIFIED: byte-identical fixed point; 1,001,472 bytes; 10.829s
```

## 改动内容（39→42 行增加，45 行删除，净 −3 行）

性能剖析（cProfile）显示热点不在转译，而在 seed 的运行时模拟层：`S.__new__`、`S.__getitem__`、`add`、`i64`、`L.__getitem__`、`.len/.data` 属性、`qclass.__init__` 合计占绝大部分调用。按实验顺序：

1. **字符串常量提升（34.2 s → 18.5 s）**
   转译结果里 3000 万次 `S(b'...')` 是在热路径上反复重建字符串对象。改为在模块顶部每种字面量只建一次 `_K<n>`，函数体直接引用。同时删除 `S.__new__`，所有内部构造点直接传 bytes。

2. **算术不再模拟 64 位回绕（18.5 s → 15.0 s）**
   不再生成 `i64(a+b)`、`add(a,b)`，直接生成 Python 运算符；`+` 对字符串/列表/Pointer 的语义仍由 `S.__add__` / `L.__add__` / `Pointer` 保持。除法与取模仍使用 `div`/`mod`（截断与符号语义不变）。
   正确性依据：Gen 1 必须与原生 Gen 2 逐字节相同；任何回绕差异都会让固定点检查失败。

3. **结构体构造改为具名参数（15.0 s → 13.65 s）**
   `qclass` 用一次 `exec` 生成 `def __init__(self, f1, f2, ...)`，把关键字绑定和字段数校验交给 CPython；去掉每次构造时的 `set(kw)` 比较与 `setattr` 循环。

4. **去掉 `S`/`L` 的 `__getitem__` 覆盖（13.65 s → 10.1 s）**
   字符串与列表的下标访问直接走 `bytes`/`list` 的 C 实现，不再经 Python 方法。编译器源码中不存在切片表达式（`[a..b]`），因此切片返回原生 bytes/list 不影响本工作负载。

5. **`.len` 读取改写为 `len()`（10.1 s → 9.12 s）**
   编译器源码的所有结构体都没有名为 `len` 的字段，故读取可安全改写。149 处 `x.len = n`（均为列表截断/扩容）改写为 `q_setlen(x, n)`；`S`/`L`/`M` 的 `len` 属性随之删除，`S` 也不再需要 `__init__`。

6. **小项（9.12 s → 8.9 s）**
   `u8(n)` 去掉多余的 `int()`；判断统一用 `type(x) is ...`；`str_new` 直接返回已有的 `S`。

## 否决或回退的实验

- **`S.data` 改成实例属性**（`self.data = self`）：形成引用环，GC 负担使总时间反而升到 10.8 s，回退为 `property`。
- **`__getattr__` 懒缓存 `data`**：同样引入引用环，10.1 s，回退。
- **`/`、`%` 直接生成 `//`、`%`**：只快约 0.2 s，但会把“向零截断”变成“向下取整”，负数为被除数时语义不同；收益不足以承担风险，回退。
- **彻底删除 `.data` 属性**：`ExeImage` 和 `LintKey` 都有真实字段 `data`，转译器没有类型信息，无法区分 `s.data`（恒等）与 `struct.data`（字段），保留属性。
- **内联 `push`/`extend`/`u8`**：剖析显示调用次数虽多，实际耗时很小，不值得增加转译器复杂度。

## 语义边界与风险

- Python 整数无界；seed 不再显式做 64 位回绕。当前编译器源码的所有中间值都不溢出，`gen1 == gen2` 逐字节检查会在未来源码需要回绕时立即失败，而不是静默产出错误编译器。
- `.len` 改写依赖“结构体无 len 字段”；`.len +=` 之类复合赋值不支持，会以生成的 Python 语法错误显式失败。
- 切片不再包装成 `S`/`L`；当前编译器源码不使用切片语法。若未来引入，需恢复 `__getitem__` 包装。
- 本机没有可用的 Linux 运行环境（WSL 无发行版）。Linux 目标未在本机执行固定点，但其 Gen 1 与基线逐字节相同，即产物未发生变化。

## 复现

```bash
# 注意：源文件顺序必须与 build.py 的 STAGE2_SOURCES 一致
python verify.py --cold
python bootstrap/seed.py --target linux --std-root std -o /tmp/qi.elf \
  src/qi.qi src/diag.qi src/fmt.qi src/lexer.qi src/decimal.qi src/parser.qi \
  src/sema_types.qi src/sema_builtins.qi src/sema_expr.qi src/sema.qi src/mono.qi \
  src/codegen_core.qi src/codegen_expr.qi src/codegen.qi src/dce.qi src/lint.qi \
  src/common.qi src/asm.qi src/pe.qi src/elf.qi
```

证据目录：`build/seed-opt-evidence/`（基线/优化后 Gen 1、基线/优化后转译结果、`SHA256SUMS.txt`、`timings.txt`、cProfile 数据、`verify-cold.log`）。
