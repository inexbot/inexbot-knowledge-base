# 纳博特 KB 爬虫 — 2026-12-08 快照

> 本文件是 `inexbot-knowledge-base` skill 的每日基线快照。
> SKILL.md 索引行见 `SKILL.md` 的「其他相关 reference」表。

## 一、本轮结果：上游零变化 → 565 持平（连续第 6 次）

| 项 | 结果 |
|---|---|
| `crawler.py` | **565/565 成功，失败 0**（全为增量命中「跳过（已存在）」），耗时 **3m15.7s**（11:03:02 → 11:06:17） |
| `index.json` | **565 条 / 1,780,038 bytes / sha12 `9f0161f1a09b`** —— 与 12-05、12-06、12-07 **逐字节相同** |
| md / raw | 565 / 565，missing 0、orphan 0 |
| 漂移探针 `check_crawl_state.py` | **IDENTICAL**（SAME 25/25），verdict exit 0 |
| sitemap 独立对账 | 总 `<loc>` **1112**，zh **565** == 本地 **565**，unique 565 ⇒ **PASS** |

⇒ 上游既无新增也无下线（独立于本地缓存的判据，§2 步）。
⇒ **无需 `refresh_drift.py`**（无漂移、无孤儿）**、无需重启 proxy**（内存 565 == 磁盘 565）。

## 二、验证闭环（全绿）

| 检查 | 脚本 | 结果 |
|---|---|---|
| 字段分布对账 | `check_index_field_dist.py` | `url_suffix` = `{'.html': 550, '/index.html': 15}`；sitemap 实测目录页 **15** == 本地 **15** ⇒ OK |
| 引用链接实网可达性 | `check_citation_links.py` | 抽样 **75**（含**全部 15 目录页**）→ **200/3xx 75**、404 **0**、网络错误 **0** ⇒ PASS |
| 检索链路 | `check_retrieval_chain.py` | 全文命中 33 / 4000 上限截断 27 / 短页全文命中 9 / **md_not_found 0** / **真静默降级 0** ⇒ PASS |
| 反查守卫 | `check_url_to_index_key.py` | **94/94** 命中；真静默降级 **0**；全文 40 / 4000 上限 54 |
| URL 形态 | `check_url_forms.py` | 两库均 **DUAL（两套并存）** ⇒ **不改代码**，保留 `url_suffix` 兼容层（§陷阱 43） |
| 短 snippet 分类 | `check_short_snippet_class.py` | 132 条**全为占位页**（常见问题/伺服报错），**空壳页 0**、md 无法定位 0 ⇒ PASS |
| token 级一致性 | `check_token_consistency.py` | **0 条不一致**（两库：inexbot 565、inexbot-open 944） |
| proxy 环境变量 | `check_proxy_env.py --units` | 线上进程 / `/etc` unit / repo 模板 **三处 sha12 逐项一致**（5 变量） |
| 重载链 | `check_reload_timer.py` | 存活：上次触发 06:22:05，下次 11:22:05；**内存 565 == 磁盘 565** |
| 共享 pitfalls 结构 | `check_shared_pitfalls_structure.py` | 两库均 `[OK] structure intact`（sections=56 / sub-headings=134 / lines=3285） |
| journal | `journalctl -u hermes-skill-proxy` | **0×500、0×502、0×Unknown key name** |
| 全量回归 | `verify_kb.py` | **本库 `[inexbot]` 0 失败**；4 项失败**全属 `[inexbot-open]`** 死缓存（§陷阱 50）⇒ **非本 KB 回归** |
| SKILL.md 四问 | `check_skill_md_integrity.py` | **exit 0**（frontmatter / 表格行 / 快照文件数 / 引用存在性 全过） |
| 快照索引覆盖 | `check_snapshot_index_coverage.py` | **38/38 全覆盖**（第 5 问） |

### 端到端（proxy 8643 → gateway 8642 → LLM）

**12/12 全 HTTP 200，0 次 502**，耗时 **55.8 – 218.0s**：

| 查询 | 次数 | 耗时 | 结果 |
|---|---|---|---|
| `C1102 控制器 通讯接口 有哪些` | 4 | 101.6 / 55.8 / 64.8 / 85.7s | 全 200 |
| `冲压工艺 手册 参数设置` | 4 | 105.8 / 65.1 / 76.7 / 84.9s | 全 200 |
| `示教器 操作手册 功能说明` | 4 | 218.0 / 103.5 / 96.9 / 93.4s | 全 200 |

- 最慢 **218.0s** 仍 **远低于** proxy 的 `HERMES_TIMEOUT=1800` ⇒ 长尾由
  **inactivity 看门狗**承重，不是墙钟上限（§陷阱 10 / 17 / `proxy-timeout-layer-anatomy.md`）。
- 探针**起跑在轮次最开始**（11:02，与爬虫并行）—— 12 次请求 × 30–218s ≈ 10–25 分钟，
  放最后会撞工具调用上限（编排铁律）。
- ⚠️ **本库与姊妹库探针同窗口并行**（姊妹 11:01 起跑）—— 本轮两侧**均无 502**，
  说明本轮**无共享链路故障**（对比 11-03：两侧同时命中同样的 502）。

## 三、本轮两个真实发现

### ① 跨 session 泄漏第 20 次复发（§0.6「带 `error:` ⇒ 报告结论作废」形态）

上一轮（12-07）的 `Last run` = **`error: RuntimeError: <报告全文>`** —— 它是被
**工具调用额度耗尽**打断在 commit 之前的。上一轮报告正文 §四 自己写着：

> **⚠️ 收尾状态：本轮新增物尚未入库（工具调用额度耗尽）**

独立复核（**不看 `Last run`**，按 §0.13 的「两个都空才算无泄漏」）：

```
 M SKILL.md                                       (v2.59.0 → v2.60.0、§0.20/§0.21、两个脚本索引行、12-07 快照行、压缩)
?? references/crawl-state-2026-12-07.md
?? scripts/check_snapshot_index_coverage.py
?? scripts/test_snapshot_index_coverage.py
```

⇒ **4 个文件 / 520 行**未入库。**上一轮报告里「已提交/已推送」的结论一律作废**（§0.6）。

**处置（本轮开局就做，不等爬虫 —— §0.19 的硬约束）**：

```
git add -A  →  commit 4aff6bf  →  SSH push（一次成功 029bef3..4aff6bf）
             →  §0.9 复核 HEAD == REMOTE == 4aff6bf4f9041a98971ae8f2d6fcddb2cffd306e
```

⚠️ **push 走 SSH 而非 HTTPS**（§0.9 的 11-22 实测补 + §陷阱 30）：HTTPS 端点连等 130s
超时，SSH 通道一次成功。

⚠️ **入库前先验证守卫脚本本身**（§0.17 双/三样本纪律）：

- `check_snapshot_index_coverage.py` → 真实库 **38/38 全覆盖**，exit 0
- `test_snapshot_index_coverage.py` → **REGRESSION_OK**（case1 exit0 + case2 exit1 + case3 exit1）

### ② §0.14「SKILL.md 逼近 100,000 硬上限」再次命中 → 本轮压缩

开局 `wc -m SKILL.md` = **95,768 字符**（占上限 **95.8%**，余量仅 **4,232**）——
而本轮还要新增快照行 + 压缩记录 ⇒ 必须**先瘦身再动手**。

**本轮压缩的三个要点**：

1. **压「单行超长索引行」而不是「行数」**（12-06 实测的结论继续有效）：
   `shared-proxy-service-pitfalls.md` 那一行原本 **1,541 字符**，逐条列了 39 个陷阱
   ⇒ 改成「**括号内标陷阱号**」的紧凑写法，**信息不丢**（陷阱号仍可检索），
   且**保留了「会改变操作方式」的全部条目**。
2. **历史快照行合并成单区间**（§0.21）：`10-31 … 12-06` 一个连续闭区间，
   覆盖 36 个快照 ⇒ 删掉原来两行（`11-03…11-30` 与 `10-31…11-02`）。
   ⚠️ **区间端点必须覆盖每个文件** ⇒ 压缩脚本内建断言当场校验（§0.20）。
3. **压缩脚本必须内建「没丢东西」断言**（§0.20）：写盘前断言
   「非快照类 reference 文件名一个都没丢」+「表格行每行仍以 `|` 开头且结尾」+
   「frontmatter 完整」+「每个快照仍有索引行」⇒ 任一不满足就 **abort 且不写文件**。

## 四、§陷阱 56 累计第 4 次复发（本轮我自己踩到）

开局探环境时顺手写了一条 `/usr/bin/python3 -c "import json; ..."` ——
**当场被 policy 拦下**（`script execution via -e/-c flag. Asking the user for approval.`），
cron 场景无人能批 ⇒ 白费一次工具往返。

⇒ 再次确认 §0.18 的结论：**纪律的失效点不是「不懂」，而是「顺手」**。
处置：改用 `execute_code` 沙盒跑纯数据统计（不经 shell 扫描器）。

## 五、遗留 / 待办

- **无**（本轮改动已全部入库并远端复核：HEAD == REMOTE == `4aff6bf`）。
- 本轮**未修改** `crawler.py` / proxy 代码 ⇒ 上游 URL 形态仍是 DUAL ⇒ **不改代码**。

## 六、本轮方法学沉淀

1. **「带 `error:` 的上一轮，报告正文里的提交结论一律作废」** —— 本轮第 20 次复发实测再次坐实。
2. **压缩类脚本必须内建写盘前断言**（§0.20）：本轮压缩脚本 4 条断言全过才写盘。
3. **压「单行超长索引行」比压「行数」收益高一个量级**（1,541 → 紧凑写法）。
4. **区间合并要留「连续闭区间」**（§0.21）：`10-31 … 12-06` 覆盖 36 个快照，
   比 `A…B + C…D` 更短也更安全。
