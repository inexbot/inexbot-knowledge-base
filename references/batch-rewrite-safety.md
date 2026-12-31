# 批量改写脚本的安全性：断言 + 顺序（2026-12-08 实测）

> 📌 **姊妹 KB 同源**：本文件与姊妹 skill 的
> `inexbot-open-knowledge-base/references/batch-rewrite-safety.md` **内容同步**（改一份要同步另一份）。
> ⚠️ **别只信这句声明** —— 用 `scripts/check_shared_file_sync.py` 实测 sha12：
> 12-23 发现姊妹副本**整段缺了规则 11b**（两边早已漂移，而声明一直写在头上没人核）。
> ⇒ **改这份文件后必跑那个脚本**（收尾时），它会打印两份的 sha12 + 字符数差异。
>
> 本文件是 SKILL.md **§0.20 / §0.22** 的展开版 —— 那两节是速查，本文件是完整方法。

## 适用场景

**批量改写一个文件**（压缩 SKILL.md、合并表格行、重写快照行、批量替换配置…），
你打算写一个脚本来做，而不是手打 N 次 `patch`。

**这类操作的风险是「安静地写坏」**：
`patch` 失败会报错，但脚本写盘成功却内容错了 ⇒ **无任何报错** ⇒ 下游全部检查可能仍绿
（§陷阱 51「静默吞字段」、§0.21「索引行被静默删除」都是这一类）。

## 三条硬规则

### 规则 1：每个替换目标必须断言「**恰好**匹配一行」

**不是**「至少匹配一行」——**多匹配就是 bug，必须 abort**。

```python
def find_line(prefix):
    hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit("ABORT: expected exactly 1 line starting with %r, got %d"
                         % (prefix, len(hits)))
    return hits[0]
```

**2026-12-08 实测**：压缩 SKILL.md 时，断言首次运行即 ABORT：

```
ABORT: expected exactly 1 line starting with
       '| **`references/crawl-state-2026-10-31.md`**', got 2
```

**根因**：合并后的新行 `10-31 … 12-06` 本身也以 `10-31` 开头 ⇒
「先替换后删除」让匹配器看到**两行**同前缀 ⇒ 歧义。

⭐ **关键价值：assertion 在写盘前 abort ⇒ 文件未被写坏。**
实测 `git status` 显示只有新增的快照文件，`SKILL.md` 字节未变。

### 规则 2：**删除必须排在替换之前**

上面的 bug 的直接修法：**先删后替**。

```python
# ✅ 正确顺序
delete("| **`references/crawl-state-2026-11-03.md`**")
delete("| **`references/crawl-state-2026-10-31.md`** … **`crawl-state-2026-11-02.md`**")
replace("| **`references/crawl-state-2026-12-01.md`**", NEW_964)
replace("| **`references/crawl-state-2026-12-06.md`** + **`references/crawl-state-2026-12-07.md`** |", NEW_963)
```

⚠️ **为什么**：替换会**引入新行**，而新行可能与**待删除行的前缀相同**
⇒ 先替换后删除 ⇒ 匹配器歧义 ⇒ 脚本崩或改错行。

> 💡 **通则**：**任何「引入新行」的改写，都要假设新行会污染后续匹配。**
> 最稳的做法是**先算出所有目标行的索引（基于原始 lines）**，再一次性重排，
> 而不是边改边找。

### 规则 2b：**按行号区间替换时，必须「降序应用」**（2026-12-09 实测）

规则 2 讲的是**前缀歧义**（新行与待删行撞前缀）。本条讲的是**另一种失效**：
**行号位移** —— 替换一个区块会**推移它后面所有行的行号**。

**现场（2026-12-09）**：压缩 SKILL.md 时，一次改 3 个**行号区间**
（§0.20 = 700–727、§0.21 = 729–767、§0.22 = 805–828）。
第一版脚本**按升序**应用区间替换：

```python
# ❌ 错误：升序应用行号区间
for start, end, new in BLOCKS:            # BLOCKS 按行号升序
    lines[start - 1:end] = new.split("\n")  # 替换前面的区块 ⇒ 后面所有行号 +Δ
```

⇒ 第一段替换后，**原 729–767 已经不是 §0.21 了**（行号已整体后移）
⇒ 第二段把 §0.19 的一小段当成了 §0.21 ⇒ **改错位置**。

**✅ 修法（二选一）**：

```python
# 方案 A：降序应用（行号区间替换）
for start, end, new in sorted(BLOCKS, key=lambda b: -b[0]):
    lines[start - 1:end] = new.split("\n")

# 方案 B：先算索引，再一次性重排（规则 2 末尾推荐的那种）
spans = [(find_span(a, b), new) for a, b, new in BLOCKS]   # 全部基于原始 lines
out = rebuild(spans)                                       # 一次性拼
```

⚠️ **方案 A 只在「所有区块区间互不重叠且按行号有序」时成立**；
区间有重叠或顺序不定 ⇒ 用方案 B。

> 💡 **通则**：**「匹配唯一性」断言保护的是「匹配」，但「行号位移」破坏的是「定位」** ——
> 两者需要**不同的护栏**。规则 1/2/3 全部防不住本条：
> 每一次替换都**恰好匹配了一行**（规则 1 通过）、没有前缀歧义（规则 2 通过）、
> 写盘前断言也全过（规则 3 通过）—— **而文件已经改错了位置**。
> ⇒ **新护栏：替换前把「每个区块的首行原文」打印出来人工核对一遍**
> （或断言首行内容 == 期望的内容），**否则「断言全绿」不等于「改对了地方」**。
>
> ⭐ **本条与 §0.22（12-08 的「先删后替」）同源**：**都是「脚本自己的 bug」**，
> **都只能靠「写盘前自证」拦住** —— 事后靠 git diff 未必一眼看得出改错了哪一段。

### 规则 3：写盘前断言「没丢东西」+「没弄坏」

**至少这四类断言**（缺一类就会漏一类故障）：

| # | 断言 | 抓什么 | 缺了会怎样 |
|---|---|---|---|
| ① | **非目标类引用名一个都没丢**（`references/xxx.md` 集合差集） | 压缩时误删了别的 reference | 悬空链接，读者点进去 404 |
| ② | **每个表格行仍以 `\|` 开头且以 `\|` 结尾** | 压行时漏掉结尾 `\|` | 整张表渲染塌掉 |
| ③ | **frontmatter 完整**（`name`/`description`/`version`/`last_verified`） | 压掉了 frontmatter 行 | skill 认不出 / 拒载 |
| ④ | **每个目标实体仍有索引行**（快照覆盖） | 区间端点跳过某个文件 | 表层检查全绿但索引表缺入口 |

**实测输出**（2026-12-08）：

```
before chars : 95768
after  chars : 94638  (saved 1130)
margin now   : 5362
snapshots    : 39 on disk / 39 covered
refs lost (snapshot names only, still covered by ranges): 2
WRITTEN OK
```

⚠️ **断言失败 ⇒ abort 且不写文件**（`raise SystemExit` 要在 `write_text` **之前**）。

### 规则 4/5/6：**写盘本身**也必须内建断言 —— 否则一次编码失败能毁掉整个文件（2026-12-12 实测）

规则 1/2/3 全部是**内容**维度的断言：引用名、表格形态、frontmatter、覆盖。
**但「这份文本能不能被写出去」是第四类维度** —— 本轮实测漏掉它 ⇒ **SKILL.md 被写成 0 字节**。

**现场（2026-12-12）**：压缩 SKILL.md 的脚本写盘时报

```
UnicodeEncodeError: 'utf-8' codec can't encode characters in position 19460-19461: surrogates not allowed
```

**而 `SKILL.md` 已被截断为 0 字节**（`git diff --stat` 显示 `2181 -`）。

**两个独立根因**：

1. **星象配对被写成两个孤立代理项**（而不是星号字符）——
   Python 源码里的 `\ud83d\udccc` 解析后是**两个独立 surrogate**（`U+D83D` / `U+DCCC`），
   **不是** U+1F4CC。两者在 Python 内部不等价：
   正确的 U+1F4CC 会归一为 UTF-8，而**孤立代理项在 UTF-8 中不存在** ⇒ `UnicodeEncodeError`。
   ⚠️ 同源风险：工具链/编辑器在传递文本时可能把星象字符**拆成两个 `\uXXXX` 逃离序列**。
2. **`Path.write_text()` 是「先截断、后编码」** ——

   ```python
   def write_text(self, data, ...):
       with self.open(mode='w', ...) as f:   # <- 打开即截断为 0
           return f.write(data)             # <- 编码异常在这里才抛出
   ```

   ⇒ **编码异常抛出时，文件已经是 0 字节。**

**✅ 三条修法**：

```python
# 规则 4：写盘前修复代理项（孤立对 -> 真字符）
def fix_surrogates(s):
    res, i, n = [], 0, len(s)
    while i < n:
        o = ord(s[i])
        if 0xD800 <= o <= 0xDBFF and i + 1 < n:
            o2 = ord(s[i + 1])
            if 0xDC00 <= o2 <= 0xDFFF:
                res.append(chr(0x10000 + ((o - 0xD800) << 10) + (o2 - 0xDC00)))
                i += 2
                continue
        res.append(s[i]); i += 1
    return "".join(res)

# 规则 5：自证可编码 —— 异常要在写盘之前抛出
out = fix_surrogates(out)
try:
    out.encode("utf-8")
except UnicodeEncodeError as e:
    raise SystemExit("ABORT: output not encodable (would truncate the file): %s" % e)

# 规则 6：原子写入
tmp = TARGET.with_suffix(TARGET.suffix + ".tmp")
tmp.write_text(out, encoding="utf-8")
os.replace(tmp, TARGET)      # 成功则原子替换；失败则原文件完整
```

### 规则 0：**动手之前先备份**（本轮实测的救命稻草）

```bash
cp SKILL.md /tmp/SKILL.md.bak-$(date +%Y%m%d-%H%M)
```

⇒ **恢复所需的是「备份或 git」，不是「重跑压缩脚本」** ——
重跑会**再遇上一次同一个错**（脚本本身的错没被修掉）。
本轮用 `git checkout -- SKILL.md` 一步恢复，`sha256sum` 与备份完全一致。

⚠️ **无备份时的兜底**：只要文件在 git 里，`git checkout -- <file>` 就能回到 HEAD 版本
⇒ **压缩前确认工作树里没有别的未入库改动**（否则 `git checkout` 会把它们一起丢掉！）。

### ⭐ 断言清单现在是**两类五项**

| 类别 | 断言 | 挡住什么 |
|---|---|---|
| **内容类 ①** | 非目标引用名一个都没丢 | 悬空链接（**注意：允许姊妹库交叉引用**） |
| **内容类 ②** | 每个表格行仍以 `\|` 开头且以 `\|` 结尾 | 整张表渲染塌掉 |
| **内容类 ③** | frontmatter 完整 | skill 认不出 / 拒载 |
| **内容类 ④** | 每个目标实体仍有索引行（快照覆盖） | 表层检查全绿但索引表缺入口 |
| **可写类 ⑤** | `out.encode("utf-8")` 通过 + 原子写入 | **文件被写成 0 字节** |

⚠️ **断言 ① 的姊妹库例外**（2026-12-12 实测踩到）：
`references/upstream-url-form-drift.md` **不在本库**，但**存在于姊妹库** ⇒ 合法引用（§0.15 坑①）。
断言若不区分，会**恒定红灯**（§陷阱 47）：

```python
SISTER = Path("/home/ecs-user/.hermes/skills/productivity/inexbot-open-knowledge-base")
for r in lost:
    if "crawl-state-" in r:
        continue
    if not (REPO / r).exists() and not (SISTER / r).exists():
        lost_non_target.add(r)      # 两边都没有 => 才是真丢失
```

⚠️ **断言自己也会写错**（本轮同轮实测）：「小节标题丢失」断言的字面量写成 `「第 0.9 步`，
而实际头部是 `**第 0.9 步` ⇒ 断言恒红。
⇒ **看到 abort 先看 `git diff --stat`**：文件没被动过 ⇒ 是**断言**错了，不是文档坏了。

### 规则 8：**「追加一条」写成「重写整个文件」—— 第 6 类损坏**（2026-12-16 实测）

规则 1–7 都在**写盘前**拦「写坏」。本条讲的是**写盘成功、但内容被大面积删掉**。

**现场（2026-12-15）**：一个只想**追加一条陷阱**的脚本，
把 `references/shared-proxy-service-pitfalls.md` **整个重写**成
「文件头 + 新增的那一条 + 一个被截断的旧标题」：

```
git diff --stat  ->  40 insertions(+), 3,471 deletions(-)
3,538 行 / 60 陷阱   ->   107 行 / 3 陷阱
```

⇒ 陷阱 2–60 的**全部正文**消失，**跨 KB 的共享知识**一次性丢失。

**为什么所有守卫都漏掉它**（这是**第 6 类损坏**，与前 5 类并列）：

| 守卫 | 结果 | 为什么 |
|---|---|---|
| `check_skill_md_integrity.py`（四问） | ✅ 全绿 | 校验 3 查的是**快照文件数**（被删的是共享文档）；校验 4 查「引用了但不存在」—— 文件**还在**，只是内容被掏空 |
| `check_snapshot_index_coverage.py`（五问） | ✅ 全绿 | 快照索引行一个都没少 |
| `check_duplicate_blocks.py` | ✅ 全绿 | **重复 ≠ 缺失** —— 内容少了，不是重复了 |
| `check_shared_pitfalls_structure.py` | ✅ 全绿 | 只剩 3 个**完整** section ⇒ 结构自洽 |

⇒ **前 5 类损坏（缺失 / 重复 / 表格畸形 / 悬空引用 / 不可编码）全部查不出这一类。**

**✅ 判据：看 diff 的「规模」，不要只看「脏不脏」**

```bash
git diff --stat -- references/     # 删除行数 ≫ 预期 ⇒ 立刻人工看 diff
```

⚠️ **`git status --short` 只能告诉你「脏了」，不能告诉你「坏成什么样」** ——
12-15 那轮工作树里就带着 3,471 行删除，**整整泄漏了一天**没人发现。
⇒ **判据从「工作树是否干净」升级为「diff 的规模是否合理」**。

**⭐ 已固化为守卫脚本**（不要再靠人工看 diff）：

```bash
/usr/bin/python3 scripts/check_mass_deletion.py          # exit 0 = 无可疑删除规模
/usr/bin/python3 scripts/test_check_mass_deletion.py     # REGRESSION_OK（五样本）
```

判据 = **diff 规模**（删除行数 ≥ 200 且删除占比 ≥ 10%）＋ **单位量收缩**
（`## 陷阱 N` 计数 / 行数 vs HEAD）—— **不是**「文件变小」这种模糊判据
（否则正常压缩会恒红）。

**✅ 修复套路（已验证有效）**：

1. `git checkout -- <file>` 从 HEAD 恢复（**恢复靠备份/git，不靠重跑脚本**）
2. ⭐ **先把损坏版本备份到 `/tmp`** ——
   **里面的新内容往往正是那一轮想保存的知识**
   （本轮据此捞回了「陷阱 62」——只 `git checkout` 会连它一起丢掉）
3. 用**带断言的脚本**重做那次追加（规则 1–7 全套）
4. **原子写入** ⇒ 断言在写盘前 abort ⇒ 文件未被写坏

> 💡 **通则**：**「恢复」与「捞回新内容」是两件事。**
> `git checkout` 只做前者；后者必须先 `cp` 到 `/tmp`。
> ⇒ **顺序永远是：先备份损坏版本 → 再 `git checkout` 恢复 → 再带断言重做。**

### 规则 7：**断言要断言「整行」，不要断言「子串」**（2026-12-14 实测，第 N 次复发）

上面那个断言写错是**字面量写错**。本轮踩到的是**形态错误**：
断言用了**子串计数**，而该子串在文档里**合法地出现了两次**。

**现场（2026-12-14）**：压缩 SKILL.md 后补空行，我写的是

```python
# ❌ 子串断言
assert out.count("§陷阱 17。") == 1
```

而该串在文件里出现 **2 次**：

1. 我刚插入的 `> 完整版见 references/shared-proxy-service-pitfalls.md §陷阱 17。`
2. **12-05 段里本来就有的合法引用** `references/shared-proxy-service-pitfalls.md §陷阱 17。`

⇒ `count == 1` 恒不成立 ⇒ **assert 在写盘前炸掉，文件未被写坏**
⇒ 改用**整行相等**匹配后通过。

> ⚠️ **为什么这会造成「恒红」**：子串断言假定「该串在文档里唯一」，
> 但**同一份 reference 可以在多个章节被合法引用** —— 这是文档的正常形态，不是损坏。
> ⇒ 断言一旦用子串计数，就会**恒定红灯**（§陷阱 47：告警疲劳 ⇒ 真故障被淹没）。

**✅ 正确形态：按「整行相等」计数**（并对每个目标断言恰好命中一行）：

```python
# ✅ 整行相等断言
TARGETS = [
    "> 📌 完整版见 `references/shared-proxy-service-pitfalls.md` §陷阱 5 + §陷阱 16。",
    "> 📌 完整版见 `references/shared-proxy-service-pitfalls.md` §陷阱 10。",
    "> 完整版见 `references/shared-proxy-service-pitfalls.md` §陷阱 17。",
]
for t in TARGETS:
    n = sum(1 for l in lines if l == t)          # ← 整行相等，不是子串
    assert n == 1, (t, n)

# 插入后再验一次（写入的是拼接后的字符串）
for t in TARGETS:
    assert out.split("\n").count(t) == 1, t
```

💡 **通则**：**断言的对象要和你要保护的对象同粒度。**
你要保护的是「那一行没被改动」⇒ 就断言**整行相等**；
用子串计数只是「顺便检查一下」，却会因合法的第二处引用而误报。

> 📌 **同源提醒**：§0.22 / 规则 1 说的「匹配唯一性」用的是
> `l.startswith(prefix)` —— 那已经是**行首前缀**匹配（不是全文子串），
> 比子串计数安全得多。**但它仍有一个盲区**：
> 若文档里**合法地有两行以同一 prefix 开头**，它同样会误报。
> ⇒ 此时应把 prefix 取得**更长**（长到能唯一标识那一行），而不是放松断言。

### 规则 9：**多行块的提取 —— 断言粒度要与「被保护对象」同粒度**（2026-12-18 实测，规则 1 / 7 的第 3 个变体）

规则 1 讲「每个替换目标必须断言**恰好匹配一行**」，
规则 7 讲「断言要断言**整行**，不要断言**子串**」。
**本轮实测到第 3 个变体**：这两条规则都是为**单行**目标写的 ——
**一旦目标是一个多行块（几十行的 Markdown 小节），规则 1 的判据会「恒定红灯」**。

**现场（2026-12-18）**：压缩 SKILL.md 的 §0.27 小节（约 50 行）。
第一版脚本照搬规则 1：

```python
# ❌ 规则 1 的判据用在多行块上
old_lines = [ln for ln in text.split("\n") if ln == OLD_MULTILINE_BLOCK]
if len(old_lines) != 1:
    raise SystemExit("ABORT: expected exactly 1 line matching the 0.27 block, got %d" % len(old_lines))
```

⇒ `OLD_MULTILINE_BLOCK` 是**几十行的字符串**，而 `lines` 里每行都是**单行** ⇒
`ln == OLD_MULTILINE_BLOCK` **永远为 False** ⇒ `old_lines` 恒为 `[]` ⇒
**首次运行即 ABORT（`got 0`）**。

✅ **修法：多行块用「整段子串恰好出现一次」判据**（不是子串计数 —— 见规则 7，
关键区别是**断言的是「这一整段」，不是「这一段里的某个词」）：

```python
# ✅ 多行块：整段唯一性
n_occ = text.count(OLD_MULTILINE_BLOCK)
if n_occ != 1:
    raise SystemExit("ABORT: expected exactly 1 occurrence of the 0.27 block, got %d" % n_occ)
```

⭐ **两者都不是「子串计数」那种误报**：规则 7 的坑是「断言的**子串**在文档里
**合法地**出现了两次（两次引用同一 reference）」；
本条断言的是**整段几十行**的文本 —— 文档里**不可能**合法地有两份完全相同的
50 行小节 ⇒ **不会恒红**。

#### 9b：⭐ **不要手打要替换的旧文本 —— 用「锚点提取」**

上面的 `OLD_MULTILINE_BLOCK` 是**手打**的几十行原文 ⇒ 极可能与文件里的实际内容
差一个空格 / 一个标点 ⇒ 断言恒红。

✅ **正确做法：按锚点从文件里「提取」旧块，而不是「复述」它**：

```python
def block(lines, start_anchor, end_anchor, after=0):
    """Extract a block by its first/last line anchors."""
    i = next((k for k in range(after, len(lines)) if start_anchor in lines[k]), None)
    if i is None:
        raise SystemExit("ABORT: start anchor not found: %r" % start_anchor)
    j = next((k for k in range(i, len(lines)) if end_anchor in lines[k]), None)
    if j is None:
        raise SystemExit("ABORT: end anchor not found: %r" % end_anchor)
    return i, j

i, j = block(lines, START_ANCHOR, END_ANCHOR)
old = "\n".join(lines[i:j + 1])       # ← 旧文本从磁盘取，不手打
assert old.count(START_ANCHOR) == 1 and old.count(END_ANCHOR) == 1
lines[i:j + 1] = NEW_BLOCK.split("\n")  # ← 只有「新文本」是手写的
```

⚠️ **锚点判据要用「子串包含」（`s in lines[k]`），不要用「整行相等」（`lines[k] == s`）** ——
**本轮实测踩到**：锚点字面量是从终端输出里复制的，**可能带尾随空格**
⇒ 整行相等判据恒不成立 ⇒ 第二次 abort（仍是写盘前 ⇒ 文件未坏）。
⇒ **锚点越短越稳**（用「段落的特征开头」而不是整行），但要**断言它在块内唯一**。

⚠️ **锚点必须「能唯一定位到目标块」** —— 若同一个锚点串在文件里出现多次
（例如每个 `###` 小节都有的相同小标题）⇒ `block()` 会取到**第一个**匹配 ⇒
改错位置 ⇒ **且规则 1/2/3/7 的断言全部通过**（它们只管「写盘前没坏」，
不管「改的是不是那一块」）。
⇒ **护栏：提取后打印 `old` 的首行 + 行数，人工/断言核对**：

```python
print("extracted L%d-L%d (%d chars) head=%r" % (i + 1, j + 1, len(old), old[:70]))
assert len(old) > 500, "extracted block suspiciously small -- wrong anchors?"
```

⭐ **通则（本轮的第三个变体，与规则 2b 同源）**：
**「匹配唯一性」保护「匹配」，「行号位移」破坏「定位」，「锚点歧义」破坏「提取」。**
三者都需要**各自的护栏**，而**每一类断言都只覆盖它自己那一种失效** ⇒
**断言清单要按「失效模式」列，而不是按「写盘前 / 写盘后」列。**

### 规则 10：**守卫脚本不能把「版本号 / 日期」硬钉** —— 否则它**只能过一次**（2026-12-19 实测）

规则 1–9 讲的是「**改写文档**」的脚本安全。本条讲的是**「检查文档」的脚本**——
它有一个**完全不同**的失效模式：**它自己会过期**。

**现场（2026-12-19）**：`scripts/check_curator_patch_20261218.py` 是 12-18 那轮
新建的守卫（用于「改 SKILL.md 之后的只读复核」），里面有两条断言：

```python
# ❌ 硬钉：把「这一刻的」版本号与日期写死
check("version: 2.73.0" in text, "version bumped to 2.73.0")
check("last_verified: 2026-12-18" in text, "last_verified == 2026-12-18")
```

⇒ 本轮（12-19）**正常地**把版本 bump 到 **2.74.0**、`last_verified` 改成 **2026-12-19**
⇒ **该守卫当场变红**：

```
[FAIL] version bumped to 2.73.0
[FAIL] last_verified == 2026-12-18
```

⇒ **这不是回归，是守卫过期了。** 而且它**永远不会再绿** ——
**下一轮只要再 bump 版本，它就又红一次** ⇒ **恒红守卫比恒绿更危险**
（告警疲劳 ⇒ 真故障被淹没，§陷阱 47）。

**✅ 修法：把「等值断言」改成「单调断言」** —— 断言**不变量**，不断言**某一天的快照**：

```python
# ✅ 单调断言：版本号只增不减，日期只查格式
BASE_VERSION = (2, 73, 0)

def _ver_tuple(t):
    m = re.search(r"version:\s*(\d+)\.(\d+)\.(\d+)", t)
    return tuple(int(x) for x in m.groups()) if m else None

_v = _ver_tuple(text)
_vstr = ".".join(str(x) for x in _v) if _v else "none"
check(_v is not None and _v >= BASE_VERSION,
      "version >= " + ".".join(str(x) for x in BASE_VERSION) + " (got " + _vstr + ")")
_lv = re.search(r"last_verified:\s*(\d{4}-\d{2}-\d{2})", text)
check(_lv is not None,
      "last_verified is a well-formed ISO date (got " + (_lv.group(1) if _lv else "none") + ")")
```

⇒ 守卫从「**只能过一次**」变成「**可长期复用**」。

⚠️ **写法坑（本轮连踩两次）**：`"version >= %d.%d.%d" % (BASE_VERSION + (_v or ()))`
会抛 `TypeError: not all arguments converted during string formatting` ——
**tuple 拼接进 `%` 格式化时要小心**。本轮改用**字符串拼接**（`".".join(...)`）才稳。

⚠️ **「改完守卫必须真跑一次」**（§0.17 同源）：本轮修这个守卫时**脚本自己崩了两次**
（上面那个 `TypeError`）⇒ **lint 只查语法、查不出 `TypeError`**。

**✅ 双样本验证（§0.17，两个方向都要跑）** —— 修完守卫后**立刻**造两个样本：

| 样本 | 期望 | 实测 |
|---|---|---|
| 完好（真实文件） | exit 0 | exit 0 ✅ |
| 损坏（版本回退到基线以下） | exit 1 | exit 1（`version >= 2.73.0 (got 2.72.0)`）✅ |
| 损坏（`last_verified` 格式坏） | exit 1 | exit 1 ✅ |
| 恢复 | exit 0 | exit 0 ✅ |

⭐ **通则（本条与规则 1–9 完全不同的一类失效）**：
> **「用来发现别人坏了」的脚本，本身也会「随时间过期」。**
> ⇒ 写这类守卫时，**断言要选不变量**（版本单调、格式合法、集合相等），
> **不要断言「某个具体字符串当前恰好是这样」**。
> ⇒ 判别口诀：**「这条断言在下一轮还能成立吗？」** 不能 ⇒ 它是定时炸弹。

> 📌 对应的共享陷阱编号：**陷阱 63**（`references/shared-proxy-service-pitfalls.md`）。

⭐ **2026-12-19 实测补充：共享 pitfalls 文件已顶到工具的 100,000 字符上限**
（实测 `skill_manage` 报 `content is 109,671 characters (limit: 100,000)`）
⇒ **新增陷阱条目时，那个文件已无法再用 `skill_manage` 写入**。
⇒ **本轮的处理**：陷阱 63 的完整内容**先落在 `references/batch-rewrite-safety.md` 规则 10**
（本文件，16k 字符，还有余量），
**共享文件那一侧留待下一轮用「先备份 → 分段写入 → 逐段校验」的方式补**
（共享文件在 git 里 ⇒ **恢复靠备份/git，不靠重跑脚本**，§0.27）。
⇒ **通则：共享文档接近上限时，新知识先落在「本库自己的 reference」里**，
等下一轮有精力时再合并进共享文件 —— **不要为了赶进度硬塞**（写不进去就写不进去，
硬塞会触发「截断成 0 字节」那类事故，§陷阱 60）。

⭐ **2026-12-20 实测补：共享文件已经「过不了 `skill_manage`」之后，追加内容的正确姿势**

12-20 那轮真正把陷阱 63 追加进共享文件时，走的是**带断言的脚本路径**（不是 `skill_manage`）。
可复用的断言清单（每条都是**写盘前**判据，abort 即文件未坏）：

| # | 断言 | 挡住什么 |
|---|---|---|
| ① | **目标陷阱号未存在** + 现有编号**连续** `1..N` | 重复编号 / 编号断裂 |
| ② | **新小节全文不在文件中** | 自我重复（重跑脚本 ⇒ 写两遍） |
| ③ | **现有正文行零丢失**（集合差集为空） | §0.20 内容类断言 |
| ④ | 追加后编号仍连续 `1..N+1` | §0.21 编号语义 |
| ⑤ | `out.encode("utf-8")` 自证 | §0.23 / §陷阱 60 可写类 |
| ⑥ | **追加量 ≥ 阈值**（如 500 字符） | 「静默没写进去」（脚本跑完但内容没变） |
| ⑦ | **原子写入**（`.tmp` → `os.replace()`） | 半写文件 |

⇒ **实测**：108,311 → 110,506 字符，62 → 63 陷阱，
`check_shared_pitfalls_structure.py` PASS（63 sections）、
`check_duplicate_blocks.py` exit 0、`check_mass_deletion.py` exit 0（+71/−0）。

⭐ **判据 ⑥ 是容易漏的一条**：前 ⑤ 条全过 **不代表内容真的写进去了** ——
若 `NEW_SECTION` 与文件末尾的既有内容重复，脚本可能「什么都没做」而所有断言仍绿。
⇒ **追加型改写必须有一条「体积确实增长了」的断言**。

### 规则 11：**「改写后哪些行变了」要用「精确配对」断言，不要用「计数阈值」或「前缀启发式」**（2026-12-20 实测）

规则 3 的断言清单里有「**没丢东西**」这一类。怎么做它，规则 3 **没有规定** ——
本轮实测到**两种都会误伤的写法**，以及唯一正确的写法。

**背景**：12-20 那轮改 SKILL.md（版本号 + 两条索引行），脚本要做「没丢东西」的断言。

**第 1 版：计数阈值**（`if len(lost_lines) > 3: abort`）⇒ **误伤**：

```
ABORT: 4 existing content lines lost
```

⇒ 实际有 **4 行**是**预期改动**（version 行 / last_verified 行 / 共享 pitfalls 索引行 /
快照索引行），而我把阈值写成了 3 ⇒ **断言 abort 了一个完全正确的改写**。
⚠️ **阈值是「猜」的** ⇒ 预期改动几行一变（多改一行 frontmatter、多改一条索引行），
阈值就得重数 ⇒ **断言本身变成维护负担，且迟早误伤**。

**第 2 版：前缀启发式**（「若新行与旧行共享前 60 字符，就算可解释」）⇒ **仍然误伤**：

```
ABORT: unexplained content loss: 'last_verified: 2026-12-19'
```

⇒ **版本号 / 日期这类「改值型」行根本不是前缀关系** ——
`last_verified: 2026-12-19` → `last_verified: 2026-12-20` 的公共前缀只有 `last_verified: 2026-12-1`，
再往后就被截断 ⇒ 前缀启发式**解释不了它**。
⚠️ 「前缀相同 ⇒ 可解释」这个直觉在**改值型行**上**根本站不住**。

**✅ 第 3 版：精确「旧行 → 新行」配对**（通过）：

```python
# 每一条「预期改动」都必须**同时**满足两件事：
#   ① 它确实从「改前集合」里消失了
#   ② 它的「新版本」确实出现在「改后文本」里
EXPECTED = {
    "version: 2.74.0": "version: 2.74.1",
    "last_verified: 2026-12-19": "last_verified: 2026-12-20",
    old_row: new_row,          # 索引行：从磁盘提取的 old → 手写/拼装的 new
    old_snap: new_snap,        # 快照行：同上
}

lost_lines = set(before_lines) - set(after_lines)
if lost_lines != set(EXPECTED):
    raise SystemExit("ABORT: changed-line set mismatch\n"
                     "  unexpected lost: %s\n"
                     "  expected but unchanged: %s"
                     % (sorted(lost_lines - set(EXPECTED)),
                        sorted(set(EXPECTED) - lost_lines)))
for old, new in EXPECTED.items():
    if new not in out:
        raise SystemExit("ABORT: expected replacement not present: %r" % new[:90])
```

⭐ **为什么这个写法对**：
- **集合相等**（`!=`）⇒ **多改一行也报错**（不只是「多了才报错」），
  ⇒ 漏改 / 改多 / 改错**三类**都能抓到；
- **「new 必须出现在 out 里」** ⇒ 每一条预期改动都**落地**了，不只是「旧的没了」；
- **不依赖任何计数阈值** ⇒ 新增一条 frontmatter 改动**不需要改断言**；
- **不依赖前缀/子串** ⇒ 改值型行（版本号、日期、计数器）**天然支持**。

⭐⭐ **通则（本条是最容易被自己违反的一条）**：
> **断言自己也会写错（规则 22 / §0.22、§0.26 已两次记录）——
> 而「断言写错」与「文档写坏」的外部症状完全一样（都是 abort）。**
> ⇒ **abort 之后的第一件事不是「改文档」，而是「看 `git diff --stat`」**：
> - `git diff --stat` **为空** ⇒ **文件根本没被碰过** ⇒ **是断言错了，不是文档坏了**
>   ⇒ 修断言（而不是放宽它）；
> - `git diff --stat` **有改动** ⇒ 才可能是文档真坏了 ⇒ 走 §0.27 的恢复流程。
>
> **本轮两次 abort 都在写盘前发生 ⇒ 文件未被写坏**（实测 `wc -m SKILL.md` 仍是 95,435、
> `version` 未变、无 `.tmp` 残留）—— 这正是「写盘之前自证没丢东西」的直接回报。

⚠️ **别用「把阈值调大」来止住误伤** —— 那是把断言退化成「什么都不查」，
等于回到 §陷阱 47「恒绿守卫」。**误伤的正确修法是「换更精确的判据」，不是「放松判据」。**

### 规则 11b：**「精确配对」断言必须用多重集（Counter）语义，并且要「双向」比对**（2026-12-21 实测）

规则 11 给的判据是「精确配对」，但**没说清楚用什么集合语义** ——
本轮实测**连错 5 次**，每一次都在写盘前 abort、每一次 `git diff --stat` 都是空的
⇒ **全部是断言自己的问题，文档全程无损**。

| # | abort 原因 | 真相 |
|---|---|---|
| 1 | 「dup header is not followed by the complete version」 | 🔴 **假设了固定行偏移**（+2），实际完整版在 +3 ⇒ 应**测量而非假设**（规则 9） |
| 2 | 「expected-to-be-removed lines still present (6)」 | 🔴 **手打了块首行**（漏了行尾 `**`）⇒ 锚点手打必错 ⇒ 改用**短片段子串匹配** |
| 3 | 同上（4 条） | 🔴 **集合差集语义**会**掩盖删除** —— 文档里出现多次的行（`> ```python`）差集算不出来 ⇒ 须用 **Counter 多重集** |
| 4 | 同上（6 条） | 🔴 **新块复用了旧块的前两行** ⇒ 它们**不是「被删除」** ⇒ 期望集合算错了 |
| 5 | 「unexpected content loss (7 lines): x7 `>`」 | 🔴 期望集**没有按多重集重算** ⇒ 改为**双向精确配对** |

✅ **最终判据（规则 11 的完整形态）**：

```python
from collections import Counter

old_block_c = Counter(l for l in old_block if l.strip())
new_block_c = Counter(l for l in NEW_BLOCK if l.strip())

expected_removed = (old_block_c - new_block_c) + Counter(deletions) + Counter([snap_old])
expected_added   = (new_block_c - old_block_c) + Counter([snap_new])

actual_removed = Counter(before_lines) - Counter(after_lines)
actual_added   = Counter(after_lines) - Counter(before_lines)

if actual_removed != expected_removed: abort("removed mismatch")
if actual_added   != expected_added:   abort("added mismatch")
```

⭐ **为什么必须是多重集**：
- `Counter` 差集只返回**「多出来的份数」** ⇒ 文档里出现 N 次的行，删掉 1 次**算得出来**，
  但用 `set` 差集时「同一行的其它副本还在」会被**整个抵消** ⇒ **假阳性**；
- 而 `Counter` 的**期望集**也必须按多重集算 —— 否则期望 1 份、实际有 2 份时判定逻辑会错位。

⭐ **为什么必须「双向」**：
- 只查 removed ⇒ 「新行没写进去」抓不到（内容被删干净了，removed 对得上）；
- 只查 added ⇒ 「旧行没删掉」抓不到；
- **两侧都相等** ⇒ 多改 / 漏改 / 改错**三类**都抓得到。

⚠️ **「期望集」与「实际集」的构造必须对称** —— 这是本轮最隐蔽的一个坑：
**新块复用旧块的前两行**（标题行要保持稳定）⇒ 那两行**根本没被删除**，
把它们列进「预期删除」就永远对不上。

⭐⭐ **本轮最值钱的一条**（§0.30 / 陷阱 64 的真实复现）：
> **abort 之后的第一件事不是「改文档」，而是「看 `git diff --stat`」。**
> 本轮连救 5 次 —— 前 4 次我都在怀疑「文档是不是被我改坏了」，
> 实际上 **`git diff --stat` 一直是空的**：文件根本没被碰过。
> ⇒ **看到 abort 先量 diff，再决定修谁。**

### 规则 11c：**块替换的期望集合要用「净增量（net delta）」，不要手工构造对称期望集**（2026-12-23 实测）

规则 11b 给的判据是「Counter 多重集 + 双向比对」——**方向是对的**，
但它的**期望集要手工构造**，而手工构造正是 12-21 **连错 5 次**的根因。
本轮实测到**一种彻底消除该手工步骤的写法**。

**核心洞察**：**「块内幸存行」在原始 removed / added 两侧同时出现**
（新块复用了旧块的标题行等）⇒ 两侧差集**天然不对称** ⇒ 手工构造期望集时
必然要判断「这一行到底算不算被删除」⇒ **判断错一次就假报警一次**。

**✅ 正确做法：直接算「净增量」，期望集由同一份 delta 派生 ⇒ 天然对称。**

```python
from collections import Counter

delta = Counter()

def apply_delta(old_block, new_block):
    """记录一次块替换的净增量（幸存行净增量为 0，自动抵消）。"""
    for ln in old_block:
        delta[ln] -= 1
    for ln in new_block:
        delta[ln] += 1

# 每次替换（单行替换 = 长度 1 的块）都调用一次
apply_delta([old_line], [new_line])
apply_delta(lines[s:e], NEW_BLOCK)

# 期望集从 delta 派生 —— 不再需要手工构造
exp_pos = Counter({k: v for k, v in delta.items() if v > 0})
exp_neg = Counter({k: -v for k, v in delta.items() if v < 0})

# 实际集同样从 Counter 差集得到（差集本身已是「净」语义）
before_c, after_c = Counter(before_lines), Counter(after_lines)
if (after_c - before_c) != exp_pos:
    abort("added-side delta mismatch")
if (before_c - after_c) != exp_neg:
    abort("removed-side delta mismatch")
```

⭐ **为什么这个写法对**：
- **幸存行的净增量为 0** ⇒ 它**不出现在任何一侧** ⇒ **不需要判断「算不算被删除」**
  ⇒ **手工构造期望集这一步整个消失** ⇒ 12-21 连错 5 次的那类假报警**从根上不可能发生**；
- **期望集与实际集由同一套 delta 语义派生** ⇒ **天然对称**（规则 11b 结尾那句
  「期望集与实际集的构造必须对称」的要求**自动满足**）；
- **仍是双向比对** ⇒ 多改 / 漏改 / 改错三类依然都抓得到。

⚠️ **本轮的两个 abort 都是这个坑**（连错第 6、7 次）：

| 次 | abort 原因 | 真相 |
|---|---|---|
| 1 | `replacement target count=0` | 🔴 **循环解包 bug** —— `for _, old, new in ops` 把 `("block", (s, e), NEW)` 三元组也当成 `("replace", old, new)` 解包 ⇒ 拿 `(start, end)` 当 `old` 去找 ⇒ 必然找不到。⇒ **操作表里混用不同元数 ⇒ 必须按 kind 分派解包** |
| 2 | `removed multiset mismatch` | 🔴 **期望集记账不对称** —— 用「原始 removed / added 集合」比较，而**块内幸存行**（`> ⚠️ **第 0.28 步` 等）被同时计入两侧 ⇒ 差集不对称 ⇒ 假报警 ⇒ **改用净增量**即通过 |

⇒ 两次都在**写盘前** abort ⇒ **文件未被写坏**；
每次 abort 后第一件事都是 `git diff --stat`（§0.30 判别口诀）⇒ **两次都为空**
⇒ 确认「是断言错了，不是文档坏了」⇒ **修断言，不是放宽它**。

⭐⭐ **通则（补上规则 11b 结尾那句的正解）**：
> **规则 11b 说「期望集与实际集的构造必须对称」—— 但没说「怎么保证对称」。**
> **手工构造就是那个不可靠的环节**（12-21 连错 5 次、12-23 再错 2 次的根因）。
> ⇒ **正解：让期望集由「实际改动量」自动派生**（净增量），
> **而不是手工列举「哪些行应该消失」。** 前者**不可能不对称**，后者**迟早不对称**。
> ⇒ **判别口诀：「期望集是手写的，还是算出来的？」** 手写 ⇒ 迟早出错。

### 规则 12：**「内容已迁移到别处」的断言要用「事实级」判据，不要用「逐字覆盖率」**（2026-12-30 实测）

12-14 那节给了优先级 ③ 的「前提断言」：压缩前要核实「被删内容在 reference 里确实存在」。
**但它没规定「怎么核实」** —— 而**最直觉的那个写法是错的**。

**现场（2026-12-30）**：压缩 SKILL.md 时，断言首版写成

```python
# ❌ 逐字覆盖率判据（首跑即 ABORT）
t = norm(old_block)                       # 去空白后的被删段落
shs = [t[j:j+30] for j in range(0, len(t)-30, 10)]
cov = sum(1 for s in shs if s in refnorm[refname]) / len(shs)
if cov < 0.55:
    raise AssertionError("ABORT: removed prose only %.0f%% covered" % (cov*100))
# => ABORT: '遗留压测进程占用端口' removed prose only 29% covered
```

**而那段文字的**全部事实**（`proxy_reload_test` / `8646` / `pkill`）**确实都在**
`proxy-runtime-freshness.md` 里 —— **事实一条没丢**。

**根因**：reference 文件是**改写（paraphrase）不是复制** ——
它保留了全部事实，但**句式与 SKILL.md 不同** ⇒ **逐字覆盖率天然偏低**。
⇒ **shingle 覆盖率是错的判据**：它把「事实都在」误判成「信息丢失」。

✅ **正确判据 = 事实级**：为每个被删段落列出**关键事实串**，断言**两条同时成立**：

```python
# ✅ 事实级判据（两个方向都要查）
FACTS = ["proxy_reload_test", "8646", "pkill"]        # 该段落的全部关键事实
refn = norm((REFS / "proxy-runtime-freshness.md").read_text(encoding="utf-8"))
newtext_n = norm(NEW_TEXT)

lost_in_ref = [f for f in FACTS if norm(f) not in refn]
if lost_in_ref:
    raise AssertionError("ABORT: facts %s not in the cited reference" % lost_in_ref)

lost_in_new = [f for f in FACTS if norm(f) not in newtext_n]
if lost_in_new:
    raise AssertionError("ABORT: new text drops facts %s" % lost_in_new)
```

- ① 事实串**确实存在于**所引用的 reference 文件 ⇒「这条知识没被删掉」
- ② 事实串**也存在于**新写的精简文本 ⇒「新文本没漏掉它」
- **两条都满足**才允许删除 ⇒ **既防「删掉知识」，又不会因改写而假红**

⭐ **为什么必须是「事实」而不是「字符串」**：
这正是 §0.28 的通则 —— **断言的判据要和「被保护对象」同粒度**。
这里的「被保护对象」是**事实**（`proxy_reload_test` 这个字符串是它的可核对代理），
不是**整段文字**（那只是事实的**某一种表述**）。

⚠️ **这是「守卫/断言自己也会假红」（§0.26 / §陷阱 47）在「写盘前断言」上的同款变体**
—— 12-21 那轮压缩断言连错 5 次也是同一类问题（判据与对象不同粒度）。
⇒ **通则：写压缩断言时，先问「我保护的是**事实**还是**表述**？」**
答「表述」⇒ **改成事实级**，否则会对着「其实没坏」的文档反复 abort。

⭐⭐ **附带收获：断言当场抓到了「我自己写错的引用归属」** ——
首版把「heredoc 拦截」那条的引用文件写成 `shared-proxy-service-pitfalls.md`，
但 `intersection` 那个集合方法**实际只存在于** `proxy-runtime-freshness.md`
⇒ **断言在写盘前 abort，文件未被写坏**。
⇒ **这就是「断言是防自己的」（本文件结尾那一节）的又一例证**：
它抓到的是**我自己的归属写错**，不是文档坏了
⇒ 判别口诀仍是 §0.30 的「abort 后先看 `git diff --stat`：为空 ⇒ 是断言错了」。

#### 12b：⭐ **「压缩收益递减」是真实状态 —— 别为了凑数而放宽断言**

12-30 那轮压缩最终只净减 **2,050 字符**（远低于 §0.15 设的 7,000 目标），
原因是三个优先级在本轮**同时归零**：

| 优先级 | 本轮为何无收益 |
|---|---|
| ① 压单行超长索引行 | 索引行里唯一纯冗余的是**编号枚举**（`全部陷阱号：1,2,…,64`、`全部规则号：0,1,…,11c`，共 ~240 字符）—— 因为那些编号**在 reference 文件里由 `### 陷阱 N` / `### 规则 N` 小节标题本身充当索引** ⇒ 行内再列一遍是纯冗余 |
| ② 合并历史快照行 | 索引行**已是单区间形态**（`A … D`）⇒ 没有可合并的第二区间 |
| ③ 删正文里与 references 重复的复述 | 13 个 `###` 小节的正文与 reference **事实重叠但措辞不同**（不是逐字重复）⇒ 只能压**句式**、不能整段删 |

⇒ **结论：SKILL.md 已进入「压缩收益递减」区间。**
⚠️ **不要为了让数字好看而放宽断言阈值** —— 那等于把断言退化成「什么都不查」
（§0.30 明确禁止：**误伤的正确修法是「换更精确的判据」，不是「放松判据」**）。
⇒ **正确出路是换策略**：把 `常见陷阱` 整节**迁到 reference 文件**、正文只留指针
（一次性腾出 ~9,000 字符），而不是继续逐句压缩。

💡 **「压了 N 字符」≠「余量回到目标」**（§0.31 同款）——
本轮索引行省了 240 字符，但同轮新增了 §0.35 小节（约 1,100 字符）
⇒ **净变化只有 2,050** ⇒ **必须量整个文件的净变化，且要扣除本轮新增内容**。

## ⭐ 最容易被误解的一点：**断言是「防自己」的**

本轮 abort 抓到的是**压缩脚本自己的 bug**（顺序写反），
**不是文档的问题**，也**不是外部损坏**。

⇒ **凡是批量改写文件的脚本，都必须先跑一遍「唯一性断言」**。
否则第一个错误就会把文件写坏 —— 而 `git diff` 未必能一眼看出是哪一步错的。

| 断言抓到的 bug | 典型形态 |
|---|---|
| 匹配歧义 | 新行与待删行同前缀 |
| 匹配不到 | 前缀写错、行首有空格、表格行加了 `**` 包裹 |
| 匹配多处 | 文档里有两行同前缀（历史遗留的重复行） |

## 配套：压缩后的**表层校验**（不能替代写盘前断言）

写盘前断言保证「没写坏」，**表层校验**保证「没弄坏」—— 两者都要跑：

```bash
/usr/bin/python3 scripts/check_skill_md_integrity.py --baseline-snapshots <N>
/usr/bin/python3 scripts/check_snapshot_index_coverage.py
```

⚠️ **baseline 参数要跟着新增快照走**：本轮新增了 `crawl-state-2026-12-08.md`
⇒ 快照文件数 **38 → 39** ⇒ `--baseline-snapshots` 要传 **39**，否则第 3 问误报 FAIL。

> 💡 **判读**：四问校验的第 3 问只比**文件数**，不判断「多出来的那几个是新增还是误删」
> ⇒ **新增快照时必须同步更新 baseline**，否则「FAIL」是**基线过期**，不是回归。

## 压缩手法的优先级（2026-12-06 / 2026-12-08 实测）

**压「单行超长索引行」比压「行数」收益高一个量级。**

| 手法 | 实测收益 |
|---|---|
| 合并 4 行历史快照行 | **205 字符** |
| 压掉**一行**超长索引行（1,541 → 紧凑写法） | **3,027 字符 = 95% 的收益** |

**2026-12-08 实例**：`shared-proxy-service-pitfalls.md` 的索引行原本 **1,541 字符**，
逐条列了 39 个陷阱 ⇒ 改成「**括号内标陷阱号**」的紧凑写法：

```
**会改变操作方式**的条目（括号内为陷阱号）：并发 restart 打断探针（1）/ 健康检查须重试（2）/ ...
```

⇒ **信息不丢**（陷阱号仍可检索），且「会改变操作方式」的条目**全部保留**。

⭐ **压缩时必须先确认「哪些条目在正文里被引用过」** —— 只保留被正文引用的 + 会改变操作方式的，
其余的用「§陷阱 1–56 全谱」一句话带过并指向原文。

## 体积基线

| 日期 | SKILL.md 字符数 | 余量 |
|---|---|---|
| 2026-12-01 | 101,729（**顶破上限**） | -1,729 🔴 |
| 2026-12-02 | 87,079 | 12,921 |
| 2026-12-04 | 93,354 | 6,646 |
| 2026-12-06 | 92,743 | 7,257 |
| 2026-12-07 | 95,768 | 4,232 ⚠️ |
| 2026-12-08 | **95,383** | **4,617** ⚠️ |
| 2026-12-09 | **92,869** | **7,131** ✅ |
| 2026-12-11 | **93,031** | **6,969** ⚠️ |
| 2026-12-12 | **90,615** | **9,385** ✅ |
| 2026-12-13 | **97,106** | **2,894** 🔴 ⚠️（>1500 行归零后只能压正文） |
| 2026-12-14 | **94,925** | **5,075** ✅（优先级 ③：压正文复述，净省 2,181） |
| 2026-12-30 | **98,876** | **1,124** 🔴（压缩 2,050 ＋ 新增 §0.35 ~1,100 ⇒ 净增；**已进入收益递减区**） |

⇒ **每轮净增 +1,200～3,000 字符 ⇒ 4–10 轮需再压一次**。
⇒ **余量低于 5,000 时就该动手**，别等 patch 被拒（§陷阱 53）。

⭐ **2026-12-12 实测：压「单行超长索引行」这条路已经走完**
本轮实测 `>1500 字符`的表格行**已是 0 行**（上一轮已压过）⇒
改用**优先级 ③：压正文里与 references 重复的复述** ——
把 §0.9/§0.10/§0.15/§0.19/§0.22 五段里的**长篇现场实录**（具体日期、PID、逐条命令输出）
压成「**结论 + 判据**」，细节移交 `references/`（原文才是权威来源）。
⇒ 实测净省 **2,494 字符**（93,109 → 90,615），余量回到 9,385。

⭐⭐ **2026-12-14 实测：优先级 ③ 的「前提断言」——
压缩前必须逐个核实「被删掉的内容在 reference 里确实存在」**

优先级 ③（删正文里与 references 重复的复述）**有删除知识的风险**：
如果那段正文**并不真的**在 reference 里（reference 写得比正文简略），
删掉它就是**净损失**，而且**四问/五问/重复块守卫全都查不出来**
（它们只查「没弄坏」「没丢失 reference 名」「没重复」，
**没有一个查「被删的正文内容是否还在别处存在」**）。

**✅ 做法：把「被复述的内容确实在 reference 里」写成一条写盘前断言。**

```python
# 压缩前：逐个核实 authoritative reference 里真的含有被删掉的内容
pit = (REPO / "references/shared-proxy-service-pitfalls.md").read_text(encoding="utf-8")
need_in_pit = [
    "## 陷阱 5：git commit message",     # 每个要压掉的小节对应的 reference 锚点
    "## 陷阱 10：proxy 上游 read timeout",
    "## 陷阱 17：proxy 的 300s 上游 timeout",
    "## 陷阱 21：判「重载链是否还活着」",
    "纯 ASCII",                          # 以及该小节里的关键判据短语
    "read timeout=120",
    "elapsed 是否**精确等于**",
]
for s in need_in_pit:
    if s not in pit:
        raise SystemExit("ABORT: shared pitfalls does NOT contain %r -- refusing to compress" % s)
```

⚠️ **断言清单要按「被压掉的小节」逐个列**，不能只查一两个锚点 ——
**漏查一个 = 那一节的正文知识就永久消失了**（而且没有守卫会报警）。

> 💡 **通则（对「压缩 / 合并 / 批量改写」的通用纪律）**：
> **删除型改写与修改型改写的风险不同** ——
> 修改型错了能靠 git diff 看出来；**删除型错了可能「看起来完全正常」**
> （文档更短、更整齐、守卫全绿），**但知识已经没了**。
> ⇒ **凡是删除正文内容的压缩，都必须自带一条「内容已迁移到别处」的断言。**

⭐ **2026-12-14 的完整压缩实绩**（可作为优先级 ③ 的样板）：

| 被压掉的小节 | authoritative 来源 | 省下 |
|---|---|---|
| `git commit message 含中文会被 tirith 拦下` | 共享 pitfalls §陷阱 5 + §陷阱 16 | ~900 |
| `proxy 上游 read timeout 120s 太短` | 共享 pitfalls §陷阱 10 | ~1,150 |
| `proxy 的 300s timeout 仍短于 gateway 的 900s` | 共享 pitfalls §陷阱 17 + `proxy-timeout-layer-anatomy.md` | ~1,300 |

压缩后的**保留形态**（每个小节 6–10 行）：**标题**（锚点必须留）+ **决策要点**（1–2 句）
+ **关键判据**（如「502 ≠ 检索崩，先量网关真实耗时」）+ **权威指针**（`📌 完整版见 … §陷阱 N`）。
⇒ 净省 **2,181 字符**（97,106 → 94,925），余量回到 **5,075** ✅

⚠️ **压缩后必跑**（本轮全绿）：四问校验（`--baseline-snapshots` 传**当前**快照数）
＋ 第五问（快照索引覆盖）＋ 重复块守卫（§0.24）。
⚠️ **压缩正文时最容易踩的格式坑**：删掉小节正文时**把下一个 `###` 标题前的空行一起删了**
⇒ Markdown 标题紧贴上一行（渲染仍可，但与其余小节不一致）。
⇒ **压缩后要专门查一遍「每个 `###` 标题前一行是否为空行」**：

```python
bad = [(i+1, lines[i-1][:70]) for i, l in enumerate(lines)
       if l.startswith("### ") and i > 0 and lines[i-1].strip() != ""]
assert not bad, bad          # 有命中 ⇒ 补空行（用整行相等断言，勿用子串）
```
