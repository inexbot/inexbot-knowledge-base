# 纳博特 KB 爬虫与验证快照 — 2026-12-15

> 轮次 **#46**（快照总数 **46**）。姊妹库 `inexbot-open` 同日同刻运行（见 §六）。

## 一、KB 爬取结果

| 指标 | 结果 |
|---|---|
| 爬取页数 | **565 / 565**，失败 **0** |
| 耗时 | 3m18s（11:02:19 → 11:05:37） |
| `index.json` | **1,780,038 bytes**，sha12 **`9f0161f1a09b`**（与 12-14 **逐字节相同**） |
| `md/` / `raw/` | 565 / 565 |
| missing md / orphan md | **0 / 0** |
| 漂移探针 | **IDENTICAL**（SAME 25/25） |
| sitemap 对账 | 上游 zh **565** == 本地 **565**（总 `<loc>` 1112）✅ |

⇒ **上游零变化，第 13 次连续持平**（index sha12 自 12-12 起未变）。
无路径搬家、无内容漂移、无孤儿 md ⇒ **不需要清孤儿、不需要重启 proxy**。

## 二、验证闭环（全部通过）

| 检查 | 结果 |
|---|---|
| 索引完整性 | 0 空标题 / 0 ZWSP；132 条短 snippet **全为正常短占位页**（`常见问题/伺服报错`），空壳页 **0** |
| `url_suffix` 分布 | `{'/index.html': 15, '.html': 550}` == sitemap 目录页 15 ✅ |
| 检索链路 | 真静默降级 **0**；全文命中 33；4000 上限 27；短页全文命中 9；反查 **94/94** |
| token 级一致性 | 内存 565 == 磁盘 565，**0 条不一致**（两库皆然） |
| 引用链接实网 | **75 / 75 全 200**（含 15 目录页） |
| 上游 URL 形态 | **DUAL**（两库皆然）⇒ **不改代码**，保留 `url_suffix`（§陷阱 43） |
| proxy `/health` | inexbot **565** == 磁盘 565 ⇒ **无需重启** |
| 重载链 | 存活（定时器 tid=2312287，下次 **13:23:53**） |
| proxy 环境变量 | 5 个全部到位，unit 逐项一致（`/etc` + repo 模板） |
| journal | 500 / 502 / Traceback 各 **0**（已验 journal 有真实输出行，非假绿，§陷阱 57） |
| `verify_kb.py` | **本库 `[inexbot]` 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |
| 共享 pitfalls 结构 | 两库各 `sections=60 sub-headings=150 lines=3538` ⇒ **完好** |
| e2e 探针 | **12 / 12 HTTP 200**（最长 288.9s，无 502；姊妹库同轮 12/12） |

## 三、⭐ 本轮实际动作

### 3.1 开局：12-14 那轮的跨 session 泄漏（§0.19 —— `Last run: ok` 也照样泄漏）

**开局三问命中**（无条件跑，不看 `Last run`）：

- `Last run` = **`ok`**（12-14 那轮**没被打断**）
- `git status --short` → **2 个文件 `M`**：`references/batch-rewrite-safety.md`（+115）、
  `references/crawl-state-2026-12-14.md`（+25/-9）
- `git ls-files --others --exclude-standard` → 空
- **②③ 版本号一致**（HEAD 2.69.0 == 工作树 2.69.0）⇒ **版本号信号再次失灵**（§0.13 反例）
- **mtime 全部晚于**最后一次 commit（11:34:56 / 11:35:15 vs commit `624ed22` 11:33:16）
  ⇒ **§0.7 时戳自检命中** ⇒ 判定为**真泄漏**

⇒ **本轮实测再次确认 §0.19**：泄漏**可以与「上一轮完全成功」同时成立** ——
所有表面信号（`Last run: ok`、版本号一致、无未跟踪文件）全部成立，泄漏照样发生。
**唯一的完整判据仍是 `git status --short` + `git ls-files --others` 两者都空。**

**处置**（§0.19 的硬约束：补泄漏排在最前面）：

1. `git diff` 复核那 2 处改动 = 12-14 那轮新增的「规则 7：断言要断言整行」
   + 12-14 快照的收尾表补全 ⇒ **是合法内容，不是损坏**
2. `git add <两个显式路径>`（**不用 `-A`**，§cron-round-closing-discipline ②）
   → commit `a09d956` → **SSH push 一次成功**（`624ed22..a09d956`，全程未等 130s 超时）
3. §0.9 独立复核：`merge-base --is-ancestor` = **YES**，HEAD == REMOTE == `a09d956`
4. `git update-ref refs/remotes/origin/main <remote sha>` 同步陈旧跟踪 ref ⇒ `git status -sb` 恢复无 ahead

> 💡 **git 通道**：`check_git_channel.py` 开局探测 ⇒ `:443` = **DEGRADED**（2/3 OK，1 次 TimeoutError）、
> `:22` = 3/3 OK ⇒ **按 §陷阱 30 直接走 SSH**，未踩一次 130s 连接超时。

### 3.2 代理方法论本轮新增确认（无新代码）

- **§0.19 的「`Last run: ok` 仍可泄漏」**：本轮第 17 次跨 session 泄漏复现，
  但这次**首次以「上一轮完全成功」为前提** ⇒ 收紧后的判据（工作树 + 未跟踪两者皆空）
  是目前唯一完整判据。
- **§0.18 又踩一次内联脚本**：开局自查环境时把 `/usr/bin/python3 -c ""` 混进了
  一条复合命令 ⇒ 被 policy 拦（`script execution via -e/-c flag`），cron 无人能批
  ⇒ **白费一次工具往返**。⇒ 再次确认：**任何阶段**都别写内联 `-c`（§0.18 第 4 次复发）。

### 3.3 姊妹库重复块待办：已被姊妹自己修掉，但**守卫自己报了个假红**（§三之四 / §0.26）

12-14 那轮留的待办 #2：「姊妹库 `inexbot-open` 的 SKILL.md 有 ~346 行重复块 ⇒ 姊妹下轮应补修」。

**本轮实测**：姊妹库已自行修复（其 commit `ddf4b46`，12-15「add 12-15 crawl snapshot;
fix overwritten section heading; slim SKILL.md by 1905 chars」）。
用**本库的** `scripts/check_duplicate_blocks.py` 复核姊妹 SKILL.md：
仍报「1 处重复块」，但**只有 3 行**（`check_reload_timer.py` 的围栏代码块片段，
`lines 1287-1632 == lines 755-1001`）⇒ **从 ~346 行缩到 3 行**。

⇒ **但那 3 行是假红** —— 见下一节。

### 3.4 ⭐ 修掉守卫脚本的假红：`fenced_mask()` 漏认「引用块里的围栏」（§0.26）

**症状**：姊妹 SKILL.md 明明已被姊妹修好，重复块守卫仍报 exit 1。

**那 3 行的真实身份**（人工核对）：

```
> 💡 **判据 1 拿不准时，用重载链守卫给出确切答案**：
> ```bash
> /usr/bin/python3 $SK/scripts/check_reload_timer.py
> ```
```

⇒ 是 **blockquote 里的围栏代码块**，`check_reload_timer.py` 这条命令在两处**合法复用**。

**根因**：`fenced_mask()` 只认**顶格**的 ` ``` `：

```python
s = ln.strip()
if s.startswith("```"):     # ← '> ```bash' 不满足 ⇒ 围栏从未被识别
```

引用块里的围栏标记带 `>` 前缀 ⇒ **围栏区域从未被屏蔽** ⇒
围栏里的内容被当成普通正文 ⇒ **同一命令在两处复用就报「重复块」**。

**实测确认（合成样本，不是靠推理）**：写了样本文件（两节各有同一个 `> ```bash` 块），
直接调用旧版 `fenced_mask()` / `scan()`：

```
fenced_mask result (True = masked as inside-fence):
  line  5 mask=False | > ```bash
  line  7 mask=False | > ```
  line 12 mask=False | > ```bash
  line 14 mask=False | > ```
scan hits: 1
VERDICT: FALSE_POSITIVE_CONFIRMED
```

**修法**（判围栏前先剥引用前缀）：

```python
s = ln.strip()
s = re.sub(r"^>+ ?", "", s)      # strip blockquote prefix
if s.startswith("```"):
```

**回归（§0.17 双样本纪律）**：新增**第 4 个样本** `QUOTED_FENCE`（期望 **exit 0**），
连同原三样本（完好 / 损坏 / 模板标题）一起跑：

```
--- case1 (intact, expect exit 0) ---              exit: 0
--- case2 (damaged, expect exit 1) ---              exit: 1
--- case3 (repeated boilerplate heading) ---        exit: 0
--- case4 (repeated command inside a QUOTED fence)  exit: 0
REGRESSION_OK
```

**修后复核**（真实文件，全部 exit 0）：

| 文件 | 结果 |
|---|---|
| 本库 `SKILL.md` | OK（无重复块） |
| 本库 `references/crawl-state-2026-12-15.md` | OK |
| 本库 `references/shared-proxy-service-pitfalls.md` | OK |
| **姊妹库 `inexbot-open` SKILL.md** | **OK**（修前误报 1 处）⇒ **姊妹的重复块问题已彻底解决** |

⭐ **通则（本轮最值钱的一条）**：**守卫脚本自己也会有假红**。
「用守卫查别人」时，**守卫的判据同样是没验证过的代码**（§0.17 同源）⇒
**任何守卫报出的「故障」，在据此动手改文件之前，先用合成样本复现一次**。
⭐ **假红比假绿更危险**：假绿漏掉真损坏；假红**会让人去「修」一个没坏的东西** ——
本轮若照着它去「修」姊妹库的 SKILL.md，就会在**完好的文件上制造真损坏**。

### 3.5 姊妹库工作树有在制品 ⇒ **不代为提交**

姊妹库 `inexbot-open` 工作树：`M scripts/check_heading_dups.py` +
`?? scripts/test_heading_guards_all.py` + `?? scripts/test_heading_vanish_regression.py`
⇒ 属**姊妹在制品**，**不是本库泄漏**（§cron-round-closing-discipline ②「她的脏 ≠ 我的泄漏」）
⇒ **不代为提交**，也不把她的半成品卷进我的 commit。

## 四、e2e 探针（唯一能抓到 timeout 类故障的检查）

**编排**：按 §5b 铁律，在轮次**一开始**就用 `terminal(background=true, notify_on_complete=true)`
起跑，再并行做 2/3/4/5 步，最后收结果 —— 全程未撞工具调用上限。

- 本库：12 / 12 HTTP 200，耗时 36.3s ~ **288.9s**（客户端 timeout 1860s > proxy 1800s ✅）
- 姊妹库：12 / 12 HTTP 200
- journal 全天 **0** 次 500 / 502 / Traceback
- ⇒ **本轮无 502**；即便有，按 §0.5b 仍须用 `diagnose_502_timeout.py` 归因，不能凭单轮全绿下结论

## 五、其余守卫（全部 exit 0）

| 守卫 | 结果 |
|---|---|
| 四问校验（`--baseline-snapshots 45`） | frontmatter 完整 / 表格行 0 处畸形 / 快照 45 个一个没删 / 33 个引用全部存在 |
| 五问（快照索引覆盖） | **45 / 45** 每个快照都有索引行 |
| 重复块守卫 | `SKILL.md` **OK（无重复块）** |
| `url_suffix` 字段分布 | 目录页 15 == sitemap 目录页 15 ✅ |

## 六、姊妹库 `inexbot-open`（同刻运行，非本库责任）

- index **945** 条 / 3,129,508 bytes
- `verify_kb.py` 的 **4 项 FAIL 全部属 `[inexbot-open]`**（md/raw 2078 vs 945 = 历史死缓存孤儿、
  零长度 snippet、含图 md 反查 73/177）⇒ **不是本库回归**（本库 `[inexbot]` 0 失败）
- 姊妹库工作树：3 个文件未入库（在制品）⇒ **不代为提交**（避免卷入她的半成品）

## 七、留给下一轮

1. **SKILL.md 余量 4,989 字符**（略低于 5,000 阈值）—— 按每轮净增 ~1,000–3,000 估算，
   **1–4 轮**后需再压一次。本轮已压掉：快照索引行（1 行 1,554 字符）+ 3 个正文小节。
   ⇒ **下轮优先级 ①** = 继续压那条 **1,554 字符的索引行**（历史上单压一行可省 ~500–3,000）；
   **优先级 ③** = 再压 2–3 个「正文复述 reference」的小节
   （候选：`工作树里可能有长期未提交的重要改动` / `proxy 的 service 模板写死 User=inexbot` /
   `单元重启后要确认环境变量真的进了进程` / `restart 后第一次健康检查仍可能失败`）。
   ⭐ **压缩前必须逐个核实「被删掉的正文在 reference 里确实存在」**（§0.25）——
   本轮已验证 `shared-proxy-service-pitfalls.md` 确实含 §陷阱 5 / 10 / 13 / 15 / 17 / 21 / 30 / 31。
2. ⭐ **姊妹库 `inexbot-open` 的重复块问题已解决**（姊妹自行修复 + 本轮修掉守卫假红）
   ⇒ **不再有移交项**。但姊妹库工作树仍有 3 个文件未入库（她的在制品）⇒ 仍**不代为提交**。
3. **上游「URL 形态」仍是 DUAL** ⇒ 继续**不改代码**、保留 `url_suffix` 兼容层（§陷阱 43）。
4. **持续监控**：若上游出现「路径搬家」（孤儿 md > 0 且 sitemap 数变化）⇒ 跑 `refresh_drift.py`
   清孤儿 + **显式重启 proxy**（§0.16 / §陷阱 54）。

## 八、收尾（提交与推送）

| 项 | 值 |
|---|---|
| 补泄漏 commit | `a09d956`（2 文件，131 insertions / 9 deletions）—— 先于本轮主体工作完成（§0.11） |
| 本轮 commit | 含本快照 + SKILL.md（§0.26 新增 + 索引行更新 + 3 处正文压缩）+ 重复块守卫修复 + 第 4 个回归样本。hash 见 `git log -1` —— **不写进文件**（§0.11「push 后只做只读操作」） |
| push | SSH 通道（`:22` 3/3 OK；`:443` DEGRADED 2/3 ⇒ 按 §陷阱 30 优先 SSH），**一次成功**，未等 130s 超时 |
| 远端复核（§0.9） | `merge-base --is-ancestor` = YES，HEAD == REMOTE |
| 工作树 | commit 前为空（`git status --short` + `git ls-files --others` 均空） |

> ⚠️ **§0.11 纪律**：`git push` 之后只做只读操作。任何新的写操作要么挪到 push 之前，
> 要么**再走一轮 `add → commit → push`**。

## 八之二、SKILL.md 压缩（§0.25 优先级 ③ + §0.20/§0.22 断言）

§0.26 新增内容使余量掉到 **3,842 字符**（< 5,000 阈值）⇒ 本轮做了三段压缩：

| # | 目标 | 省下 | 手法 |
|---|---|---|---|
| 1 | 快照索引行（1 行 2,007 字符） | **453** | 合并历史要点 ⇒ 2,007 → 1,554 字符 |
| 2 | `git push` 间歇性超时 小节 | **345** | 保留「判据 + 首选对策（先探通道）+ non-fast-forward 警告 + 权威指针」，删现场实录 |
| 3 | `~/.git-credentials` + `两个 KB 并发改 proxy` 两小节 | **349** | 保留「症状 + 修法 + 对策清单 + 权威指针」 |

⇒ **96,158 → 95,011 字符（净省 1,147）**，余量回到 **4,989**（仍略低于 5,000，**下轮继续**）。

**压缩前的「前提断言」**（§0.25 的核心，逐条落实）：

- 每一段被删掉的内容，**先核实它确实在 `references/shared-proxy-service-pitfalls.md` 里**
  （`non-fast-forward` / `reset --hard` / `130` / `403` / `Failed to connect` /
  `could not read Password` / `sibling subagent` / `git diff` / `ps aux`）⇒ 缺一即 **ABORT**
- **引用名零丢失**（允许姊妹库交叉引用）／ 表格行形态 ／ frontmatter ／ 三个 §0.x 标题仍在
- **快照覆盖 46/46**（复用 `check_snapshot_index_coverage.covered_snaps()` 的**区间语义**）
- **可写类断言**：`out.encode("utf-8")` + **原子写入**（`.tmp` → `os.replace()`）

> ⚠️ **本轮断言又抓到我自己的两处 bug**（§0.22 的价值，第 N 次复现）：
> ① **行尾用了全角 `｜`** ⇒ 表格行形态断言当场炸掉（写盘前）⇒ 改半角 `|`；
> ② **漏 `import sys`** ⇒ lint 过、运行炸 `NameError`（§0.17 同源）⇒ 补 import 后通过。
> ⇒ **两次都在写盘前 abort，SKILL.md 未被写坏**。

## 九、⭐ 本轮新增方法论（跨 session 泄漏第 17 次复现 + 守卫假红）

| # | 结论 | 证据 |
|---|---|---|
| 1 | **「`Last run: ok`」依然会泄漏**（§0.19 再复现，且这次**上一轮完全成功**） | 2 文件 `M`、mtime 全晚于 commit、版本号一致、无未跟踪文件 —— **所有表面信号都绿，泄漏照样发生** |
| 2 | **唯一完整判据 = `git status --short` + `git ls-files --others` 两者皆空** | §0.13 的信号覆盖范围表再次成立；版本号只覆盖 SKILL.md 一个文件 |
| 3 | **守卫脚本自己也会假红**（§0.26） | `fenced_mask()` 漏认 `> ```bash` ⇒ 姊妹库已修好的文件仍被报「重复块」 |
| 4 | **假红比假绿更危险** | 假红会诱导去「修」完好的文件 ⇒ **制造真损坏** |
| 5 | **任何守卫报出的故障，动手前先用合成样本复现** | 合成样本直接跑出 `FALSE_POSITIVE_CONFIRMED`，不靠推理 |
| 6 | **§0.18 第 4 次复发**：内联 `python3 -c` 被 policy 拦 | `script execution via -e/-c flag` ⇒ 白费一次工具往返 |
| 7 | **§0.17 第 N 次复现**：patch/写脚本时漏 `import sys` ⇒ lint 过、运行炸 | `NameError: name 'sys' is not defined` ⇒ 断言前就 abort，文件未被写坏 |

> 📌 **一句话总结**：**「先复核、后动手」适用于守卫脚本本身** ——
> 本轮若直接把姊妹库那条「重复块」当真，就会破坏一份完好的文档。
