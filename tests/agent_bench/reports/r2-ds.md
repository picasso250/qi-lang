# Qi 零样本体验报告 — 多包原生 JSON 解析器 + 查询 CLI

- 语言版本：Qi M5.3（按 `AI_SPEC.md`）
- 编译器：`.\bin\qi.exe`（本目录，未读取任何目录外文件）
- 交付目录：`C:\Users\MECHREV\projects\qi-json-bench-r2-ds`
- 代码量：843 行（8 个 `.qi` 文件、2 个包、13 个 `test`、12 个 `pub fun`）
- **首次 `qi check` 通过率：第 1 轮 1 条报错，第 2 轮 `OK`**（一次性代码量 843 行，全部手写、无探针脚本）

---

## 一、交付物

| 文件 | 内容 |
| --- | --- |
| `json/json.qi` | `pub enum JsonValue`（Null/Bool/Int/Str/Arr/Obj，递归）、`pub enum ParseErr`（5 个变体，均带 `pos: i64`）、包内私有 `type Parser { src, pos, len }` 游标 |
| `json/lex.qi` | 字节分类与游标推进：`byte_is_ws`、`byte_is_digit`、`skip_ws`、`match_at`（全部私有） |
| `json/parse.qi` | `pub fun parse(input: str): result[JsonValue, ParseErr]` 及递归下降：`parse_value` / `parse_number` / `parse_string` / `parse_array` / `parse_object`（全部私有） |
| `json/emit.qi` | `pub fun (v: JsonValue) stringify(): str` + 私有 `quote_str` / `stringify_arr` / `stringify_obj` |
| `json/query.qi` | `pub fun (v: JsonValue) query(path: str): option[JsonValue]`，私有 `step` / `index_elem` |
| `json/api.qi` | `pub fun filter_arr(xs, pred)`（高阶+`ensures`）、`is_null`/`as_int`/`as_str`/`as_bool`/`as_arr`/`as_obj`、`pub fun (a) equals(b)` 深比较 |
| `json/err.qi` | `pub fun (e: ParseErr) describe(): str`，可打印字节渲染为 `'x'`，其余渲染为 `byte N` |
| `main.qi` | `import "json"`；`run(argv): i64` + `main(): void`，退出码 0/1 |
| `app_test.qi` | 13 个 `test`，含 5 类 `ParseErr` 精确分支断言 |

契约与高阶函数落点：`stringify` 上 `ensures result.len >= 1`；`filter_arr` 上 `ensures result.len <= xs.len`（测试中覆盖了等号边界：谓词恒真时两者相等）。

## 二、验收结果（全部通过）

| 命令 | 结果 |
| --- | --- |
| `qi check .` | `OK`，exit 0 |
| `qi test .` | `13 passed, 0 failed`，exit 0 |
| `qi fmt .` | 静默，exit 0（仅改动 `app_test.qi` 一个文件） |
| `qi fmt --check .` | `OK`，exit 0；格式化后再次 `check`/`test` 仍 `OK` / `13 passed` |
| `qi build -o qi-json.exe .` | 产出 31,744 字节 PE32+ |
| `qi build --target linux -o qi-json-linux .` | 产出 30,340 字节，`file` 判定 `ELF 64-bit LSB executable, x86-64, statically linked` |

CLI 实测（`sample.json` 为 4 层混合嵌套 + 数组/布尔/负数）：

```text
$ qi-json.exe sample.json users.1.name        -> "bob"            exit 0
$ qi-json.exe sample.json nested.0.1.1.1      -> {"deep":null}    exit 0
$ qi-json.exe sample.json users.9.name        -> error: path not found: users.9.name                    exit 1
$ qi-json.exe bad.json a                      -> error: invalid JSON in bad.json: unexpected character ']' at byte 22   exit 1
$ qi-json.exe nope.json a                     -> error: file not found: nope.json                        exit 1
$ qi-json.exe sample.json                     -> usage 两行                                            exit 1
$ qi-json.exe empty.json a                    -> error: invalid JSON in empty.json: unexpected end of input at byte 0   exit 1
$ qi-json.exe deep.json 0.0....0 (100 层)      -> 1               exit 0
```

---

## 三、第 1 问：从写完第一版到 `qi check` 输出 `OK` 跑了几轮？

**2 轮。**

**第 1 轮（失败，1 条诊断）** — 843 行、跨包引用、递归枚举、`?`、`match`、契约、闭包全部一次通过，只报了一处：

```text
error[E0311] app_test.qi:112:25: type 'option[json.JsonValue]' has no method 'stringify'
  112 |     assert(v.query("p").stringify() == "\"a/b\"", "solidus decoded")
  at: stringify
  expected: method of option[json.JsonValue], found: stringify
```

这是我的语义错误：`query` 返回 `option[JsonValue]`，我在 `option` 上直接调了 `JsonValue` 的接收者方法。列号 `112:25` 精确指在 `.stringify` 上。改成已有的 `t_show(v, "p")` 辅助函数（内部 `match` 解包）后：

**第 2 轮（成功）** — `OK`，exit 0。此后 `qi test .` 一次跑到 13 个用例，其中 12 个直接通过，1 个是我自己算错了字节偏移（见第 5 问），改测试期望值即可，不涉及编译器。

需要说明统计口径：上述 2 轮指「正文第一版 → `check` 通过」。之后的改动都是交付质量打磨（`print` 不带换行、错误信息把 `byte 93` 改成 `'}'`），每次改完 `check` 仍是一次通过，未产生新诊断。

## 四、第 2 问：`qi check` 报错是否足够自包含？

**够用，是这次体验里最扎实的一环。** 证据：

1. **五要素齐全**：`file:line:col` + 错误码 + 源码行 + `at:` 定位的声明/成员 + `expected`/`found` 类型。上面那条 E0311 里 `expected: method of option[json.JsonValue], found: stringify` 直接把「接收者类型错了」讲清楚了，不需要我反推。
2. **一次报全，不挤牙膏**：8 个文件、跨包、递归类型递归函数，第一轮只出 1 条，说明它对整包做的是完整检查而不是遇到第一个错就停。spec 说最多 15 条，实际没触发上限。
3. **没有让我反复猜的地方**：唯一需要「猜」的一次是我误判了 EOF 偏移语义（认为 `{"a":[1,2` 应该报 8，实际报 9 = 输入长度）。这属于我的预期错、而非提示错——`unexpected end of input at byte 9` 与我的 `ParseErr::UnexpectedEof { pos }` 实现完全自洽，反而是我写测试时该对齐自己的实现。

可以更好的两点（非阻塞）：

- **没有 `hint`**：比如 E0311 若能补一句「`option[T]` 需先 `match`/`?` 解包」，零样本首轮通过率还能再抬一点。spec 的 JSON 诊断字段里列了 `hint`，但这次几条诊断都没输出 hint 段。
- **诊断走 stdout 而非 stderr**：第一轮我 `2>&1 | head` 才看到错误，若按 Unix 习惯只看 stderr 会误判「静默通过」。这不影响正确性，但脚本化时要记得连 stdout 一起收。

## 五、第 3 问：`qi fmt` 的实际体验

- **没有改坏代码**：`fmt .` 之后 `fmt --check .` 立即 `OK`（幂等），`check .` 仍 `OK`，`test .` 仍 13 passed。`fmt` 只碰了 `app_test.qi`，另外 7 个文件我按 spec 的 canonical style 手写，`fmt` 判定无需改动——这点挺舒服，说明规范里的排版约定写得很可执行。
- **改了什么**：一是删掉我手误的 `t_miss(v, "") , ` 里逗号前的空格；二是把「作为调用实参的闭包」重排了缩进。
- **唯一不合理处**：闭包作为实参时被**二次缩进**。我写的是

  ```qi
      let kept = json.filter_arr(xs, fun(x: json.JsonValue): bool {
          ret match x.as_int() {
              some(n) => n >= floor
              none => false
          }
      })
  ```

  `fmt` 改成了函数体 12 空格、闭合 `})` 8 空格：

  ```qi
      let kept = json.filter_arr(xs, fun(x: json.JsonValue): bool {
              ret match x.as_int() {
                  some(n) => n >= floor
                  none => false
              }
          })
  ```

  缩进是自洽的（块体 = 花括号 +4），但外层语句只缩进 4，闭包又叠了 8，多行 lambda 看上去「悬空」，闭合 `}` 也没和开头的 `fun(` 对齐。**纯排版问题，token 未变，语义为零影响**，属于我希望它别动的地方（这种嵌套 lambda 我宁愿它保持我手写的 4/8）。

## 六、第 4 问：最顺手的设计 / 最卡手的地方

### 最顺手

1. **递归枚举 + `list`/`map` 载荷**：`Arr(list[JsonValue])`、`Obj(map[str, JsonValue])` 一行就把 JSON 树建模完，`match` 作表达式解构，`json` AST 类代码写起来几乎和 Rust/OCaml 一样自然。
2. **`?` 传播**：`let v = parse_value(p)?` 让 5 层递归下降里零 `match` 样板；错误类型不匹配还有 `E0406` 兜底，安全感很好。
3. **接收者方法 + 包内私有**：`pub fun (v: JsonValue) stringify()` 让 `xs[i].stringify()`（列表元素上直接点）成立，链式读起来很干净；内部 `Parser`/`parse_*`/`quote_str` 全部不加 `pub`，`check` 也不会误报「未使用」，包边界很清爽。
4. **可变结构体当游标**：`type Parser { src, pos, len }` 通过参数传进去、函数内 `p.pos = p.pos + 1` 原地推进 —— 这是递归下降最省事的心智模型，省掉了「返回 (值, 新位置)」的元组搬运（Qi 没有元组，换别的写法会很难看）。
5. **`parse_i64` 内建**：数字解析直接复用，还白送溢出检测，`9223372036854775808` 自动落进 `InvalidNumber`。

### 最卡手 / 最缺

1. **没有 `while`**：只能 `for true { ... }` + `continue`，更别扭的是**循环后面必须补一句永不执行的 `ret`** 才能满足 E0205（`parse_array`/`parse_object` 各补了一行）。读代码的人会觉得那行是死代码，但它确实是编译器的硬要求。
2. **没有「字节/字符」的直观写法**：库里全是 `34` / `92` / `123` / `125` 这种 ASCII 码，可读性差。`'a'`/`'\n'` 这类字符字面量 spec 里有，但 `'"'` 和 `'\\'` 写起来比数字更容易和字符串转义混淆，我最后选了数字 + 注释。理想情况应允许 `b'"'` 这类字节字面量。
3. **`option`/`result` 无便捷解包**：缺 `.unwrap_or(default)` 这类东西，导致 `let x = match opt { some(v) => v, none => ret none }` 这个模式我在 5 个文件里重复了十几次（`query`/`index_elem`/`stringify_obj`/`map_json_eq`/测试辅助里都是它）。这大概是本次手写量最大的「纯样板」来源。
4. **没有元组 / 没有 `(T, U)` 返回**：解析器要么走可变游标（我选的），要么就得为每个 `(值, 位置)` 定义一次性 struct；做词法层时这个缺口会立刻放大。
5. **`print` 不带换行**：作为 CLI 语言这是最出乎意料的一个。第一次跑出来是 `"bob"exit=0` 粘在一起，只能自己 `push(buf, 10)` + `str_new` 包一层 `say()`。建议要么给 `println`，要么在 spec 里把「`print` 不追加换行」写进 builtins 说明（现在只能从「循环里 `push(buf, 10)`」的例子反推）。
6. **`map` 只能 `keys()` 遍历，没有值迭代/排序**：`stringify` 的对象键序随哈希序，做「确定性输出」时只能接受（JSON 语义上合法，但对比快照测试就没法用字符串相等）。
7. **字符串处理偏薄**：无 `replace`、无按字符迭代成 `list[str]`、无 `char` 与 `i64` 的对称转换工具。`quote_str` 里为了吐一个原始字节，只能 `str_slice(s, i, i + 1)` 或建单元素 `list[u8]`。

## 七、第 5 问：编译器 Bug / 崩溃 / 疑似误报

**没有发现编译器 Bug，也没有崩溃。** 全程 `check` / `test` / `build` / `build --target linux` 行为与 `AI_SPEC.md` 描述一致，13 个用例、2 次构建（PE32+ 与静态 ELF64）全部可复现。

唯一一次「像是编译器的锅」最后证明是我的锅，如实记录：

```text
  RUN   error: unexpected end of input
ASSERTION FAILED (app_test.qi:188): unfinished object fails at byte 8
```

我断言 `{"a":[1,2`（长度 9）应报 `pos == 8`，实际是 9。`qi test` 的失败信息给到了 `file:line` + 我自己的断言文案，定位成本很低；把期望改成 9 即通过——`UnexpectedEof` 报「输入末尾」的位置在语义上更对。**这是测试期望错误，不是误报。**

顺带两个不算 Bug 但值得记录的行为：

- `qi check` 的失败诊断输出到 **stdout**（见第 2 问），管道/重定向时易误判为通过。
- `ensures` 是**运行期**检查（`filter_arr` 的 `result.len <= xs.len`、`stringify` 的 `result.len >= 1` 每次返回都实际求值），所以契约写错会表现为运行期 `exit 1` 而非编译错误——对测试友好度有影响，但符合 spec 描述。

## 八、结论

`AI_SPEC.md` 对 M5.3 子集的描述**足以支撑零样本写出 843 行、2 包、首轮仅 1 条诊断**的产物：递归枚举、`match` 表达式、`?`、接收者方法、包内私有边界、`result`/`option` 这些我需要的东西，spec 都给了可直接照抄的最小语法与语义。真正让我多花时间的是三处**语言级缺口**（无 `while` 的尾随 `ret`、`option` 解包样板、`print` 不换行），而不是 spec 写得含糊或编译器报错不准。

首轮 1 条诊断、次轮 `OK` 的表现，说明这套「spec 全文 + `qi check` 全量诊断」的组合对零样本编程是相当有效的反馈回路。
