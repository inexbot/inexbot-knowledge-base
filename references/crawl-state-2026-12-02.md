# 本 KB 基线快照 — 2026-12-02

> 📌 本 KB = `inexbot`（doc.inexbot.com）。姊妹 KB `inexbot-open` 的结论见姊妹 skill。

## 一、爬取结果

| 项 | 值 |
|---|---|
| 爬取页数 | **562 / 562**（失败 0） |
| 耗时 | 3:34 |
| 本轮网络抓取 | **0 次**（全部命中 raw 缓存，增量跳过） |
| md / raw 文件数 | 562 / 562（missing 0、orphan 0） |
| index.json | **1,764,667 bytes**，sha12 `3e710a359b8ea6b7` |
| 字节比对 | **与 11-29 / 11-30 / 12-01 逐字节相同**（sha12 一致） |
| 页面数走势 | **562 持平（连续 41 次）** |

## 二、漂移与上游对账

| 探针 | 结果 |
|---|---|
| `check_crawl_state.py` | **HEALTHY / IDENTICAL**（抽样 25 页 → SAME 25/25，连 IMG_ONLY 都没有） |
| `check_sitemap_count.py` | **PASS** — upstream zh `<loc>` **562** == 本地 562（total loc 1109，zh unique 562） |
| `check_index_field_dist.py` | **PASS** — `url_suffix` 分布 `{'.html': 547, '/index.html': 15}`；目录页 15 == sitemap 实时交叉核对 15 |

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
| `check_reload_timer.py` | **PASS** — 重载链存活（上次触发 12-02 08:07:47，下次 13:07:47）；**内存 562 == 磁盘 562** |
| `/health` | `{"status":"ok","inexbot":{"docs":562,"loaded":true},"inexbot-open":{"docs":944,...}}` |
| journal（按 proxy 进程启动时间 11-20 11:04:53 切片） | **0×500、0×502、0×Unknown key name、0×Traceback** |

## 五、上游「URL 形态」探测（§陷阱 43，每轮必跑）

| KB | 形态 | 抽样结果 |
|---|---|---|
| `inexbot` | **DUAL（两套并存）** | bare **30/30**、`.html` **25/30**（5 条为**目录页**，需 `/index.html`，非故障）、`/index.html` 硬失败 0、网络错误 0 |
| `inexbot-open` | **DUAL** | 同为 DUAL，姊妹未受影响 |

⇒ **处置：形态放宽 ⇒ 不改代码** —— 保留 `url_suffix` 兼容层。
**绝不**因「裸形态现在能用」就删掉 `url_suffix`（上游一周内切过两次且方向相反，§陷阱 43）。
本轮 `check_citation_links.py` **75/75 全 200**（含全部 15 条目录页）⇒ 带后缀链接在两套路由下均可达。

## 六、端到端（proxy → gateway → LLM）

| 探针 | 结果 |
|---|---|
| `check_e2e_request.py`（本 KB） | **12/12 全 200**，区间 **43.9–186.0s**，0 次 502/500 |
| 姊妹 KB 同窗口（`/tmp/e2e-open-20261202.log`） | **12/12 全 200** |
| journal（按 proxy 进程启动时间切片） | **0×500、0×502、0×Traceback** |

明细：C1102×4（71.7 / 82.4 / 59.1 / 69.6s）、冲压工艺×4（102.8 / 55.7 / 44.1 / 43.9s）、
示教器×4（186.0 / 135.9 / 143.8 / 80.5s）—— **全部 HTTP 200**。

⇒ **两侧同窗口全绿** ⇒ 若后续出现 502，是**共享链路**问题，**不是某个 KB 的内容问题**。

## 七、本轮发现与处置

### ⭐ 跨 session 泄漏第 **17** 次复发（§0.7 时戳自检命中）

12-01 那轮 `Last run` = **`ok`**（**没被打断**，无 `error:`），
但工作树有 **3 文件 117 行**未入库：

```
 M SKILL.md                                    (version 2.51.0 -> 2.52.0, §0.13 / §0.14 两条新规则)
 M references/kb-cron-verification-workflow.md (+32, 「无条件三命令」小节)
 M references/shared-proxy-service-pitfalls.md  (+32, 陷阱 53「本库侧复发」补充)
```

mtime **11:19:43 / 11:19:56 / 11:20:02** **全部晚于** 最后一次 commit **11:18:22** ⇒ §0.7 时戳自检命中。
**HEAD 版本号 `2.51.0` ≠ 工作树版本号 `2.52.0`** ⇒ §0.12 的辅助信号同样命中。

⇒ **开局即补做**：`git add -A` → commit `25f5d5e` → **SSH push 一次成功**（`64cccb8..25f5d5e`）
→ §0.9 复核 **HEAD == REMOTE == `25f5d5efdb413f928383f6054a862e5b5a95cfad`**（`merge-base --is-ancestor` = YES）
→ `git update-ref refs/remotes/origin/main` 同步陈旧跟踪 ref（`git status -sb` 恢复无 ahead）。

> ⚠️ **§0.13 本轮再次验证有效**：「版本号一致」是**假绿灯** ——
> 它只反映「SKILL.md 自身改了没」，覆盖不到 `references/` 与 `scripts/`。
> ⇒ **主判据是 `git status --short` + `git ls-files --others --exclude-standard` 两者都空。**

### ⭐ §0.14 每轮跑 `wc -m SKILL.md` —— 本轮 90,336 字符（安全区）

12-01 瘦身到 87,139 后本轮为 **90,336**（+3,197，因 §0.13/§0.14 两条新规则），
距 100,000 上限尚有 **~9.6k 余量** ⇒ 本轮无需再次瘦身。
⚠️ **仍需留意**：每轮快照行 +1,500～3,000 字符 ⇒ **再 3～4 轮会再次逼近上限**，
届时把更早的历史快照行压成区间摘要（§陷阱 53 的手法，**不删任何 reference 文件**）。

### ⭐ 共享 pitfalls 两侧差异：视角措辞，**不合并**（§陷阱 49）

本轮工作树的 `shared-proxy-service-pitfalls.md`（sha1 `3dcd1e222698`）与姊妹 KB 工作树
（sha1 `204683bd46e2`）**不同**。逐行 diff 实测**仅 7 行差异**，全部是**视角措辞**
（「本库侧」vs「姊妹 KB 那一侧」、「本条由本 KB 写入」vs「本条由姊妹 KB 写入，本库同步」）。

**结构比对四问全等**：sections **223 / 223**、sub-headings **119 / 119**、
表格行 **281 / 281**、围栏代码块 **184 / 184**、命令行集合 **61 / 61**（sym-diff = none）；
`check_shared_pitfalls_structure.py` **两侧均 PASS**（sections=53、sub-headings=118、无重复/孤儿/截断/交错节）。

⇒ **不合并**（覆盖会破坏对方语境；视角差异是刻意设计，强行统一会丢掉「谁踩的坑」）。

### ⚠️ `verify_kb.py` 的 4 项失败**全属 `[inexbot-open]`**

```
[inexbot-open] 4 项
  - md 文件数 == index 条目数
  - raw 文件数 == index 条目数
  - 无零长度 snippet
  - 含图 md 全部可从 index 反查
```

实测姊妹 KB md/raw **2077** vs index **944** ⇒ 孤儿 **1133**（量级差上千 ⇒ **不会自愈**，§陷阱 50）。
⇒ **非本 KB 回归**（死缓存，架构上不可达；处置权在姊妹）。**本 KB 分组下 0 项失败。**

## 八、遗留

| 项 | 归属 | 说明 |
|---|---|---|
| `verify_kb.py` 4 项失败 | **姊妹 KB** | 死缓存 1133 条（非中间态，§陷阱 50） |
| 姊妹 KB `.html` 形态 5 条目录页 404 | **姊妹 KB** | 其自身 URL 形态问题，本 KB 无 `url_suffix` 缺失 |
| SKILL.md 90,336 字符，距上限 ~9.6k | **本 KB** | 下次逼近时按 §陷阱 53 压缩历史快照行 |
| 本 KB 遗留 | — | **无** |

## 九、本轮入库清单（§0.10 逐项核验）

| 新增物 | 已在库 |
|---|---|
| `SKILL.md`（version 2.51.0 → 2.52.0，§0.13 / §0.14 两条新规则） | ✅ commit `25f5d5e` |
| `references/kb-cron-verification-workflow.md`（+32 行） | ✅ 同轮 commit |
| `references/shared-proxy-service-pitfalls.md`（+32 行） | ✅ 同轮 commit |
| `references/crawl-state-2026-12-02.md`（本文件） | ✅ commit `66983e3` |
