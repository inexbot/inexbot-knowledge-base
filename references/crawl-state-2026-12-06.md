# 纳博特 KB 爬虫基线快照 — 2026-12-06

## 一、结论：上游零变化 → 565 持平（连续 4 次）

| 项 | 12-05 | 12-06 |
|---|---|---|
| index 条目数 | 565 | **565**（持平） |
| sitemap zh `<loc>` | 565 | **565** ✓ 与本地一致（总 `<loc>` 1112） |
| index bytes / sha12 | 1,780,038 / `9f0161f1a09b` | **1,780,038 / `9f0161f1a09b`**（逐字节相同） |
| md / raw 文件数 | 565 / 565 | **565 / 565**（孤儿 0） |
| 漂移 | IDENTICAL（SAME 25/25） | **IDENTICAL**（SAME 25/25） |

⇒ 上游连续第 4 轮无任何新增 / 下线 / 内容变更。
⇒ **无需 `refresh_drift.py`、无需重启 proxy**（内存 565 == 磁盘 565）。

## 二、爬虫

- `crawler.py`：**565/565 成功**，失败 0（全部「跳过（已存在）」= 增量命中），耗时 3m30s
- 索引写盘时刻：**11:05:06**，`index.json` = 565 条 / 1,780,038 bytes / sha12 `9f0161f1a09b`
- 与 12-05 快照**逐字节相同** ⇒ 索引未被无谓改写

## 三、验证闭环（全绿）

| 检查 | 结果 |
|---|---|
| `check_sitemap_count.py` | zh **565 == 本地 565** ✓（独立于本地缓存的漂移判据） |
| `check_crawl_state.py` | **HEALTHY**：missing 0 / orphan 0 / 空标题 0 / ZWSP 0；漂移 **IDENTICAL** |
| `check_citation_links.py` | **75/75 全 200**（含全部 15 目录页），404 = 0，网络错误 = 0 |
| `check_retrieval_chain.py` | **真静默降级 0**，md 全部可定位（全文命中 33 / 4000 截断 27 / 短页全文 9） |
| `check_url_to_index_key.py` | **94/94** 反查命中，真静默降级 **0** |
| `check_index_field_dist.py` | `url_suffix` 分布 `{'.html': 550, '/index.html': 15}` == 期望，目录页 15 == sitemap 实测 15 ✓ |
| `check_short_snippet_class.py` | 短 snippet 132 条**全部是占位页**（常见问题/伺服报错），空壳页 **0**，md 无法定位 **0** |
| `check_token_consistency.py` | 两库 token 级不一致 **0**（inexbot 565/565、inexbot-open 944/944） |
| `check_reload_timer.py` | **重载链存活**：定时器线程 tid=2194943，上次触发 09:21:37，下次 14:21:37；内存 565 == 磁盘 565 |
| `check_proxy_env.py --units` | 线上进程 5 个环境变量全部到位，三处（进程 / `/etc` unit / repo 模板）sha12 逐项一致 |
| `check_skill_md_integrity.py` | **四问全过**（frontmatter 完整 / 表格行 0 畸形 / 快照文件 37 个 / 被引用 reference 全存在） |
| `check_shared_pitfalls_structure.py` | 两库共享 pitfalls 结构完好（sections=56 / sub-headings=134 / lines=3285，两侧一致） |
| `verify_kb.py` | 本库 `[inexbot]` 分组 **0 失败**；4 项失败全属 `[inexbot-open]`（姊妹库死缓存，§陷阱 50，**非本 KB 回归**） |
| journal | 本轮窗口内 **0×500、0×502、0×Unknown key name、0×Traceback** |
| 端口 | 仅 8643（proxy, pid 2164824）+ 8642（gateway）⇒ 无遗留压测实例 |

## 四、端到端（proxy → gateway → LLM）

- 本库探针：**12/12 全 200**，0 次 502，耗时 **40.8–181.4s**
- 姊妹库探针同窗口并行运行（写 `/tmp/e2e-open-20261206.log`），未见同形态故障
  ⇒ 无共享链路异常
- ⚠️ 本轮**未重启 proxy**（内存索引已 == 磁盘索引，重启无收益且会打断姊妹探针，§陷阱 20）
- 💡 沿用 12-05 固化的**「日志文件当进度计数器」**技法：
  `grep -c "HTTP" /tmp/e2e-20261206.log` 每 ~4–5 分钟查一次，
  一次调用即拿到「已完成次数 + 状态码分布」，中途就能看到 10/12 全 200 ⇒ **无「悬案」焦虑**。

## 五、上游「URL 形态」判定

- `check_url_forms.py`：**两库均为 DUAL（两套并存）**
  - `inexbot`：bare 30/30、html 25/30（5 条 404 全是**目录页**，其 `url_suffix` 是 `/index.html`）
  - `inexbot-open`：同样 DUAL
- ⇒ **不改代码**（§陷阱 43：形态放宽 ⇒ 不改；**绝不**因裸形态可用就删 `url_suffix` 兼容层）
- ⚠️ 那 5 条 `FAIL html 404` 是**探针明细行**、**不是故障** ——
  目录页要用 `/index.html`；判读依据是末尾 VERDICT 行 + `check_citation_links.py` 交叉验证
  （本轮 75/75 全 200，见 `references/skill-md-integrity-and-probe-reading.md` §二）。

## 六、收尾

- ⚠️ **开局发现跨 session 泄漏（§0.13 假绿灯形态）**：
  `Last run` = **`ok`**、HEAD 版本号 **==** 工作树版本号（均 2.58.0）、
  但工作树有 **3 文件 150 行**未入库（`SKILL.md` / `crawl-state-2026-12-05.md` /
  `kb-cron-verification-workflow.md`），mtime 11:16:16–11:16:35 **全晚于**最后一次 commit
  11:08:44 ⇒ §0.7 时戳自检命中
  ⇒ **这是 §0.13 说的「版本号一致是假绿灯」的又一实证**：
  ②③ 版本号一致**只反映 SKILL.md 自身**，完全没反映另外 2 个 reference 文件的泄漏。
- 处置（§0.10/§0.12 顺序）：`git add -A` → commit `2a8e3a7` → **SSH push 一次成功**
  （`c954014..2a8e3a7`）→ §0.9 复核远端
- 本轮变更：新增本快照 + SKILL.md 表格增行 + 版本号 2.58.0 → 2.59.0
- 推送通道：走 SSH（`git push git@github.com:inexbot/inexbot-knowledge-base.git main:main`，
  一次性语法，§陷阱 30）

## 七、⭐ 新增判据：「跨 session 泄漏」可以**完全没有信号**

§0.13 已列出「版本号一致是假绿灯」，但本轮进一步确认：
**跨 session 泄漏的形态可以与「上一轮完全成功」在所有表面信号上完全一致** ——
`Last run` = `ok`、版本号一致、`git status` 无未跟踪文件（`??` 为空）、
工作树只有**已跟踪**文件的 `M`。

⇒ **唯一完整判据仍然是那两条**（§0.13 表）：
```bash
git status --short                          # 覆盖已跟踪文件的改动
git ls-files --others --exclude-standard    # 覆盖未跟踪的新增物
```
**两者都空**才算无泄漏 —— 版本号、`Last run` 都只是**辅助信号**。

⚠️ **推论（对 cron 编排的直接约束）**：
既然「上一轮是否被打断」不可靠、`Last run` 不可信，
那就**不能把「补做上一轮遗留」排在「跑爬虫」之后** ——
否则一旦中途被 429 / 工具上限打断，**泄漏会再攒一轮**。
⇒ **开局三问必须排在最前面**（本轮就是这么做的：先 commit+push 补泄漏，再起爬虫）。

## 八、§0.14 体积基线更新

- 12-05：93,605 字符（余量 6,395）→ 12-06 开局：**94,170 字符**（余量 5,830）
- ⚠️ 逼近 100,000 上限 ⇒ 本轮**把 11-19~11-22 的 4 轮快照行压成 1 行区间摘要**
  （历史文件**一个都没删**），为下轮留出余量。
- 快照文件数：36 → **37**（每新增一份快照就要 +1，§0.15 校验 3）
