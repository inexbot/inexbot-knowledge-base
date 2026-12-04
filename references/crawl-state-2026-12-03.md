# inexbot 知识库基线快照 — 2026-12-03

> **上游发生结构性变化**：562 → **565**，且有 **7 页搬家**（旧 URL 全部 404）。
> 这是本轮的核心事件，也是自 2026-11-19「上游改 URL 形态」以来**第二次**上游结构变动。

## 一、结论摘要

| 项 | 12-02 基线 | 12-03 本轮 |
|---|---|---|
| index 条目数 | 562 | **565**（+3） |
| sitemap zh `<loc>` | 562 | **565**（== 本地） |
| index bytes | 1,764,667 | **1,780,038** |
| index sha12 | `3e710a359b8e` | **`9f0161f1a09b`** |
| md / raw 文件数 | 561 / 561 | **565 / 565**（孤儿 0） |
| 漂移 | IDENTICAL（SAME 25/25） | **CONTENT 3 + SAME 562**（`refresh_drift.py` 全量） |
| 引用链接 | 75/75 全 200 | **75/75 全 200**（含全部 15 目录页） |
| 反查守卫 | 94/94 | **94/94**，真静默降级 0 |
| token 级一致性 | 0 不一致 | **0 不一致**（两个 KB） |
| 端到端 | 12/12 全 200 | **12/12 全 200**（38.8–181.9s，0 次 502） |
| 上游 URL 形态 | 两套并存（DUAL） | **仍是 DUAL**（两库均未受影响）⇒ **不改代码** |
| proxy 内存 vs 磁盘 | 562 == 562 | **565 == 565**（重启后） |

## 二、上游变化明细

### 2.1 新增 3 页（`/zh/技术资料/`）

| 标题 | 新路径 | 后缀 |
|---|---|---|
| RTL-24.03 Modbus 地址表 | `/zh/技术资料/24.03_modbus地址表` | `.html` |
| RTL-25.01 Modbus 地址表 | `/zh/技术资料/25.01_modbus地址表` | `.html` |
| 机器人控制器开箱与初始配置 | `/zh/技术资料/机器人控制器开箱与初始配置SOP` | `.html` |

### 2.2 搬家 7 页（`/zh/操作手册/` → `/zh/操作手册/专机手册/`）

**旧路径全部 404（裸路径与 `.html` 两种形态都 404 —— 实测确认）**，
新路径全部 200。⇒ 这是一次**纯粹的目录重组**，正文内容未变。

| 页面 | 新路径末段 |
|---|---|
| 冲压工艺2.0手册 | `专机手册/冲压工艺2.0手册` |
| 冲压工艺3.0手册 | `专机手册/冲压工艺3.0手册` |
| T31竖版焊接示教器操作手册 | `专机手册/T31竖版焊接示教器操作手册` |
| 激光切割操作手册 | `专机手册/激光切割操作手册` |
| web协作示教操作手册 | `专机手册/web协作示教系统操作手册` |
| NexAutoCail 标定操作手册 | `专机手册/NexAutoCail标定操作手册` |
| NexAutoCail 性能测试使用手册_单靶球 | `专机手册/NexAutoCail性能测试使用教程_单靶球` |

### 2.3 因此产生的 7 个孤儿 md

`crawler.py` 是增量的，**不会**清理搬家留下的旧 slug ⇒ 本轮开局 `orphan md: 7`。
**只有 `refresh_drift.py` 会清孤儿**（本轮实测清理 14 个文件 = 7 md + 7 raw），
跑完 `orphan md: 0` / `orphan raw: 0`。
⇒ **`orphan md > 0` 且条目数同时增加 ⇒ 上游重组了目录 ⇒ 补跑 `refresh_drift.py`。**

### 2.4 ⚠️ proxy 必须重启（不能只等 5h 重载）

爬虫在 **11:05:41** 写入了 565 条，但 proxy 上次重载是 **11:02:22**（562 条）
⇒ 内存索引里是**旧 key**，指向**已 404 的旧 URL** ⇒ 用户点引用链接会 404
（与 2026-11-19「上游改 URL 形态」同形态的故障，但成因不同：那次是路由规则变了，
这次是**路径搬走了**）。

**判据**：上游 sitemap zh `<loc>` 数变化 ⇒ **显式重启** proxy：
```bash
sudo -n systemctl restart hermes-skill-proxy.service
```
本轮实测：重启前 `/health` = 562，重启后 = **565**，新 PID 2164820。
⚠️ **重启前必须等姊妹 KB 的 e2e 探针跑完**（§陷阱 20）——
本轮等两边都 12/12 跑完才重启。

## 三、探针结果明细

- `check_sitemap_count.py`：**PASS**（zh 565 == 本地 565）
- `check_crawl_state.py`：**HEALTHY**，`missing md: 0` / `orphan md: 0`，
  `snippet<60ch: 132` / `empty titles: 0` / `ZWSP: 0`，漂移抽样 SAME 25/25
- `check_citation_links.py`：**75/75 全 200**（强制并入全部 15 目录页）
- `check_retrieval_chain.py`：**PASS**，真静默降级 **0**（`==800`）、
  full_text_hit 33 / truncated_at_4000 27 / md_not_found 0
- `check_url_to_index_key.py`：**94/94** 反查命中，0 静默降级
- `check_token_consistency.py`：**PASS**，两个 KB 均 0 不一致
- `check_short_snippet_class.py`：**PASS**，132 条短 snippet **全是占位页**，
  空壳页（`Not Found`）**0**，md 无法定位 0
- `check_index_field_dist.py`：`url_suffix` 分布 `{'.html': 550, '/index.html': 15}`，
  **目录页数 15 == 上游 sitemap 目录页数 15** ⇒ 字段分布正确（§陷阱 51 未触发）
- `check_url_forms.py`：两库均 **DUAL**（两套并存）⇒ **不改代码**，
  保留 `url_suffix` 兼容层（§陷阱 43）
  ⚠️ 探针明细里的 `FAIL html 404` 是**目录页**（需 `/index.html`）⇒ **不是故障**
- `check_proxy_env.py --units`：**PASS**，5 个环境变量三处 sha12 一致
- `check_reload_timer.py`：**PASS**，重载链存活，内存/磁盘同步
- `check_shared_pitfalls_structure.py`：**PASS**，两库共享文档结构完好
- `check_skill_md_integrity.py`：**PASS**（详见 §五）
- journal（11:00 起）：**0×Traceback、0×500、0×502、0×Unknown key name**
- `verify_kb.py`：4 项失败**全属 `[inexbot-open]`**（死缓存 1133 条，§陷阱 50）
  ⇒ **非本 KB 回归**

## 四、端到端（proxy → gateway → LLM）

- 爬取前（内存 562）：**12/12 全 200**，区间 38.8–181.9s，0 次 502
- 姊妹 KB 同窗口：**12/12 全 200**（⇒ 不是本 KB 的内容问题）
- 重启后（内存 565）：**冲压工艺 手册 参数设置 → HTTP 200**（76.2s）

## 五、⭐ 本轮修掉的一个真 bug：§0.15 守卫脚本恒定红灯

`scripts/check_skill_md_integrity.py` 是 **2026-12-02 落盘时未真跑过**（§陷阱 46），
**2026-12-03 首次真跑即发现判据 bug**：

- **症状**：恒定 `exit 1`，报 2 个 reference 不存在
- **根因**：正文里**举例说明用的占位符**（`references/x.md`、`references/xxx.md`，
  出现在「四问校验」自身的说明表里）被当成真实引用
- **性质**：§陷阱 47「审计脚本恒定红灯比没有脚本更危险」——告警疲劳 ⇒ 真故障被淹没
- **修法**：新增 `_is_placeholder_ref()`，过滤 basename 全是 `x` 的占位符
  和 `references/references/` 这类「路径拼接写错」的举例
- **附带**：修 patch 时**误删 `import argparse/re/sys`**（lint 只查语法，查不出
  NameError）⇒ 已恢复
- **验证**：双样本回归 —— 完好样本 **exit 0**、悬空引用样本 **exit 1**
  （`/tmp/test_skill_md_integrity.py`；**只跑完好样本查不出假绿**）

### ⭐ 新增通则：**「守卫脚本自己第一次跑」= 高危时刻**

> 固化一个「用来发现别人坏了」的守卫脚本时，它**自己的判据也是没验证过的代码**。
> ⇒ 新脚本入库前必须**双样本**验证（完好 → 期望绿 / 损坏 → 期望红），
> 且**当场把样本留成回归测试文件**。
> §陷阱 47（恒红）与 §陷阱 48（移植可能丢判据）在这里合并成了同一条纪律。

## 六、跨 session 泄漏（第 18 次复发）

12-02 那轮 `Last run` = **`ok`**（没被打断），但工作树有 **3 文件**未入库：

| 文件 | 状态 |
|---|---|
| `SKILL.md`（v2.53.0 → **2.54.0**，§0.15 一节） | `M` |
| `references/skill-md-integrity-and-probe-reading.md` | `??` |
| `scripts/check_skill_md_integrity.py` | `??` |

mtime **11:21:39 / 11:21:45 / 11:22:26** **全部晚于**最后一次 commit **11:20:06**
⇒ §0.7 时戳自检命中 ⇒ 典型的「**push 之后又改了一笔**」（§0.11）。

**处置**：开局即补做 `git add -A` → commit `85aaf98` → **SSH push 一次成功**
（`d6ae16b..85aaf98`）→ §0.9 复核 HEAD == REMOTE == `85aaf98`。

⚠️ **git 通道**：`check_git_channel.py` 实测 `:443 DEGRADED`（3 次里 1 次超时）
/ `:22 3/3 OK` ⇒ **直接走 SSH**，一次成功，未在 443 上浪费 130s 超时。

## 七、§0.14 体积基线

`wc -m SKILL.md` = **89,814 字符**（距 100,000 上限余量 **10,186**）
⇒ 比 12-02 的 90,336 略降（12-02 压缩生效）；**再 4–6 轮需再压缩一次**。

## 八、下轮待办

1. **`verify_kb.py` 的 4 项 `[inexbot-open]` 失败**：死缓存 1133 条，**处置权在姊妹 KB**
   （本 KB 不替它跑 `refresh_drift.py`）
2. **姊妹 KB 工作树未入库**：`SKILL.md`（`M`）+ `references/diff-integrity-checks.md`（`??`）
   ⇒ 本轮**未代它提交**（姊妹 KB 有自己的收尾流程，且 §陷阱 36 说本 KB
   只拥有落在**本仓库路径**的文件）
3. **SKILL.md 体积**：89,814 字符，再 4–6 轮需压缩
4. **上游「URL 形态」**：仍是 DUAL ⇒ 继续保留 `url_suffix` 兼容层，**绝不删**
