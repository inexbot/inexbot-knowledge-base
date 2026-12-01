# 本 KB 基线快照 — 2026-12-01

> 📌 本 KB = `inexbot`（doc.inexbot.com）。姊妹 KB `inexbot-open` 的结论见姊妹 skill。

## 一、爬取结果

| 项 | 值 |
|---|---|
| 爬取页数 | **562 / 562**（失败 0） |
| 耗时 | 4:00 |
| 本轮网络抓取 | **0 次**（全部命中 raw 缓存，增量跳过） |
| md / raw 文件数 | 562 / 562（missing 0、orphan 0） |
| index.json | **1,764,667 bytes**，sha12 `3e710a359b8e` |
| 字节比对 | **与 11-29 / 11-30 逐字节相同**（`cmp` 证实 BYTE_IDENTICAL） |
| 页面数走势 | **562 持平（连续 40 次）** |

## 二、漂移与上游对账

| 探针 | 结果 |
|---|---|
| `check_crawl_state.py` | **HEALTHY / IDENTICAL**（抽样 25 页 → SAME 25/25，连 IMG_ONLY 都没有） |
| `check_sitemap_count.py` | **PASS** — upstream zh `<loc>` **562** == 本地 562（total loc 1109，zh unique 562） |
| `check_index_field_dist.py` | **PASS** — `url_suffix` 分布 `{'.html': 547, '/index.html': 15}`；目录页 15 == sitemap 实时交叉核对 15 |
| `check_crawl_state.py` 重建后复跑 | index 仍为 1,764,667 / `3e710a359b8e`（`url_suffix` 未被抹掉，§陷阱 51 无回归） |

> ⭐ **上游零变化** —— 本轮无新增页、无下线页、无正文变更。

## 三、检索链路与引用链接

| 探针 | 结果 |
|---|---|
| `check_url_to_index_key.py` | **94/94** 反查命中；**真静默降级 0**（全文命中 39、命中 4000 上限 55、no-md 0） |
| `check_retrieval_chain.py` | **PASS** — 无真静默降级，md 全部可定位（over_4000 = 0） |
| `check_short_snippet_class.py` | **PASS** — 短 snippet 132 条**全部**是「常见问题/伺服报错」占位页；**空壳页 0** |
| `check_citation_links.py` | **PASS — 75/75 全 200**（含全部 **15** 条目录页强制并入样本） |
| `check_token_consistency.py` | **PASS** — 两个 KB 均 **0** 条 token 级不一致（inexbot 562/562、inexbot-open 944/944，key 集合相同） |

## 四、proxy 服务面

| 探针 | 结果 |
|---|---|
| `check_proxy_env.py --units` | **exit 0** — 5 个环境变量在线上进程 / `/etc` unit / repo 模板**三处 sha12 逐项一致** |
| `check_reload_timer.py` | **PASS** — 重载链存活（定时器 tid=2132036，上次触发 12-01 07:07:32，下次 12:07:32）；**内存 562 == 磁盘 562** |
| `/health` | `{"status":"ok","inexbot":{"docs":562,"loaded":true},"inexbot-open":{"docs":944,...}}` |
| journal（按 proxy 进程启动时间 11-20 11:04:53 切片） | **0×500、0×502、0×Unknown key name、0×Traceback** |

## 五、上游「URL 形态」探测（§陷阱 43，每轮必跑）

| KB | 形态 | 抽样结果 |
|---|---|---|
| `inexbot` | **DUAL（两套并存）** | bare **42/42**、`.html` **27/27**、`/index.html` **15/15**；硬失败 0、网络错误 0 |
| `inexbot-open` | **DUAL** | bare **30/30**；`.html` 25/30（5 条目录页 404 属姊妹 KB 自身形态，非本 KB 范围） |

⇒ **处置：形态放宽 ⇒ 不改代码** —— 保留 `url_suffix` 兼容层。
**绝不**因「裸形态现在能用」就删掉 `url_suffix`（上游一周内切过两次且方向相反，§陷阱 43）。

## 六、端到端（proxy → gateway → LLM）

| 探针 | 结果 |
|---|---|
| `check_e2e_request.py`（本 KB） | **12/12 全 200**，区间 **42.1–167.3s**，0 次 502/500 |
| 姊妹 KB 同窗口（`/tmp/e2e-open-20261201.log`） | **12/12 全 200**，区间 **40.6–136.6s** |
| gateway 日志当日 5xx 计数 | **0** |

明细：C1102×4（123.1 / 64.5 / 72.8 / 42.1s）、冲压工艺×4（81.6 / 92.1 / 40.7 / 47.4s）、
示教器×4（167.3 / 72.7 / 102.3 / 101.6s）—— **全部 HTTP 200**。

⇒ **两侧同窗口全绿** ⇒ 若后续出现 502，是**共享链路**问题，**不是某个 KB 的内容问题**。

## 七、本轮发现与处置

### ⭐ 跨 session 泄漏第 **16** 次复发（§0.7 时戳自检命中）

11-30 那轮 `Last run` = **`ok`**（**没被打断**，无 `error:`），
但工作树有 **1 文件 144 行**未入库：

```
 M references/shared-proxy-service-pitfalls.md   (+144, 陷阱 52 + 陷阱 53)
```

mtime **11:26:30** **晚于** 最后一次 commit **11:25:06** ⇒ §0.7 时戳自检命中。

⇒ **开局即补做**：`git add -A` → commit `b4c37e9` → **SSH push 一次成功**（`c1c6c77..b4c37e9`）
→ §0.9 复核 **HEAD == REMOTE == `b4c37e9c33aca1073113a5cd1e4e10758ba7d347`**（`merge-base --is-ancestor` = YES）
→ `git update-ref refs/remotes/origin/main` 同步陈旧跟踪 ref（`git status -sb` 恢复无 ahead）。

> ⚠️ **§0.12 的判据本轮再次验证有效**：上一轮 `Last run` = `ok` 时，
> 「版本号一致」**不代表**没泄漏 —— 泄漏发生在 `references/` 下，SKILL.md 本身一字未改。

### ⭐ HTTPS :443 DEGRADED ⇒ push 全程走 SSH

`check_git_channel.py`：`:443` 3 次尝试 **1 OK / 2 TimeoutError** ⇒ **DEGRADED**；
`:22` 3/3 OK ⇒ 直接走 SSH，**一次成功，未重试**（不浪费 130s 超时，§陷阱 30）。

### ⭐ SKILL.md 顶破 100,000 字符上限 ⇒ 已瘦身（陷阱 53 的「本库侧复发」）

本轮开局实测 **`SKILL.md` = 101,729 字符** > 100,000 ⇒
`skill_manage patch` 会被直接拒（**动手之前就失败**）。

**根因**（陷阱 53 已指出）：「其他相关 reference」表格里**每轮追加一条 500–1500 字符的快照行，
历史快照行从不清理** ⇒ 表格单调增长 ⇒ 必然顶破。

**处置（按陷阱 53 ②③）**：把 **11-03 ~ 11-27 共 25 轮**的快照行**压成 3 行区间摘要**
（保留 11-28 / 11-29 / 11-30 三条详细行不动）⇒
**101,729 → 87,139 字符**（省 14,590），**回到上限以下、留出 ~13k 余量**。
压缩后校验：frontmatter 完整、**表格行 0 处畸形**、
`crawl-state-*.md` **31 个文件全部仍在磁盘上**（压缩只动表格描述行，**不删任何 reference 文件**）。

> 💡 **通则**：**文件大小上限不是「最后才管」的事** —— 顶破时你会失去写权限，
> 而那正是你最需要写的时候。⇒ 每轮顺手跑一次 `wc -m SKILL.md`。

### ⭐ 共享 pitfalls 两侧差异：视角措辞，**不合并**（§陷阱 49）

本轮工作树的 `shared-proxy-service-pitfalls.md`（sha12 `563791305aed`）与姊妹 KB 工作树
（sha12 `5b884bc4532f`）**不同**。逐行 diff 实测**仅 20 行、3 处 hunk**，全部是**视角措辞**：

| 我方（本库侧） | 姊妹（同步版） |
|---|---|
| `本条由本 KB（inexbot）在 2026-11-30 实测并写入。` | `本条由姊妹 KB（inexbot）在 2026-11-30 实测并写入，本库同步。` |
| `### 现场（2026-11-30，本库侧）` | `### 现场（2026-11-30，姊妹 KB inexbot 那一侧）` |
| 陷阱 53 归因句两行 vs 一行 | 同义改写 |

**结构比对四问全等**：sections **55 / 55**、sub-headings **118 / 118**、
表格行 **277 / 277**、围栏代码块 **184 / 184**；陷阱编号集合**完全相同**（1–53，无缺、无重）；
无重复 H2。⇒ **不合并**（覆盖会破坏对方语境；视角差异是刻意设计，强行统一会丢掉「谁踩的坑」）。

> 姊妹已于 11-30 自行提交（`4a6fd4d`）traps 52/53 的姊妹视角版本；
> 我方保留本库视角版本 —— **两侧各自入库，不 cp 覆盖**。
> ⭐ 共享**脚本**侧仍逐字节相同：`check_shared_pitfalls_structure.py` `8a8bfd76d0e7`、
> `test_shared_pitfalls_structure.py` `82df3259c277`、`check_url_forms.py` `78d70139e6a8`。

### ⭐ 共享 pitfalls 结构自检 PASS

`check_shared_pitfalls_structure.py --file references/shared-proxy-service-pitfalls.md`
⇒ **PASS**（sections=53、sub-headings=118、lines=3014；无重复 / 孤儿 / 截断 / 交错节）。

### ⚠️ `verify_kb.py` 的 4 项失败**全属 `[inexbot-open]`**

```
[inexbot-open] 4 项
  - md 文件数 == index 条目数
  - raw 文件数 == index 条目数
  - 无零长度 snippet
  - 含图 md 全部可从 index 反查
```

⇒ **非本 KB 回归**（§陷阱 50：姊妹 KB 的**死缓存**，量级差上千 ⇒ **不会自愈**，
处置权在姊妹）。本 KB 分组下 **0 项失败**。

## 八、遗留

| 项 | 归属 | 说明 |
|---|---|---|
| `verify_kb.py` 4 项失败 | **姊妹 KB** | 死缓存（非中间态，§陷阱 50） |
| 姊妹 KB `.html` 形态 5 条目录页 404 | **姊妹 KB** | 其自身 URL 形态问题，本 KB 无 `url_suffix` 缺失 |
| 本 KB 遗留 | — | **无** |

## 九、本轮入库清单（§0.10 逐项核验）

| 新增物 | 已在库 |
|---|---|
| `references/shared-proxy-service-pitfalls.md`（traps 52/53，+144 行） | ✅ commit `b4c37e9` |
| `references/crawl-state-2026-12-01.md`（本文件） | ✅ 同轮 commit |
| `SKILL.md` 瘦身（101,729 → 87,139 字符） | ✅ 同轮 commit |
