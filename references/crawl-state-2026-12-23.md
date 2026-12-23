# 2026-12-23 爬取快照 —— 上游零变化，565 持平（连续 21 次）

> 轮次要点：本轮上游**零变化**（第 21 次持平），验证闭环全绿。
> 唯一的实质产出是**给 SKILL.md 瘦身**（97,483 → 93,469 字符，余量从 2,517 恢复到 6,531）
> —— 起因是 §0.14 的字符预算告急：**余量低于 ~7,000 时下一轮连 `patch` 都可能撞墙**。
> ⭐ 本轮再次实测到 §0.30 的价值：**压缩脚本的断言连续两次 abort，
> 而 `git diff --stat` 每次都为空 ⇒ 全是断言自己错了，文档全程无损**。

---

## 一、KB 状态（与 12-22 基线逐字节一致）

| 指标 | 值 | 对比 12-22 |
|---|---|---|
| 索引条目数 | **565** | 持平 |
| index.json 字节 | **1,780,038** | 持平 |
| index.json sha12 | **`9f0161f1a09b`** | 持平（自 12-12 起未变） |
| md / raw 文件数 | **565 / 565** | 持平 |
| 缺失 md / 孤儿 md | **0 / 0** | 持平 |
| 空标题 / ZWSP | **0 / 0** | 持平 |
| 上游 sitemap zh `<loc>` | **565**（总 1112） | 持平 ⇒ 上游既无新增也无下线 |
| 漂移探针（抽样 25 页） | **IDENTICAL**（`{'SAME': 25}`） | 持平 |
| 爬虫结果 | **565/565 成功，0 失败**（2m59s，全增量跳过） | 持平 |

**上游连续零变化：第 21 次**（自 2026-12-03 的 565 之后）。

---

## 二、验证闭环（7 步全过）

| # | 检查 | 结果 |
|---|---|---|
| 1 | `crawler.py` | 565/565，0 失败（2m59s） |
| 2 | `check_crawl_state.py` | **IDENTICAL**（抽样 25 页全 SAME；sha12 `9f0161f1a09b`） |
| 2b | `check_sitemap_count.py` | PASS（上游 zh 565 == 本地 565，总 1112） |
| 3 | `check_index_field_dist.py` | PASS（`{'.html': 550, '/index.html': 15}`，目录页 15 == sitemap 15） |
| 3b | `check_short_snippet_class.py` | PASS（132 条短 snippet **全部是占位页**，空壳页 **0**） |
| 4 | `check_retrieval_chain.py` | PASS（真静默降级 **0**，全文命中 33，4000 上限 27，md 未找到 0） |
| 4b | `check_url_to_index_key.py` | PASS（**94/94** 反查命中，静默降级 0） |
| 4c | `check_token_consistency.py` | PASS（两个 KB **token 级 0 不一致**，内存 == 磁盘） |
| 5 | `check_citation_links.py` | **PASS 75/75 全 200**（强制并入全部 15 个目录页） |
| 5b | `check_e2e_request.py` | 见 §四 |
| 5c | `check_url_forms.py` | **DUAL（两套并存）⇒ 不改代码**（§陷阱 43） |
| 5d | `check_reload_timer.py` | PASS（重载链存活，下次重载 11:25） |
| 5e | `check_proxy_env.py --units` | PASS（线上进程 5 个变量与两份 unit 逐项一致） |
| 6 | `verify_kb.py` | **本库 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |

**proxy 内存索引 565 == 磁盘 565 ⇒ 无需重启 proxy**（内存与磁盘同步，重载链活）。

> ⚠️ **本轮全程零 proxy restart** —— 内容、代码、unit 均未变，
> 与姊妹 KB 同窗口任务互不打断（§陷阱 1 / §陷阱 20）。

### 关于 `check_url_forms.py` 打印的 `FAIL html 404`

**不是故障** —— 那几条是**目录页**（`/zh/10.HAL/04.参考/` 等），它们的 `url_suffix`
是 **`/index.html`**，拿 `.html` 去打当然 404。**目录页被强制并入样本**
⇒ 才被打印成 `FAIL`。
⇒ **判读顺序**：先看**末尾的 VERDICT 行**（= `DUAL`），再用 `check_citation_links.py`
交叉验证（**75/75 全 200**）—— 这才是**用户可见的判据**。
📌 见 `references/skill-md-integrity-and-probe-reading.md` §二。

---

## 三、⭐ SKILL.md 瘦身：字符预算告急 → 主动压缩

### 3.1 起因

开局跑 `wc -m SKILL.md`（§0.14 每轮必跑）= **97,483 字符**
⇒ 余量仅 **2,517**，**远低于 ~7,000 的安全线** ⇒ 下一轮 `patch` 有顶破
`skill_manage` 100k 硬上限的风险（§陷阱 41 / 53）。

### 3.2 压缩目标（按 §0.25 优先级）

| 优先级 | 目标 | 省下 |
|---|---|---|
| ① 压单行超长行 | 知识库信息表的「页面总数」行（逐轮页数日志堆积） | ~250 |
| ① 压单行超长行 | 快照总索引行（1,281 → 逐轮要点索引） | ~400 |
| ① 压单行超长行 | `batch-rewrite-safety.md` 索引行（与 reference 正文重复） | ~1,300 |
| ③ 删正文里与 references 重复的复述 | **配套脚本表**（33 行 × 7,011 字符 ⇒ 每行只留「名字 + 一句用途 + 最危险的坑」） | ~2,900 |
| ③ 同上 | **§0.28 块**（21 行，规则 9 已在 `batch-rewrite-safety.md`） | ~400 |
| ③ 同上 | **§0.30 块**（27 行，已在 `references/trap-64-abort-diagnosis.md` + 陷阱 64） | ~900 |

**合计：97,483 → 93,469 字符（−4,014），余量 2,517 → 6,531。**

⚠️ **压缩前逐个核实「被删内容在 reference 里确实存在」**（§0.25）——
本轮用 `grep` 确认了「匹配唯一性 / 行号位移 / 锚点歧义 / 失效模式」四句
都在 `batch-rewrite-safety.md` 里，`diff --stat` 与「精确配对」都在
`trap-64-abort-diagnosis.md` 与陷阱 64 里 ⇒ **删的是复述，不是知识**。

### 3.3 ⭐ 本轮最值钱的一条：**断言又连错两次，而文档全程无损**

压缩脚本（`/tmp/compress_skill_20261223.py`）**连续两次 abort**：

| 次 | abort 原因 | 真相 |
|---|---|---|
| 1 | `replacement target count=0` | 🔴 **我自己的循环 bug** —— `for _, old, new in ops` 把 `("block", ...)` 三元组也当成 `("replace", ...)` 解包 ⇒ 拿 `(start, end)` 当 `old` 去找 ⇒ 找不到 |
| 2 | `removed multiset mismatch` | 🔴 **我自己的记账 bug** —— 用「原始 removed / added 集合」比较，而**块内幸存行**（`> ⚠️ **第 0.28 步` 等）被同时计入两侧 ⇒ 差集不对称 ⇒ 假报警 |

⇒ 两次都在**写盘前** abort ⇒ **文件未被写坏**
⇒ 每次 abort 后第一件事都是 `git diff --stat`（§0.30 判别口诀）⇒ **两次都为空**
⇒ 确认「是断言错了，不是文档坏了」⇒ **修断言，不是放宽它**。

> 💡 **本轮的新教训（可推广）**：**块替换的期望集合不能用「原始 removed / added」，
> 必须用「净增量（net delta）」** —— 块内幸存行的净增量为 0，
> 不该出现在任何一侧；用净增量后比较天然对称，**不再需要手工构造对称期望集**。
> ⇒ 这解决了 §0.22 记录的那个坑（「期望集必须对称构造」⇒ 本轮连错 5 次的根因之一）。

---

## 四、端到端探针（proxy → gateway → LLM）

**12/12 全部 HTTP 200**（探针 11:04:38 起跑，`runs/query = 4`，客户端 timeout 1860s）：

| 查询 | 4 次耗时 | 结论 |
|---|---|---|
| `C1102 控制器 通讯接口 有哪些` | 76.3s / 75.6s / 78.7s / 48.3s | 4/4 = 200 |
| `冲压工艺 手册 参数设置` | 66.2s / 165.7s / 61.8s / 114.1s | 4/4 = 200 |
| `示教器 操作手册 功能说明` | 163.3s / 334.6s / 110.9s / 140.3s | 4/4 = 200 |

**SUMMARY: 12/12 succeeded**；耗时区间 **48.3s – 334.6s**（远低于 proxy 的
`HERMES_TIMEOUT=1800s` ⇒ 无 timeout 类故障）。
journal 侧 **0×500 / 0×502 / 0×Traceback**（`--since "11:04:30"` 全窗口统计）。

> ⚠️ **姊妹 KB 的探针同窗口在跑**（11:01 起，8/8 全 200）⇒ 两侧都全绿 ⇒
> **不是共享链路的间歇性故障**（§陷阱 1 / §陷阱 20：并发压 gateway 会加剧停顿，
> 本轮两边都没有出现 502）。
> 📌 **探针日志未落盘**（本轮用 `terminal(background=true)` 起跑，输出进 Hermes 的
> 进程日志而非 `/tmp/e2e-*.log`）⇒ 数值取自 journal 与探针自身的输出。

---

## 五、守卫自检（改 SKILL.md 之后必跑）

| 守卫 | 结果 |
|---|---|
| `check_skill_md_integrity.py`（四问） | PASS（frontmatter 完整 / 表格 0 畸形 / 快照 53 个没删 / 引用全存在） |
| `check_snapshot_index_coverage.py`（第 5 问） | PASS（**53** 个快照全有索引行覆盖） |
| `check_duplicate_blocks.py` | PASS（无重复块） |
| `check_intra_line_dups.py`（第 7 类） | PASS（0 处单行内重复） |
| `check_mass_deletion.py` | PASS（共享文件 +0/−0，无可疑删除规模） |
| `check_shared_pitfalls_structure.py` | PASS（本库 **64 sections** / 姊妹 64 sections） |

---

## 六、收尾

- **commit**：见 `git log -1`
- **push**：见 `git log -1`
- **远端复核**（§0.9）：`merge-base --is-ancestor` 判定，HEAD vs REMOTE
- **git 通道探测**（`check_git_channel.py`）：`:443` 3/3 OK、`:22` 3/3 OK

> ⚠️ **本轮开局复核了上一轮（12-22）的 `Last run`**：那轮带
> `error: HTTP 429`（收尾动作被打断）⇒ 按 §0.12「需独立复核」处置：
> **工作树干净 + 未跟踪为空 + HEAD == REMOTE == `7dcbce4`** ⇒
> **12-22 那轮的 commit + push 真的落地了**（429 发生在**报告正文生成之后**）。
> ⇒ **本轮无需补做任何入库动作**，直接进入爬取。
> 📌 完整案例见 `references/crawl-state-2026-12-12.md` §三 ①。

---

## 七、待办

**无遗留。** 本轮已完成 SKILL.md 瘦身并入库。

> 💡 **下轮开局关注**：
> ① **字符预算**（93,469 / 100,000，余量 6,531）—— 已回到安全线，但仍需留意；
> ② **上游零变化已连续 21 次** —— 若某轮 sitemap 数变化，判据放宽到
>    「孤儿 > 0 **且** sitemap 数变化」（§0.16）；
> ③ **`check_url_forms.py` 的 VERDICT 行**仍是 DUAL —— 若上游再收紧，
>    按 §陷阱 43 **按 KB 分派**修复（姊妹库 `open.inexbot.com` 不受影响）；
> ④ **快照索引行的区间端点必须「磁盘上已存在」** —— 本轮一度把端点写成
>    `2026-12-23.md` 而文件尚未落盘 ⇒ 覆盖守卫的区间语义失效
>    （**两端都必须 `in snaps` 才展开区间**）⇒ **先落盘快照文件，再改索引行**。
