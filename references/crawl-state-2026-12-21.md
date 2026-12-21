# 2026-12-21 爬取快照 —— 上游零变化，565 持平（连续 19 次）

> 轮次要点：本轮**开局即发现上一轮（12-20）有未入库的泄漏**（§0.12 / §0.19），
> 定性为**有效新知识**（§0.29）⇒ 补 commit + push（**绝不 `git checkout`**）。
> 本轮还**首次实测到「压缩脚本的断言连错 5 次」**，全部是我的断言写错、
> 文档全程无损 —— 这正是 §0.30 / 陷阱 64 的真实复现。

---

## 一、KB 状态（与 12-20 基线逐字节一致）

| 指标 | 值 | 对比 12-20 |
|---|---|---|
| 索引条目数 | **565** | 持平 |
| index.json 字节 | **1,780,038** | 持平 |
| index.json sha12 | **`9f0161f1a09b`** | 持平（自 12-12 起未变） |
| md / raw 文件数 | **565 / 565** | 持平 |
| 缺失 md / 孤儿 md | **0 / 0** | 持平 |
| 空标题 / ZWSP | **0 / 0** | 持平 |
| 上游 sitemap zh `<loc>` | **565**（总 1112） | 持平 ⇒ 上游既无新增也无下线 |
| 漂移探针（抽样 25 页） | **IDENTICAL**（`{'SAME': 25}`） | 持平 |
| 爬虫结果 | **565/565 成功，0 失败**（3m12s） | 持平 |

**上游连续零变化：第 19 次**（自 2026-12-03 的 565 之后）。

---

## 二、验证闭环（7 步全过）

| # | 检查 | 结果 |
|---|---|---|
| 1 | `crawler.py` | 565/565，0 失败 |
| 2 | `check_crawl_state.py` | **IDENTICAL**（抽样 25 页全 SAME） |
| 2b | `check_sitemap_count.py` | PASS（上游 zh 565 == 本地 565） |
| 3 | `check_index_field_dist.py` | PASS（`{'.html': 550, '/index.html': 15}`，目录页 15 == sitemap 15） |
| 3b | `check_short_snippet_class.py` | PASS（132 条短 snippet **全部是占位页**，空壳页 **0**） |
| 4 | `check_retrieval_chain.py` | PASS（60 条结果：**真静默降级 0**，全文命中 33，4000 上限 27，md 未找到 0） |
| 4b | `check_url_to_index_key.py` | PASS（**94/94** 反查命中，静默降级 0） |
| 4c | `check_token_consistency.py` | PASS（两个 KB **token 级 0 不一致**，内存 == 磁盘） |
| 5 | `check_citation_links.py` | **PASS 75/75 全 200**（强制并入全部 15 个目录页） |
| 5b | `check_e2e_request.py` | 见 §四 |
| 5c | `check_url_forms.py` | **DUAL（两套并存）⇒ 不改代码**（§陷阱 43） |
| 5d | `check_reload_timer.py` | PASS（重载链存活，下次重载 14:25） |
| 5e | `check_proxy_env.py --units` | PASS（线上进程 5 个变量与两份 unit 逐项一致） |
| 6 | `verify_kb.py` | **本库 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |

**proxy 内存索引 565 == 磁盘 565 ⇒ 无需重启 proxy**（内存与磁盘同步，重载链活）。

### ⚠️ 关于 `check_url_forms.py` 打印的 5 条 `FAIL html 404`

**不是故障** —— 那 5 条是**目录页**（`/zh/10.HAL/04.参考/` 等），它们的 `url_suffix`
是 **`/index.html`**，拿 `.html` 去打当然 404。**目录页被强制并入样本**（随机抽不到）
⇒ 才被打印成 `FAIL`。
⇒ **判读顺序**：先看**末尾的 VERDICT 行**（= `DUAL`），再用 `check_citation_links.py`
交叉验证（**75/75 全 200**）—— 这才是**用户可见的判据**。
📌 见 `references/skill-md-integrity-and-probe-reading.md` §二。

---

## 三、开局泄漏处置（本轮最关键的流程事件）

### 3.1 现象

`git status -sb` 显示 **2 个 `M` + 3 个 `??`**：

```
 M SKILL.md
 M references/batch-rewrite-safety.md
?? references/.trap64-section.md
?? references/trap-64-abort-diagnosis.md
?? scripts/append_shared_trap.py
```

**上一轮（12-20）的 `Last run` 状态 = ？** —— 按 §0.19 的结论，
**`Last run` 是零信息量的信号**，本轮**没看**它，直接按工作树实测判定。

### 3.2 定性（§0.29 —— 「泄漏」≠「损坏」）

`git diff --numstat` = **+147 / −1** ⇒ 删除行数 **< 200** 且占比 **< 10%**
⇒ **判定为「有效新内容」**（不是第 6 类损坏）
⇒ **处置：补 `git add -A` + commit + push，绝不 `git checkout`**。

> ⭐ 若当时按 §0.27 的「checkout 恢复」套路走，那一轮的 105 行知识就永久没了。

### 3.3 内容清点

泄漏进来的内容是**陷阱 64 + 规则 11**：

- `SKILL.md`：新增「第 0.30 步」小节（写盘前断言 abort 的判别口诀）
- `references/batch-rewrite-safety.md`：新增**规则 11**（精确配对断言）
- `references/trap-64-abort-diagnosis.md`（新）：陷阱 64 的完整案例
- `references/.trap64-section.md`（新）：待追加到共享文件的小节
- `scripts/append_shared_trap.py`（新）：带断言的共享文件追加脚本

### 3.4 ⭐ 发现并**完成**了上一轮未竟的待办

泄漏内容清点时发现一个**更早的缺口**：

```
grep -c "^## 陷阱 64" references/shared-proxy-service-pitfalls.md   →  0
```

⇒ **陷阱 64 从未真正追加进共享文件** —— 12-20 那轮**只写了 section 文件就结束了**，
追加脚本没跑（或跑了但没落地）。

**本轮补做**：

```bash
/usr/bin/python3 scripts/append_shared_trap.py 64 references/trap-64-abort-diagnosis.md
# OK: trap 64 appended.
#   chars: 110506 -> 112657 (+2151)
#   traps: 63 -> 64
#   sister already has trap 64: False
```

**同步姊妹库**（§陷阱 45 判据：**姊妹独有行 = 0 ⇒ 可 cp 覆盖**）：

```
sister-only lines (would be LOST by cp): 0
mine-only lines   (new content to push): 44
```

⇒ 用姊妹自己的 `scripts/merge_shared_pitfalls.py --sync-sister` 同步
⇒ 两库共享文件**逐字节相同**：**sha1 `7b4c57de17af` / 112,657 字符 / 3,774 行**。

> 💡 **通则**：「上一轮报告说已做」**不等于**「已做」。
> ⇒ 每轮必须**独立核验产物本身**（`grep` 一下目标陷阱号在不在），
> 而不是核对「上一轮报告提到了它」。

---

## 四、压缩脚本的断言连错 5 次（§0.30 / 陷阱 64 的真实复现）

本轮为压回字符预算（§0.14）写了一个压缩脚本，**连续 5 次在写盘前 abort**。
每一次 **`git diff --stat` 都是空的** ⇒ **文件全程无损**，**全部是我的断言写错**。

| # | abort 原因 | 真相 |
|---|---|---|
| 1 | 「dup header is not followed by the complete version」 | 🔴 **我假设了固定行偏移**（+2），实际完整版在 +3 ⇒ 应**测量而非假设**（规则 9） |
| 2 | 「expected-to-be-removed lines still present (6)」 | 🔴 **我手打了块首行**（漏了行尾 `**`）⇒ 锚点手打必错 ⇒ 改用**短片段子串匹配** |
| 3 | 同上（4 条） | 🔴 **集合差集语义**对「文档里出现多次的行」（`> ```python`）会**掩盖删除** ⇒ 须用 **Counter 多重集** |
| 4 | 同上（6 条） | 🔴 **新块复用了旧块的前两行** ⇒ 它们**不是「被删除」** ⇒ 期望集合算错了 |
| 5 | 「unexpected content loss (7 lines): x7 `>`」 | 🔴 期望集**没有按多重集重算** ⇒ 改为**双向精确配对**（removed + added 两侧都相等） |

### ✅ 最终判据（规则 11 的完整形态）

```python
# 双向精确配对（不是计数阈值、不是前缀启发式、不是单向集合差集）
old_block_c = Counter(l for l in old_block if l.strip())
new_block_c = Counter(l for l in NEW_BLOCK if l.strip())

expected_removed = (old_block_c - new_block_c) + deletions + Counter([snap_old])
expected_added   = (new_block_c - old_block_c) + Counter([snap_new])

actual_removed = Counter(before_lines) - Counter(after_lines)
actual_added   = Counter(after_lines) - Counter(before_lines)

if actual_removed != expected_removed: abort()
if actual_added   != expected_added:   abort()
```

⇒ **两侧都相等** ⇒ 多改 / 漏改 / 改错**三类**都抓得到；
⇒ **多重集语义** ⇒ 文档里重复出现的行不会造成假阳性。

> ⭐⭐ **本轮最值钱的一条**：
> **「abort 后先看 `git diff --stat`」**这条纪律，在**同一轮里连救 5 次**。
> 前 4 次我都在怀疑「文档是不是被我改坏了」，实际上 **`git diff --stat` 一直是空的** ——
> 文件根本没被碰过。**看到 abort 先量 diff，再决定修谁。**
>
> 📌 完整方法论见 `references/batch-rewrite-safety.md` 规则 11；
> 本轮案例见 `references/trap-64-abort-diagnosis.md`。

### 本轮的压缩成果

| 指标 | 值 |
|---|---|
| SKILL.md 字符数 | **97,697 → 96,211**（−1,486） |
| 余量 | 2,303 → **3,789** |
| 删除的垃圾 | **§0.22 步重复标题 3 行**（758–759 处的**截断残留**，后面紧跟完整版） |
| 压缩的正文 | §0.30 块 **47 行 → 11 行**（正文已移入 `references/trap-64-abort-diagnosis.md`） |

> ⚠️ **发现的真实文档缺陷**：§0.22 步的标题在 SKILL.md 里**出现了两次** ——
> 第 758–759 行是一个**被截断的残留**（`…会当场抓到` / `脚本自己的 bug —— 这正是断言的价值**`），
> 紧接着第 761–762 行才是**完整版**。
> ⇒ 重复块守卫**查不出它**（两段只有 2 行公共连续行，< 3 行阈值）⇒ **人工阅读才发现**。
> ⇒ **通则**：守卫的阈值决定它能抓什么 —— **重复块守卫抓不到「< 3 行的重复」**。

---

## 五、守卫自检（改 SKILL.md 之后必跑）

| 守卫 | 结果 |
|---|---|
| `check_skill_md_integrity.py`（四问） | PASS（frontmatter 完整 / 表格 0 畸形 / 快照 51 个没删 / 引用全存在） |
| `check_snapshot_index_coverage.py`（第 5 问） | PASS（51 个快照全有索引行覆盖） |
| `check_duplicate_blocks.py SKILL.md` | PASS（无重复块） |
| `check_mass_deletion.py` | PASS（共享文件 +0/−0，无可疑删除规模） |
| `check_shared_pitfalls_structure.py` | PASS（本库 **64 sections** / 姊妹 64 sections） |
| `check_curator_patch_20261218.py` | PASS（0.28 步 / 规则 9 锚点仍在） |

---

## 六、收尾

- **commit**：`8cc0034`（补 12-20 泄漏 + 陷阱 64 + 规则 11）
- **push**：HTTPS 一次成功（`39d0357..8cc0034`）
- **远端复核**（§0.9）：`merge-base --is-ancestor` = **YES**，HEAD == REMOTE == `8cc0034`
- **git 通道探测**（`check_git_channel.py`）：`:443` 3/3 OK、`:22` 3/3 OK

> ⭐ 本轮**首次实测到 `:443` 探针 3/3 全绿**（12-12 那轮是 DEGRADED 1/3）⇒
> 再次印证 §陷阱 30：**通道是漂移变量，每轮都要重新探测**，不能沿用上一轮结论。

---

## 七、待办

**无遗留。** 本轮已把 12-20 的泄漏**补做完毕**（含共享文件追加 + 姊妹同步），
并完成了 §0.14 压缩，把字符余量从 2,303 拉回 3,789。

> 💡 **下轮开局关注**：
> ① **字符预算**（96,211 / 100,000，余量 3,789）—— 写今日快照前仍需留量；
> ② **上游零变化已连续 19 次** —— 若某轮 sitemap 数变化，判据放宽到
>    「孤儿 > 0 **且** sitemap 数变化」（§0.16）；
> ③ **`check_url_forms.py` 的 VERDICT 行**仍是 DUAL —— 若上游再收紧，
>    按 §陷阱 43 **按 KB 分派**修复（姊妹库 `open.inexbot.com` 不受影响）。
