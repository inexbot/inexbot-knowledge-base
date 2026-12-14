# 纳博特 KB 爬虫与验证快照 — 2026-12-14

> 轮次 **#45**（快照总数 **45**）。姊妹库 `inexbot-open` 同日同刻运行（见 §六）。

## 一、KB 爬取结果

| 指标 | 结果 |
|---|---|
| 爬取页数 | **565 / 565**，失败 **0** |
| 耗时 | 3m50s（11:01:5x → 11:05:37） |
| `index.json` | **1,780,038 bytes**，sha12 **`9f0161f1a09b`**（与 12-13 **逐字节相同**） |
| `md/` / `raw/` | 565 / 565 |
| missing md / orphan md | **0 / 0** |
| 漂移探针 | **IDENTICAL**（SAME 25/25） |
| sitemap 对账 | 上游 zh **565** == 本地 **565**（总 `<loc>` 1112）✅ |

⇒ **上游零变化，第 12 次连续持平**（index sha12 自 12-12 起未变）。
无路径搬家、无内容漂移、无孤儿 md ⇒ **不需要清孤儿、不需要重启 proxy**。

## 二、验证闭环（全部通过）

| 检查 | 结果 |
|---|---|
| 索引完整性 | 0 空标题 / 0 ZWSP；132 条短 snippet **全为正常短占位页**（`常见问题/伺服报错`），空壳页 **0** |
| `url_suffix` 分布 | `{'/index.html': 15, '.html': 550}` == sitemap 目录页 15 ✅ |
| 检索链路 | 真静默降级 **0**；全文命中 40；4000 上限 54；反查 **94/94** |
| token 级一致性 | 内存 565 == 磁盘 565，**0 条不一致**（两库皆然） |
| 引用链接实网 | **75 / 75 全 200**（含 15 目录页） |
| 上游 URL 形态 | **DUAL**（两库皆然）⇒ **不改代码**，保留 `url_suffix`（§陷阱 43） |
| proxy `/health` | inexbot **565** == 磁盘 565 ⇒ **无需重启** |
| 重载链 | 存活（定时器 tid=2302244，下次 12:23:38） |
| proxy 环境变量 | 5 个全部到位，unit 逐项一致（`/etc` + repo 模板） |
| journal | 500 / 502 / Traceback / RemoteDisconnected 各 **0**（已验输入 **186 行**，非假绿，§陷阱 57） |
| `verify_kb.py` | **本库 `[inexbot]` 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |
| 共享 pitfalls 结构 | 两库各 `sections=60 sub-headings=150 lines=3538` ⇒ **完好** |
| 共享文件同步 | 两库 `shared-proxy-service-pitfalls.md` 集合差集 **0 / 0** ⇒ 已同步 |
| e2e 探针 | **12 / 12 HTTP 200**（最长 562.2s，无 502） |

## 三、⭐ 本轮实际动作

### 3.1 开局：12-13 那轮的跨 session 泄漏（§0.12）

**开局三问命中**（无条件跑，不看 `Last run`）：

- `Last run` = **`error: RuntimeError: <报告全文>`**（12-13 那轮被 429 打断在报告投递前）
- `git status --short` → **3 个文件 `M`**：`SKILL.md`、`references/crawl-state-2026-12-13.md`、
  `scripts/check_duplicate_blocks.py`
- `git ls-files --others --exclude-standard` → 空
- **②③ 版本号一致**（HEAD 2.68.0 == 工作树 2.68.0）⇒ **版本号信号再次失灵**（§0.13 的反例）
- **mtime 全部晚于**最后一次 commit（11:13:26 / 11:14:05 / 11:14:11 vs commit `17aa503` 11:11:04）
  ⇒ **§0.7 时戳自检命中** ⇒ 判定为真泄漏

**处置**（§0.19 的硬约束：补泄漏排在最前面）：

1. 先验内容再入库 —— 跑 `test_check_duplicate_blocks.py` → **REGRESSION_OK**（三样本），
   四问校验 / 五问校验 / 重复块守卫全绿 ⇒ 判定那 3 处改动**是合法内容，不是损坏**
2. `git add -A` → commit `d8bd2ed` → **SSH push 一次成功**（`17aa503..d8bd2ed`）
3. §0.9 独立复核：`merge-base --is-ancestor` = **YES**，HEAD == REMOTE == `d8bd2ed`
4. `git update-ref refs/remotes/origin/main <remote sha>` 同步陈旧跟踪 ref ⇒ `git status -sb` 恢复无 ahead

> 📌 **本轮实测再次确认**：`Last run` 带 `error:` **不等于**成果作废 ——
> 必须独立复核（§陷阱 60 / §0.12 收紧后的判据）。本轮复核结果 = 真泄漏 ⇒ 补做。

### 3.2 SKILL.md 压缩（§0.14 + §0.15 + §0.20/§0.22/§0.23）

12-13 那轮留的待办 #1：SKILL.md 余量只剩 **2,894 字符**（< 5,000 阈值）。

**压缩前检查**：`lines >1500` 的行 **0 条** ⇒ §0.15 压缩优先级 ①（压单行超长行）已耗尽
⇒ 转向优先级 ③（**删正文里与 references 重复的复述**）。

**压缩手法**：把 3 个「正文复述了 reference 文件」的小节压成「决策要点 + 权威指针」：

| 小节 | 权威来源 | 省下 |
|---|---|---|
| `git commit message 含中文会被 tirith 拦下` | 共享 pitfalls §陷阱 5 + §陷阱 16 | ~900 |
| `proxy 上游 read timeout 120s 太短` | 共享 pitfalls §陷阱 10 | ~1,150 |
| `proxy 的 300s timeout 仍短于 gateway 的 900s` | 共享 pitfalls §陷阱 17 + `proxy-timeout-layer-anatomy.md` | ~1,300 |

⇒ **97,106 → 93,764 字符（省 3,342）**，余量回到 **6,236**（> 5,000 阈值 ✅）

**写盘前断言（8 条，全部通过才写）**：引用名零丢失（**允许姊妹库交叉引用**）／表格行形态／
frontmatter／三个标题仍在／关键短语仍在（`check_e2e_request.py`·`diagnose_502_timeout.py`·
`纯 ASCII`·`HERMES_TIMEOUT`·`tirith`·`confusable_text`）／快照计数不变／
`out.encode("utf-8")` 自证／原子写入（`.tmp` → `os.replace()`）。
**降序应用**（§0.22 规则 2b：行号位移破坏定位）。

**⭐ 断言又一次抓到我自己的 bug**（§0.22 的价值）：补空行时我写的是**子串**断言
`out.count("§陷阱 17。") == 1` ⇒ 实际该串在文件里出现 **2 次**（其中 1 处是 12-05 段里
**本来就有的合法引用**）⇒ **assert 在写盘前炸掉，文件未被写坏** ⇒ 改用**整行相等**匹配后通过。
⇒ **「断言写错时，abort 的是自己的断言而不是文档」** —— 症状与「文档被写坏」相同，
但 `git diff` 为空（文件没动）。

**压缩后回归（四问 + 五问 + 重复块，全绿）**：

- 四问：frontmatter 完整 / 表格行 **0** 处畸形 / 快照 **44** 个一个没删（`--baseline-snapshots 44`）/ 32 个引用全部存在
- 五问（快照索引覆盖）：**44 / 44** 每个快照都有索引行
- 重复块守卫：**OK（无重复块）**

## 四、e2e 探针（唯一能抓到 timeout 类故障的检查）

**12 / 12 HTTP 200，0 个 502**（姊妹库同刻 **12 / 12**）。

| 查询 | 4 次耗时（秒） |
|---|---|
| C1102 控制器 通讯接口 有哪些 | 60.9 / 72.5 / 76.9 / 98.8 |
| 冲压工艺 手册 参数设置 | 57.5 / **280.8** / 63.7 / 152.5 |
| 示教器 操作手册 功能说明 | **562.2** / 193.8 / 120.6 / 86.6 |

⇒ **无 502、无 RemoteDisconnected**（全程未 restart proxy，姊妹探针未被打断）。
⚠️ 长查询耗时明显拉长（最长 **562.2s**）⇒ **两侧探针并发压 gateway** 是主因
⇒ **排障时尽量错开两个 KB 的探针时段**。

## 五、⭐ 本轮给姊妹库的新发现（只读检查，未改动姊妹库）

用本库的 `scripts/check_duplicate_blocks.py` 对**姊妹库 SKILL.md** 做只读扫描：

```
/home/ecs-user/.hermes/skills/productivity/inexbot-open-knowledge-base/SKILL.md
  : 1 duplicated block(s) (min-run=3)
   lines 1288-1633  ==  lines 756-1002
```

⇒ **姊妹库 SKILL.md 有约 346 行的重复块**（12-13 那轮记的 759–1104 ≡ 1292–1637
是同一处，区间略有出入）。姊妹库已有 `scripts/check_heading_dups.py`（查**标题**在
「工作树 vs HEAD」重复，**依赖 git**）—— **它查不出本例**（本例是**内容块**重复、
且标题各不相同）⇒ **两个守卫互补，都要跑**。

⚠️ **本轮未替姊妹库改任何文件**（共享路径的归属是姊妹的，见 §陷阱 36）——
已在 §七 留给姊妹库处理。

## 六、与姊妹库的并发协调（§陷阱 1 / §陷阱 20）

| 时刻 | 事件 |
|---|---|
| 11:00 | 姊妹库 `crawler.py` + `check_e2e_request.py` 同时起跑 |
| 11:01 | **本库** `crawler.py` 起跑 |
| 11:02 | **本库** e2e 探针起跑（§编排铁律：最慢的步骤放最前面） |
| 全程 | **未 restart proxy**（姊妹库探针在跑 ⇒ restart 会把它打成 `RemoteDisconnected`） |
| 收尾 | 端口只剩 **8643**（proxy）+ **8642**（gateway）⇒ 无压测残留 |

⚠️ 本轮**两侧 e2e 探针并发**压 gateway ⇒ 长查询耗时明显拉长
（姊妹侧最长 **386.1s**；本侧最长 **280.8s**）⇒ **排障时尽量错开两个 KB 的探针时段**。

## 七、留给下一轮

1. **SKILL.md 余量 6,236 字符**（> 5,000 阈值 ✅）—— 按每轮净增 ~1,000–3,000 估算，
   约 **3–6 轮**后需再压一次。压缩优先级 ①（`>1500` 字符的单行）**已归零** ⇒
   继续压**正文复述**（本轮 3 个小节就是这种）。
2. ⭐ **姊妹库 `inexbot-open` 的 SKILL.md 有 ~346 行重复块**（§五）
   ⇒ **姊妹库下轮应补修**（用本库 `scripts/check_duplicate_blocks.py`，
   修法与 12-13 那轮修本库 878 字符重复块相同：全套写盘前断言 + 原子写入），
   并把 `scripts/check_duplicate_blocks.py` 同步过去。
   ⚠️ 姊妹库已有的 `check_heading_dups.py` **查不出**本例 ⇒ **两个守卫都要跑**。
3. 姊妹库 4 项 `verify_kb.py` 失败（md/raw 计数 **2078 vs 945**、零长度 snippet、
   含图 md 反查 73/177）仍是**死缓存**类遗留 —— 姊妹库 cron 侧处理，**不是本库回归**。
4. 本轮无新增脚本、无新增 reference 文件；新增物仅 **本文件**
   （`references/crawl-state-2026-12-14.md`）—— 已在 commit 中（见 §八）。

## 八、Git 收尾

| 项 | 值 |
|---|---|
| 补泄漏 commit | `d8bd2ed`（3 文件，61 insertions / 25 deletions） |
| 本轮 commit | 见 `git log -1`（含本文件与 SKILL.md 压缩；commit hash 在**提交后**由 `git log -1` 读取，**不写进文件** —— §0.11「push 后只做只读操作」） |
| push | SSH 通道（`:22` 3/3 OK；`:443` 亦 3/3 OK 但按 §陷阱 30 优先 SSH） |
| 远端复核（§0.9） | `merge-base --is-ancestor` = YES，HEAD == REMOTE |
| 工作树 | commit 前为空（`git status --short` + `git ls-files --others` 均空） |

> ⚠️ **§0.11 纪律**：`git push` 之后只做只读操作。任何新的写操作要么挪到 push 之前，
> 要么再走一轮 `add → commit → push`。
> ⚠️ **§0.12 纪律**：**凡是要写进仓库文件的字段，必须在 push 前就定稿** ——
> 否则就是「push 之后又改了一次」⇒ 只能再走一轮 `add → commit → push`。
> ⇒ 本文件的「本轮 commit」一栏**刻意不写 hash**，改为指向 `git log -1`：
> **hash 是提交之后才存在的量，写进文件就必然产生「push 后又改一次」**。
