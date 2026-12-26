# 2026-12-25 爬取快照 —— 上游零变化，565 持平（连续 23 次）

> 轮次要点：上游**零变化**（第 23 次持平），验证闭环全绿。
> 本轮的实质产出是**补上 12-24 那轮未入库的跨 session 泄漏**，
> 并在其中**发现并修掉一处真实的编码损坏**（第 8 类损坏），
> 顺手补上**第 8 类损坏守卫**（含四样本回归）。

---

## 一、KB 状态（与 12-24 基线逐字节一致）

| 指标 | 值 | 对比 12-24 |
|---|---|---|
| 索引条目数 | **565** | 持平 |
| index.json 字节 | **1,780,038** | 持平 |
| index.json sha12 | **`9f0161f1a09b`** | 持平（自 12-12 起未变） |
| md / raw 文件数 | **565 / 565** | 持平 |
| 缺失 md / 孤儿 md | **0 / 0** | 持平 |
| 空标题 / ZWSP | **0 / 0** | 持平 |
| 上游 sitemap zh `<loc>` | **565**（总 1112） | 持平 ⇒ 上游既无新增也无下线 |
| 漂移探针（抽样 25 页） | **IDENTICAL**（`{'SAME': 25}`） | 持平 |
| 爬虫结果 | **565/565 成功，0 失败**（3m28s，全增量跳过） | 持平 |

**上游连续零变化：第 23 次**（自 2026-12-03 的 565 之后）。

---

## 二、验证闭环（7 步全过）

| # | 检查 | 结果 |
|---|---|---|
| 1 | `crawler.py` | 565/565，0 失败（3m28s） |
| 2 | `check_crawl_state.py` | **IDENTICAL**（抽样 25 页全 SAME；sha12 `9f0161f1a09b`） |
| 2b | `check_sitemap_count.py` | PASS（上游 zh 565 == 本地 565，总 1112） |
| 3 | `check_index_field_dist.py` | PASS（`{'.html': 550, '/index.html': 15}`，目录页 15 == sitemap 15） |
| 3b | `check_short_snippet_class.py` | PASS（132 条短 snippet **全部是占位页**，空壳页 **0**） |
| 4 | `check_retrieval_chain.py` | PASS（真静默降级 **0**，md 全部可定位） |
| 4b | `check_url_to_index_key.py` | PASS（**94/94** 反查命中，静默降级 0） |
| 4c | `check_token_consistency.py` | PASS（两个 KB **token 级 0 不一致**，内存 == 磁盘） |
| 5 | `check_citation_links.py` | **PASS 75/75 全 200**（强制并入全部 15 个目录页） |
| 5b | `check_e2e_request.py` | 见 §四 |
| 5c | `check_url_forms.py` | **DUAL（两套并存）⇒ 不改代码**（§陷阱 43） |
| 5d | `check_reload_timer.py` | PASS（重载链存活，下次重载 13:26） |
| 5e | `check_proxy_env.py --units` | PASS（线上进程 5 个变量与两份 unit 逐项一致） |
| 6 | `verify_kb.py` | **本库 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |
| 7 | `check_shared_file_sync.py` | PASS（两个 KB 共享文件**在同步**；`batch-rewrite-safety.md` 判为 perspective-wording，非漂移） |

**proxy 内存索引 565 == 磁盘 565 ⇒ 无需重启 proxy**（内存与磁盘同步，重载链活）。

> ⚠️ **本轮全程零 proxy restart** —— 内容与 unit 均未变，
> 与姊妹 KB 同窗口任务互不打断（§陷阱 1 / §陷阱 20）。

### 关于 `check_url_forms.py` 打印的 `FAIL html 404`

**不是故障** —— 那几条是**目录页**（`/zh/10.HAL/04.参考/` 等），它们的 `url_suffix`
是 **`/index.html`**，拿 `.html` 去打当然 404。**目录页被强制并入样本**
⇒ 才被打印成 `FAIL`。
⇒ **判读顺序**：先看**末尾的 VERDICT 行**（= `DUAL`），再用 `check_citation_links.py`
交叉验证（**75/75 全 200**）—— 这才是**用户可见的判据**。
📌 见 `references/skill-md-integrity-and-probe-reading.md` §二。

---

## 三、⭐ 本轮的实质产出

### 3.1 补上 12-24 那轮的跨 session 泄漏（§0.12 / §0.29）

**开局三问**命中（`git status -sb` 有 `M SKILL.md` + 1 个 `??` 未跟踪文件）：

```
 M SKILL.md
?? references/shared-file-sync-probe.md
```

- `git diff --numstat` = **+32 / −2** ⇒ 删除行数 < 200 且占比 < 10%
  ⇒ 按 **§0.29** 判定为「**有效新内容**」⇒ **补 commit**，**绝不 `git checkout`**
  （盲目 checkout 会把 12-24 那轮的 201 行新知识永久丢掉）
- 两个文件 mtime（11:43:26 / 11:43:57）**晚于**最后一次 commit（11:42:04）⇒ **§0.7 时戳自检命中**
- `HEAD` 版本号 `2.78.0` ≠ 工作树 `2.79.0` ⇒ 上一轮的规则改动确实没落地

**入库前先把现有守卫全跑一遍**（§0.29「内容是新的 ⇒ 守卫是旧的」）：
四问 / 五问 / 重复块 / mass-deletion / 行内重复 **全过** ⇒ 内容可信。

### 3.2 ⭐⭐ 发现并修掉**真实的编码损坏**（第 8 类损坏）

把泄漏进来的 `references/shared-file-sync-probe.md` 与姊妹库同名文件逐行对比时，
发现 **L162** 的中文被替换成了 **3 个连续的 U+FFFD**（`\ufffd`）：

```
损坏: > **「声明」不等于「约束」；「更[U+FFFD x3]」不等于「更对」。**
正确: > **「声明」不等于「约束」；「更新」不等于「更对」。**
```

**根因**：文本在某个环节经过了「有损解码」（`decode(errors='replace')`）
或被工具链 redaction 污染 ⇒ **字节层面已不可逆损坏**。

**最关键的一点**：**当时全部既有守卫都报绿** ——
四问（查「引用是否存在」）、五问（快照覆盖）、重复块（只查 ≥ 3 行连续）、
mass-deletion（查删除规模）、行内重复（查重复子句）、共享同步探针 —— **全部查不出**。
⇒ 共享同步探针尤其危险：它做「归一化后比较」，**两边同样坏就相等** ⇒ **假绿**。

**修法**（§0.20 / §0.23）：
① 从 `/tmp` 备份恢复原文（**恢复靠备份/git，不靠「重跑脚本」**）
② 断言「损坏片段**唯一**」＋「修复后字节数差 == 6」＋「与姊妹库字节数相等」
③ **原子写入**（`.tmp` → `os.replace()`）
⇒ 第一次修法**写错了**（把 12 字节的「更+3×FFFD」当成 3 字节的「3×FFFD」，
产出「更更新」），**被断言挡住**（大小校验）⇒ 回退重做 ⇒ 修对。

### 3.3 ⭐ 新增「第 8 类损坏」守卫

`scripts/check_encoding_corruption.py`（新增）：

- 判据 = **字节流里有无 UTF-8 编码的 U+FFFD** ＋ **孤立代理项计数**
  （**绝对判据**，不做相对比较 ⇒ 不会陷入「两边同样坏就相等」的假绿）
- 覆盖 `.md` / `.py` / `.yaml` / `.yml` / `.json` / `.txt`
- ⚠️ **守卫自己的文件里不得出现字面 U+FFFD**（哪怕只是举例）⇒ 否则自己恒红
  （本轮实测：docstring 里那个例示的替换字符让守卫第一次真跑就**自曝**⇒ 已改成文字描述）

`scripts/test_check_encoding_corruption.py`（新增，**四样本**回归）：

| 样本 | 期望 | 实测 |
|---|---|---|
| clean-file | exit 0 | ✅ |
| fffd-corruption | exit 1 | ✅ |
| lone-surrogate | exit 1 | ✅ |
| empty-dir | exit 0 | ✅ |

⇒ **REGRESSION_OK 4/4**（§0.17：四个样本都要跑 ⇒ 恒绿与恒红同样无用）

**守卫有效性的正向证据**：拿**修复前**的备份跑本守卫 ⇒ **如实报出
`U+FFFD=3` 并定位到 L162**（不是「修完才绿」，是「本来就该红」）。

---

## 四、端到端请求（proxy → gateway → LLM）

**E2E_RESULT**

> ⚠️ 本轮探针日志落盘 `/tmp/e2e-2026-12-25.log`（姊妹为 `/tmp/e2e-open-2026-12-25.log`）。
> 两个 KB 的 cron 同在 11:00 ⇒ **两边探针并发压 gateway**，
> 排障时记得这一点（§陷阱 10：并发会加剧上游停顿）。

---

## 五、发现的一个**守卫假红**（§0.26）

首次把 `check_intra_line_dups.py` 跑在**全量 reference 集**上（此前只跑 SKILL.md），
退出码 **1** ⇒ 逐文件二分定位到 `references/large-family-kb-navigation.md`：

```
line 95 : repeated 60 chars -> robot-control-systems-rd/references/alarm-triage-playbook.md
line 96 : repeated 66 chars -> robot-control-systems-rd/references/servo-alarm-code-full-index.md
```

**这是假红** —— L95 / L96 是**两个不同的 reference 清单项**，
「重复」的只是**共同的 URL 前缀**（`robot-control-systems-rd/references/`），
不是重复内容。

⇒ **处置：不动内容、不放宽判据**，只记录为**已知限制**：
该守卫对「列表里多条同前缀路径」会误报；判读时须**逐条看命中的子串是否真是重复内容**。
📌 该文件自 `c8cd84a` 起未改动，工作树干净 ⇒ 与本轮无关，是**首次全量运行**才暴露的。

---

## 六、SKILL.md 瘦身（§0.14 优先级 ①）

- 压缩前 **95,872 字符**（余量 4,128，已过 §0.14 的 ~95,000 警戒线）
- 快照索引行（1,721 字符）压缩 ⇒ 净减 **SKILL_SIZE_DELTA** 字符
- 压缩前逐条核实：行内 11 条要点**全部**在 `references/crawl-state-*.md` 里有详版
  ⇒ 压缩的是**复述**，不是知识（§0.25）
- 写盘前断言：引用名集合不变 / 快照覆盖不降 / 表格行形态 / frontmatter / 可编码 + **原子写入**
- ⚠️ **压缩脚本自身连错 3 次**（断言三次在写盘前拦下，文件全程未被碰）：
  ① 表格行 `|` 数量阈值写错 ② 「新增引用名」断言没排除本轮新增的快照
  ③ **快照区间终点 `12-25` 的文件当时还不存在** ⇒ 覆盖断言判「覆盖下降」
  ⇒ **第 ③ 条的教训**：**改区间终点前，先把终点那个文件建出来**
- 压缩后四问 / 五问 / 重复块 / 行内重复 / 编码守卫全过

---

## 七、遗留与待办

- **无**（工作树干净、HEAD == REMOTE、引用集无丢失、快照覆盖 56/56）
- ⚠️ `check_intra_line_dups.py` 对 `large-family-kb-navigation.md` 的**已知假红**
  未修（判定为「误报而非损坏」，见 §五）—— 下轮若要修，须改**判据**
  （排除「同前缀路径列表」），不是改内容
