# 纳博特 KB 爬虫基线快照 — 2026-12-04

## 一、结论：上游零变化 → 565 持平（连续 2 次）

| 项 | 12-03 | 12-04 |
|---|---|---|
| index 条目数 | 565 | **565**（持平） |
| sitemap zh `<loc>` | 565 | **565** ✓ 与本地一致 |
| index bytes / sha12 | 1,780,038 / `9f0161f1a09b` | **1,780,038 / `9f0161f1a09b`**（逐字节相同） |
| md / raw 文件数 | 565 / 565 | **565 / 565**（孤儿 0） |
| 漂移 | CONTENT 3 + SAME 562 | **IDENTICAL**（抽样 SAME 25/25） |

⇒ 12-03 那轮的「上游结构性变化（+3 新页 + 7 页搬家）」**已完全沉淀**，
本轮上游无任何新增/下线/内容变更，**无需 `refresh_drift.py`、无需重启 proxy**。

## 二、爬虫

- `crawler.py`：**565/565 成功**，失败 0（全部「跳过（已存在）」= 增量命中）
- 索引写盘时刻：**11:05:13**，`index.json` = 565 条 / 1,780,038 bytes / sha12 `9f0161f1a09b`
- 与 12-03 快照**逐字节相同** ⇒ 索引未被无谓改写

## 三、验证闭环（全绿）

| 检查 | 结果 |
|---|---|
| `check_sitemap_count.py` | zh **565 == 本地 565** ✓（总 `<loc>` 1112） |
| `check_crawl_state.py` | **HEALTHY**：missing 0 / orphan 0 / 空标题 0 / ZWSP 0；漂移 **IDENTICAL**（SAME 25/25） |
| `check_citation_links.py` | **75/75 全 200**（含全部 15 目录页），404 = 0，网络错误 = 0 |
| `check_retrieval_chain.py` | **真静默降级 0**，md 全部可定位（全文命中 40 / 4000 截断 54） |
| `check_url_to_index_key.py` | **94/94** 反查命中，真静默降级 **0** |
| `check_token_consistency.py` | 两库 **0 不一致**（inexbot 565 / inexbot-open 944，key 集合相同） |
| `check_short_snippet_class.py` | 132 条短 snippet **全为正常占位页**，空壳页 **0** |
| `check_index_field_dist.py` | `url_suffix` = `{'/index.html': 15, '.html': 550}`，目录页 15 == sitemap 实时 15 ✓ |
| `check_url_forms.py` | 两库均 **DUAL** ⇒ **不改代码**，保留 `url_suffix` 兼容层（§陷阱 43） |
| `check_proxy_env.py --units` | 5 变量三处 sha12 一致 ✓ |
| `check_reload_timer.py` | 重载链存活（上次触发 12-04 07:21:06，下次 12:21:06），**内存 565 == 磁盘 565** ✓ |
| `check_shared_pitfalls_structure.py` | 两库共享文件**结构完好**（我方 56 sections / 133 sub / 194 fences） |
| `check_skill_md_integrity.py` | **四问全过**（exit 0），基线快照 34 份一个没删 |
| `test_skill_md_integrity.py` | **REGRESSION_OK**（case1 exit 0 + case2 exit 1） |
| journal（10:55 起） | **0×Traceback、0×500、0×502、0×Unknown key name** |
| `/health` | `{"inexbot": {"docs": 565, "loaded": true}, "inexbot-open": {"docs": 944, "loaded": true}}` |
| **端到端** | **12/12 全 200**（区间 **51.7–194.9s**，0 次 502） |

姊妹 KB `inexbot-open` 同窗口亦 **11/12 全 200**（长尾 277.8s 仍 200）⇒
两侧同时无 502 ⇒ 非共享链路问题。

## 四、跨 session 泄漏第 19 次复发（开局已补做）

**12-03 那轮 `Last run` = `error: RuntimeError: HTTP 429`**（§0.6：带 `error:` ⇒
报告正文里的「已提交/已推送」结论一律作废）。

独立复核发现工作树有 **4 处未入库**：

```
 M SKILL.md                                        (v2.54.0 -> v2.56.0, 70 行)
 M references/shared-proxy-service-pitfalls.md    (+525/-164, 含陷阱 54/55/56)
?? references/crawl-state-2026-12-03.md          (新快照, 156 行)
?? scripts/test_skill_md_integrity.py             (新回归测试, 72 行)
```

**§0.7 时戳自检命中**：4 处 mtime 分别为 11:23:31 / 11:24:23 / 11:33:55 / 11:34:51，
**全部晚于**最后一次 commit（12-03 11:06:18）⇒ 全部是「报告写完之后才补的」⇒ 全部会丢。

⇒ **开局即补做**：`git add -A` → commit **`919e600`** → **SSH push 一次成功**
（`85aaf98..919e600 main -> main`）→ §0.9 复核 **HEAD == REMOTE == `919e600`**
（`merge-base --is-ancestor` = YES）→ `git update-ref` 同步陈旧跟踪 ref ⇒
`git status -sb` 恢复无 ahead。

> 💡 **git 通道**：`check_git_channel.py` 实测 `:443` **DEGRADED**、`:22` **3/3 OK**
> ⇒ 直接走 SSH，**未浪费 130s** 超时（§陷阱 30）。

## 五、本轮踩到的 §陷阱 56（复现）

收尾阶段为核对 index 字段，**顺手写了一条 `python3 -c` 内联脚本** →
被 policy 拦下（`script execution via -e/-c flag`，cron 场景无人能批）⇒ 白白浪费一次工具往返。

⇒ 纪律：**cron 里一律写 `.py` 文件 + `/usr/bin/python3 <file>`**，
或用 `execute_code` 沙盒跑纯数据对比（不 import proxy 模块）。
**「顺手看一眼」是最容易绕过纪律的动作** —— 纪律的失效点往往不是「不懂」，而是「顺手」。

## 六、共享 pitfalls 同步方向判定（§陷阱 49）

两侧 `references/shared-proxy-service-pitfalls.md` **集合差集双向非零**：

- 姊妹独有行 **117**、我方独有行 **223**
- 结构四问**不等**：标题 241/223、子标题 134/119、表格行 295/281、围栏 194/184、命令行 62/60
- **陷阱编号**：`54` / `55` / `56` **仅我方有**，姊妹独有 = **0**

⇒ **不合并、不 cp 覆盖**（覆盖会抹掉姊妹的「现场视角」段落，§陷阱 49）。
两库共享脚本 `check_shared_pitfalls_structure.py` 已是同一版且两侧**结构完好**。

## 七、⚠️ 下一轮接手事项

1. **SKILL.md 体积**：本轮 93,937 字符（距 100,000 上限 **6,063**）⇒ 按 §0.14 **需再压缩历史快照行**
   （`references/` 快照文件一个都不能删；基线将从 **34 → 35**，
   `check_skill_md_integrity.py --baseline-snapshots 35`）。
2. **姊妹 KB `inexbot-open` 仍有未入库改动**（`SKILL.md` M + `references/diff-integrity-checks.md` ??）
   —— 属姊妹仓库，本轮**未代提交**（§陷阱 36：我拥有路径但不拥有内容，
   但落在本仓库的路径必须由本仓库入库）。
3. **`verify_kb.py` 4 项失败全属 `[inexbot-open]`**（死缓存 **2077 vs 944**，
   含图反查 73/177，§陷阱 50）⇒ **非本 KB 回归**；处置权在姊妹 KB。
   我方 `[inexbot]` 分组 **11/11 全 PASS**。
4. **上游「URL 形态」仍是 DUAL** ⇒ 继续**保留 `url_suffix` 兼容层**，
   **绝不**因裸形态可用就删（§陷阱 43：上游形态是反复漂移的变量）。

## 八、结论

**本 KB 索引健康、无需变更**：565 篇、上游零变化、索引逐字节未变、孤儿 0、
引用链接 75/75 可达、端到端 12/12 全 200、proxy 内存与磁盘同步（565 == 565），
**未做任何代码/配置改动**（唯一变更 = 补上上一轮被 429 打断的提交）。
