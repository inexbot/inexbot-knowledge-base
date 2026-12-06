# 纳博特 KB 爬虫基线快照 — 2026-12-05

## 一、结论：上游零变化 → 565 持平（连续 3 次）

| 项 | 12-04 | 12-05 |
|---|---|---|
| index 条目数 | 565 | **565**（持平） |
| sitemap zh `<loc>` | 565 | **565** ✓ 与本地一致（总 `<loc>` 1112） |
| index bytes / sha12 | 1,780,038 / `9f0161f1a09b` | **1,780,038 / `9f0161f1a09b`**（逐字节相同） |
| md / raw 文件数 | 565 / 565 | **565 / 565**（孤儿 0） |
| 漂移 | IDENTICAL（SAME 25/25） | **IDENTICAL**（SAME 25/25） |

⇒ 上游连续第 3 轮无任何新增 / 下线 / 内容变更。
⇒ **无需 `refresh_drift.py`、无需重启 proxy**（内存 565 == 磁盘 565）。

## 二、爬虫

- `crawler.py`：**565/565 成功**，失败 0（全部「跳过（已存在）」= 增量命中）
- 索引写盘时刻：**11:04:54**，`index.json` = 565 条 / 1,780,038 bytes / sha12 `9f0161f1a09b`
- 与 12-04 快照**逐字节相同** ⇒ 索引未被无谓改写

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
| `check_reload_timer.py` | **重载链存活**：定时器线程 age 2.75h，上次触发 08:21:22，下次 13:21:22；内存 565 == 磁盘 565 |
| `check_proxy_env.py --units` | 线上进程 5 个环境变量全部到位，三处（进程 / `/etc` unit / repo 模板）sha12 逐项一致 |
| `check_skill_md_integrity.py` | **四问全过**（frontmatter 完整 / 表格行 0 畸形 / 快照文件 36 个 / 被引用 reference 全存在）；93,605 字符，余量 6,395 |
| `check_shared_pitfalls_structure.py` | 两库共享 pitfalls 结构完好（sections=56 / sub-headings=134 / lines=3285，两侧一致） |
| `verify_kb.py` | 本库 `[inexbot]` 分组 **0 失败**；4 项失败全属 `[inexbot-open]`（姊妹库死缓存，§陷阱 50，**非本 KB 回归**） |
| journal | 本轮窗口内 **0×500、0×502、0×Unknown key name、0×Traceback** |
| 端口 | 仅 8643（proxy, pid 2164824）+ 8642（gateway）⇒ 无遗留压测实例 |

## 四、端到端（proxy → gateway → LLM）

- 本库探针：**12/12 全 200**，0 次 502，耗时 **37.8–124.6s**
- 姊妹库探针同窗口并行运行（写同一份 `/tmp/e2e-2026-12-05.log`），未见同形态故障
  ⇒ 无共享链路异常
- ⚠️ 本轮**未重启 proxy**（内存索引已 == 磁盘索引，重启无收益且会打断姊妹探针，§陷阱 20）
- 💡 **新技法（已写进 `references/kb-cron-verification-workflow.md` §5b）**：
  探针通过 `tee` 写 `/tmp/e2e-<date>.log` ⇒ 该文件是**天然的进度计数器**
  （`grep -c "HTTP"` = 已完成次数）⇒ **用轮询日志代替 `process(wait)`
  （后者被 clamp 到 60s，白费一次工具往返）**，且中途就能看到状态码分布。

## 五、上游「URL 形态」判定

- `check_url_forms.py`：**两库均为 DUAL（两套并存）**
  - `inexbot`：bare 30/30、html 30/30、indexhtml 30/30、硬失败 0、网络错误 0
  - `inexbot-open`：bare 30/30、html 25/30（5 条 404 全是**目录页**，其 `url_suffix` 是 `/index.html`）
- ⇒ **不改代码**（§陷阱 43：形态放宽 ⇒ 不改；**绝不**因裸形态可用就删 `url_suffix` 兼容层）
- ⚠️ 姊妹库那 5 条 `FAIL html 404` 是**探针明细行**、**不是故障** ——
  目录页要用 `/index.html`；判读依据是末尾 VERDICT 行 + `check_citation_links.py` 交叉验证
  （见 `references/skill-md-integrity-and-probe-reading.md` §二）。

## 六、收尾

- 工作树开局**干净**（`git status --short` 空 + `git ls-files --others` 空），
  HEAD 版本号 2.57.0 == 工作树版本号 ⇒ **12-04 那轮无跨 session 泄漏**
  （§0.13：版本号只是 SKILL.md 的信号，工作树两项均空才是完整判据）
- 本轮变更：新增本快照 + SKILL.md 表格增行 + 版本号 2.57.0 → 2.58.0
- 推送通道：`:443` **DEGRADED**（2/3 OK）、`:22` **3/3 OK** ⇒ **走 SSH**
  （`git push git@github.com:inexbot/inexbot-knowledge-base.git main:main`，一次性语法，§陷阱 30）

## 七、§陷阱 56 再次复现（**累计第 3 次**：12-04 收尾 / 12-05 开局 / 12-05 收尾）

⚠️ **本轮触发了两次**，且**第一次发生在开局**（不是收尾）——
开局探「沙盒 `python3` 有没有装 `httpx`」时顺手写了
`python3 -c "import httpx; print('ok')"`，**当场被 policy 拦下**
（`script execution via -e/-c flag`）⇒ 白费一次工具往返。

⇒ ⭐ **判据要覆盖「任何阶段」**，不能只盯收尾 ——
**开局的环境自检**（"先确认一下有没有装 X"）看着最无害，
实际同样是「图省事」的反射动作。

⇒ 复核纪律：**任何一条已知纪律被自己违反时，先问「这一步是不是在图省事？」**
——「顺手看一眼」正是纪律失效的触发条件。

**✅ 替代方案**（见 `references/kb-cron-verification-workflow.md`）：

| 想确认 | 用这个 |
|---|---|
| proxy 运行环境 | 直接跑 `scripts/check_proxy_env.py`（它自己就校验环境） |
| 有没有装某模块 | **让目标脚本自己报**（它的 import 失败就会报错） |
| 纯数据对比 / 统计 | `execute_code` 沙盒（不过 shell 扫描器） |
| 需要 import proxy 模块 / 联网 | 写 `.py` 文件 + `/usr/bin/python3 <file>` |

> 💡 **不要为了「确认环境」而单独起一条内联命令** ——
> 真正要跑的那个脚本，本身就会告诉你环境对不对。

## 八、§陷阱 13 的「瞬时触碰」变体（本轮首次遇到）

`patch` 改 `SKILL.md` 时收到
`_warning: ... was modified by sibling subagent 'bb0b7a24-...' but this agent never read it`，
但 `git diff --stat` **只显示我自己的 3 处改动**（version / 页面总数行 / 表格行），
`git status -sb` **没有**任何姊妹的未提交内容 ⇒ 姊妹只是**读了一下**文件。

⇒ **判据**：`_warning` 只说明「mtime 变了」，**不说明「内容被改了」** ——
永远是 `git diff` 说了算（内容寻址，不会被 mtime 噪声骗）。
若 diff 里出现**你没写过的 hunk**，才必须读它并在其之上增量 patch。
📌 完整处置见 `references/kb-cron-verification-workflow.md` §「姊妹的『瞬时触碰』变体」。
