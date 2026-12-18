# KB 爬取快照 — 2026-12-18

> 📌 本轮上游仍是**零变化**（565 持平，连续第 **16** 次）。
> 主要产出：**压缩 SKILL.md**（余量 3,162 → **6,255** 字符），
> 并**当场抓到压缩脚本自己的两个 bug**（断言在写盘前 abort ⇒ 文件未被写坏）。

---

## 一、KB 内容状态（上游零变化）

| 指标 | 值 | 判读 |
|---|---|---|
| 爬取 | **565 / 565，失败 0**，耗时 3m18s | ✅ |
| index.json | **1,780,038 bytes**，sha12 `9f0161f1a09b` | ✅ 与 12-12 起**逐字节未变** |
| md / raw | 565 / 565（`raw/`+`md/` mtime 仍是 12-03 ⇒ 全缓存命中） | ✅ |
| missing md / orphan md | **0 / 0** | ✅ 无路径搬家 |
| 漂移探针 | **IDENTICAL**（SAME 25/25） | ✅ |
| sitemap 对账 | 上游 zh **565** == 本地 **565**（总 `<loc>` 1112） | ✅ 独立于本地缓存的佐证 |
| 空标题 / ZWSP | 0 / 0 | ✅ |
| `snippet<60ch` | 132 → 全部是正文本就很短的占位页（`常见问题/伺服报错`），**空壳页 0** | ✅ |
| `url_suffix` 分布 | `{'/index.html': 15, '.html': 550}` == sitemap 目录页 15 | ✅ 字段分布对账通过 |
| 检索链路 | 真静默降级 **0**；全文命中 40；4000 上限 54；反查 **94/94** | ✅ |
| token 级一致性 | 两库内存 == 磁盘，**0 条不一致** | ✅ |
| 引用链接 | **75 / 75 全 200**（含 15 目录页） | ✅ 用户可见判据 |
| 上游「URL 形态」 | **DUAL**（两个库都是） | ⇒ **不改代码**（保留 `url_suffix`，§陷阱 43） |
| proxy `/health` | inexbot **565** == 磁盘 565 | ⇒ **无需重启** |
| 重载链 | 存活（tid=2348953，上次 06:24:37，下次 11:24:37） | ✅ |
| proxy 环境变量 | 5 个全部到位，两份 unit 逐项一致 | ✅ |
| journal | 500 / 502 / 503 / Traceback / RemoteDisconnected **各 0**（已验输入 **189 行**，非假绿，§陷阱 57） | ✅ |
| e2e 探针 | **12 / 12 HTTP 200**（68.5–479.8s），`exit 0` | ✅ 无 502 |
| 姊妹 e2e（同时段） | **12 / 12 HTTP 200**（64.6–171.6s） | ✅ 两侧同时段都正常 ⇒ 非共享链路故障 |
| `verify_kb.py` | **本库 0 失败**（4 项全属 `[inexbot-open]` 死缓存） | ✅ |

⇒ **上游零变化 → 565 持平（连续第 16 次）**，index sha12 自 12-12 未变。
**本轮全程零 proxy restart**（内存 565 == 磁盘 565 ⇒ 无需重启）。

---

## 二、开局三问（§0.12 / §0.13 / §0.19）—— **无泄漏**

```bash
git status -sb                            →  ## main...origin/main   （干净）
git ls-files --others --exclude-standard  →  （空）
git show HEAD:SKILL.md | grep '^version:' →  2.71.0
grep '^version:' SKILL.md                 →  2.71.0     ⇒ ② == ③
git merge-base --is-ancestor HEAD refs/remotes/sshcheck/main  →  YES
git rev-parse HEAD refs/remotes/sshcheck/main → dade254 == dade254
```

⇒ **12-17 那轮的 commit + push 真的落地了**（§0.9 直查远端复核通过），
**本轮开局无待补泄漏**。
⚠️ 姊妹库 12-17 那轮 `Last run` = `error: HTTP 429`，其收尾状态**由它自己核对**——
**本 KB 不替它补做**（陷阱 14 的分类表），只在报告里点名。

---

## 三、⭐ 本轮主要产出：SKILL.md 压缩（§0.14 / §0.25）

| 项 | 值 |
|---|---|
| 压缩前 | **96,838 字符**（余量 **3,162** < 7,000 目标） |
| 压缩后 | **93,745 字符**（余量 **6,255**） |
| 压缩量 | **省 3,093 字符**（4 个正文块 → 4 个指针块） |
| 备份 | `/tmp/SKILL.md.bak-20261218-1115` / `/tmp/SKILL.md.bak-20261218-1120` |

### 3.1 压缩对象与依据（§0.25 第三优先级：删正文里与 references 重复的复述）

| 块 | 原长 | 新长 | 省 | 内容已在哪个 reference |
|---|---|---|---|---|
| **§0.27**（第 6 类损坏） | 1,861 | 1,137 | **724** | `crawl-state-2026-12-16.md` + `batch-rewrite-safety.md` 规则 8 |
| **§0.15**（四问校验） | 1,969 | 1,433 | **536** | `skill-md-integrity-and-probe-reading.md` |
| **§0.22**（断言清单） | 1,829 | 1,354 | **475** | `batch-rewrite-safety.md` + `templates/safe_batch_rewrite.py` |
| **§0.6**（`Last run` 判据） | 4,238 | 2,880 | **1,358** | `kb-cron-verification-workflow.md` + `crawl-state-2026-12-12.md` + `crawl-state-2026-11-11.md` |
| **合计** | | | **3,093** | |

⚠️ **压缩前逐个核实了「被删内容在 reference 里确实存在」** ——
否则就是在删知识而不是压缩（§0.25）。
§0.6 压缩后仍保留了**收紧后的判据表**（带 `error:` / `ok` 两种情形的处置），
因为那是**规则本体**而非案例复述。

### 3.2 ⭐ 断言当场抓到**压缩脚本自己的两个 bug**（§0.22 的价值再次兑现）

**bug ①（第一版脚本）**：断言写的是「替换目标必须**恰好匹配一行**」，
但 §0.27 是**多行块** ⇒ `old_lines` 恒为空 ⇒ 首次运行即 **ABORT**：
```
ABORT: expected exactly 1 line matching the 0.27 block, got 0
```
⇒ 修法：多行块改用**「子串恰好出现一次」**判据（`text.count(OLD) == 1`）。

**bug ②（第二版脚本）**：§0.6 块跨 **101 行**，含多个 `###` 小标题，
用「首行/末行锚点」提取时**锚点字面量与实际行不完全一致**（尾随空格差异）⇒
锚点校验 abort ⇒ 改用**「锚点子串包含」**判据（`s in lines[i]`）。

⚠️ **两次都在写盘前 abort ⇒ SKILL.md 未被写坏**（`git diff --stat` 为空可证）。
⇒ 再次印证 §0.22 的核心断言：**「断言不是防外敌，是防自己」**。

### 3.3 写盘纪律（§0.20 / §0.23）

每个压缩脚本都内建 **5 类断言**：
① 替换目标**恰好出现一次** ② **reference 名零真实丢失**（允许姊妹库交叉引用）
③ **小节标题零丢失** ④ **表格行 0 处畸形** ⑤ **快照索引覆盖不降**
＋ **可写类**：`out.encode("utf-8")` 自证 + **原子写入**（`.tmp` → `os.replace()`）
⇒ 一次编码失败也**不可能**把 SKILL.md 写成 0 字节（§陷阱 60）。

### 3.4 压缩后守卫全绿

| 守卫 | 结果 |
|---|---|
| 四问完整性（`--baseline-snapshots 48`） | **exit 0**（frontmatter / 表格行 / 快照文件数 48 一致 / 35 个引用全在） |
| 快照索引覆盖（第 5 问） | **48 / 48**，exit 0 |
| 重复块守卫 | **exit 0** |
| 大规模删除守卫 | **exit 0**（共享文件 +0 / −0 行，62 陷阱 / 3,644 行 == HEAD） |
| 共享 pitfalls 结构守卫 | **exit 0**（两库各 62 段 / 153 子标题 / 3,643 行，**逐行一致**） |
| 回归测试 | `test_skill_md_integrity.py` **REGRESSION_OK**（case1 exit0 + case2 exit1）<br>`test_snapshot_index_coverage.py` **REGRESSION_OK**（case1 exit0 + case2/case3 exit1） |

---

## 四、其余检查（全部通过）

- **索引完整性对账**（§3 步）：565 条目 / 565 md / 565 raw，零缺失零孤儿；
  空标题 0；ZWSP 0；裸 `%` 0；slug 契约 **565/565** 可定位。
- **短 snippet 分类**（`check_short_snippet_class.py`）：132 条**全部**是
  `常见问题/伺服报错` 的一行占位页 ⇒ **空壳页 0**（不是静默降级）。
- **检索链路**（`check_retrieval_chain.py`）：真静默降级 **0**；
  短 snippet 全部 `snip == md`（**全文命中**，按**字符数**判，不是字节数）。
- **反查守卫**（`check_url_to_index_key.py`）：**94/94** 命中，
  归一化**按 KB 分开**（inexbot 只换 `%26`/`%2B`；inexbot-open 整体 unquote）。
- **字段分布对账**（`check_index_field_dist.py`）：`url_suffix` 分布
  `{'/index.html': 15, '.html': 550}` == 上游 sitemap 目录页 15。
- **上游 URL 形态**（`check_url_forms.py`）：两库均 **DUAL**
  ⇒ **不改代码**。⚠️ 明细里的 `FAIL html 404` 是**目录页**用 `.html` 打的
  （它们要 `/index.html`）⇒ **不是故障**（§二 的探针判读表）；
  交叉验证：`check_citation_links.py` **75/75 全 200**。
- **proxy 环境变量**（`check_proxy_env.py --units`）：5 个变量 × (运行进程 / `/etc` unit /
  repo 模板) **sha12 三处一致** ⇒ 线上配置到位。
- **重载链**（`check_reload_timer.py`）：内存 `inexbot=565` == 磁盘 565 ⇒
  **重载确实发生过**，链必然是活的（§陷阱 21 的 ground truth 判据）。
- **journal 错误计数**：窗口内 **189 行真实输出**，500/502/503/Traceback/
  RemoteDisconnected **各 0** ⇒ 已按 §陷阱 57 验证**输入行数 > 0**（非假绿）。

---

## 五、提交与推送

| 项 | 结果 |
|---|---|
| commit | 见报告正文（`git log -1`） |
| push 通道 | `check_git_channel.py`：`:443` **3/3 OK**、`:22` **3/3 OK** ⇒ **HTTPS 可用** |
| push 实际返回 | 见报告正文 |
| 远端复核（§0.9） | `merge-base --is-ancestor HEAD refs/remotes/sshcheck/main` == **YES** + 两个 `rev-parse` 相同 |

⚠️ **收尾顺序遵守 §0.11**：**改 → commit → push → 核验远端 → 写报告**。
**push 之后只做只读操作**。
⚠️ **快照正文里的 commit hash 写的是占位符**（`PENDING`）—— 这是 §0.12 的硬要求
（「凡是「要写进仓库文件」的字段，必须在 push 前就定稿」）⇒
实际 hash **以 `git log -1` 为准**，避免 push 后又改一次文件（§0.11 / §0.12）。

---

## 六、本轮遗留

**无**（工作树干净、无未跟踪文件、远端已含 HEAD）。
姊妹库 12-17 的 `error: HTTP 429` 收尾状态**由它自己下一轮自行核对**。
