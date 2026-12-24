# 2026-12-24 爬取快照 —— 上游零变化，565 持平（连续 22 次）

> 轮次要点：上游**零变化**（第 22 次持平），验证闭环全绿。
> 本轮的实质产出是**补上一轮（12-23）未入库的跨 session 泄漏**，
> 并在其中**发现并修掉一个新守卫的「恒红」缺陷**（§陷阱 47 的镜像）。

---

## 一、KB 状态（与 12-23 基线逐字节一致）

| 指标 | 值 | 对比 12-23 |
|---|---|---|
| 索引条目数 | **565** | 持平 |
| index.json 字节 | **1,780,038** | 持平 |
| index.json sha12 | **`9f0161f1a09b`** | 持平（自 12-12 起未变） |
| md / raw 文件数 | **565 / 565** | 持平 |
| 缺失 md / 孤儿 md | **0 / 0** | 持平 |
| 空标题 / ZWSP | **0 / 0** | 持平 |
| 上游 sitemap zh `<loc>` | **565**（总 1112） | 持平 ⇒ 上游既无新增也无下线 |
| 漂移探针（抽样 25 页） | **IDENTICAL**（`{'SAME': 25}`） | 持平 |
| 爬虫结果 | **565/565 成功，0 失败**（3m19s，全增量跳过） | 持平 |

**上游连续零变化：第 22 次**（自 2026-12-03 的 565 之后）。

---

## 二、验证闭环（7 步全过）

| # | 检查 | 结果 |
|---|---|---|
| 1 | `crawler.py` | 565/565，0 失败（3m19s） |
| 2 | `check_crawl_state.py` | **IDENTICAL**（抽样 25 页全 SAME；sha12 `9f0161f1a09b`） |
| 2b | `check_sitemap_count.py` | PASS（上游 zh 565 == 本地 565，总 1112） |
| 3 | `check_index_field_dist.py` | PASS（`{'.html': 550, '/index.html': 15}`，目录页 15 == sitemap 15） |
| 3b | `check_short_snippet_class.py` | PASS（132 条短 snippet **全部是占位页**，空壳页 **0**） |
| 4 | `check_retrieval_chain.py` | PASS（真静默降级 **0**，全文命中 33，4000 上限 27，md 未找到 0） |
| 4b | `check_url_to_index_key.py` | PASS（**94/94** 反查命中，静默降级 0） |
| 4c | `check_token_consistency.py` | PASS（两个 KB **token 级 0 不一致**，内存 == 磁盘） |
| 5 | `check_citation_links.py` | **PASS 75/75 全 200**（强制并入全部 15 个目录页） |
| 5b | `check_e2e_request.py` | 见 §四（**12/12 全 200**） |
| 5c | `check_url_forms.py` | **DUAL（两套并存）⇒ 不改代码**（§陷阱 43） |
| 5d | `check_reload_timer.py` | PASS（重载链存活，下次重载 12:26） |
| 5e | `check_proxy_env.py --units` | PASS（线上进程 5 个变量与两份 unit 逐项一致） |
| 6 | `verify_kb.py` | **本库 0 失败**（4 项全属 `[inexbot-open]` 死缓存） |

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

## 三、⭐ 本轮的核心工作：补泄漏 + 修守卫

### 3.1 开局三问命中跨 session 泄漏（§0.12 / §0.13）

上一轮（12-23）`Last run` = `ok`（**根本没被打断**），但独立核验发现工作树脏：

```
 M references/batch-rewrite-safety.md        (+69 / -0)
?? scripts/check_shared_file_sync.py
```

mtime（11:31:28 / 11:31:54）**晚于**最后一次 commit（11:29:11）⇒ §0.7 时戳自检命中。

> ⭐ **再次确认 §0.19 的结论**：「上一轮完全成功」的所有表面证据
> （`Last run=ok`、版本号 2.77.0 一致）**同时成立**，而泄漏照样发生。
> ⇒ 唯一完整判据仍是 **`git status --short` 空 + `git ls-files --others` 空**。

### 3.2 ⭐ 定性：**泄漏 ≠ 损坏**（§0.29）

`git diff --numstat` = **+69 / -0**（删除 0 行、占比 0%）
⇒ 远低于「第 6 类损坏」阈值（删除 ≥ 200 行且占比 ≥ 10%）
⇒ **判定为有效新知识**（规则 11c「净增量」写法 + 一个新探针脚本）。

⇒ **处置 = 补 commit + push，绝不 `git checkout`**
（盲目 checkout 会把 12-23 那轮想保存的知识一起丢掉）。

### 3.3 ⭐⭐ 新守卫的**「恒红」缺陷**：合法不对称被当成漂移

泄漏进来的 `check_shared_file_sync.py` 首版直接比对两份共享文件的 sha12。
本轮**第一次真跑就报 FAIL**：

```
[FAIL] references/batch-rewrite-safety.md  ours=f8c9aadaa784(26770) sister=3742400049e5(26765)  delta=+5
```

**根因**：两份文件的**开头那句「姊妹 KB 同源」声明各自写的是对方的 skill 名**
（本库写 `inexbot-open-knowledge-base`，姊妹库写 `inexbot-knowledge-base`）
⇒ 这是**合法的视角不对称**，不是漂移 ⇒ 直接比 sha12 会**恒红**。

> 💡 **这是 §陷阱 47「恒红守卫」的镜像形态**：
> §陷阱 47 讲「守卫恒红 ⇒ 告警疲劳 ⇒ 真故障被淹没」；
> 本轮是**新写的守卫第一次跑就恒红** ⇒ 若不修，它会**每轮都报**，
> 最终变成噪声并掩盖真正的漂移。

### 3.4 ⭐ 处置：**「新」≠「对」——用损坏样本实测两个版本**（§陷阱 45 / `shared-script-sync-direction.md`）

姊妹 KB 手上已有该探针的**更完整版本**（三态判别 `identical/perspective/drift`、
路径动态推导、`--repo/--sister` 覆盖参数 ⇒ 支持回归测试）。
按 §陷阱 45 的**五步纪律**做，而不是直接覆盖：

| 步骤 | 动作 | 结果 |
|---|---|---|
| ① | 用真文件真实结构造**损坏样本**（姊妹副本删掉规则 11c 整段） | 合成样本就绪 |
| ② | 两版各跑损坏样本 | OURS rc=1 ✅ / SISTER rc=1 ✅ |
| ③ | 两版各跑完好样本 | OURS rc=0 ✅ / SISTER rc=0 ✅ |
| ④ | 采纳「能报出损坏」的那个 | **两者都合格** ⇒ 再按功能择优 |
| ⑤ | sha1 双向核对 | 本库与姊妹**仅差 1 行**（KB 名视角行） |

⇒ **两版都合格** ⇒ 按功能择优：**采纳姊妹版**（三态判别 + 动态路径 + 可测参数）
⇒ 本库 `check_shared_file_sync.py` 更新为姊妹版 ⇒ **并把姊妹的回归测试文件一并移植**。

```bash
/usr/bin/python3 scripts/check_shared_file_sync.py
# [OK] references/batch-rewrite-safety.md  sha12=f8c9aadaa784/3742400049e5  26770 chars  (perspective-wording only, NOT drift)
# [OK] references/shared-proxy-service-pitfalls.md  sha12=4405749ba57d  112657 chars
# => shared files in sync          exit 0

/usr/bin/python3 scripts/test_shared_file_sync_regression.py
# REGRESSION_OK 5/5   (identical / perspective-wording / real-drift-missing-section
#                      / real-drift-different-body / missing-in-sister)
```

> ⭐ **三态判据（应写进 SKILL.md）**：
> - 归一化后**相等** ⇒ 只是视角措辞差异 ⇒ **[OK]**，不算漂移；
> - 归一化后**不等** ⇒ **真漂移** ⇒ **[FAIL]**（并打印归一化后的 diff 摘要）。
> ⇒ **判据必须「归一化后再比」**，否则合法不对称会让守卫恒红。

---

## 四、端到端探针（proxy → gateway → LLM）

**12/12 全部 HTTP 200**（探针 11:05:21 起跑，`runs/query = 4`，客户端 timeout 1860s）：

| 查询 | 4 次耗时 | 结论 |
|---|---|---|
| `C1102 控制器 通讯接口 有哪些` | 202.0s / 244.5s / 246.9s / 91.8s | 4/4 = 200 |
| `冲压工艺 手册 参数设置` | 111.2s / 85.8s / 180.1s / 90.2s | 4/4 = 200 |
| `示教器 操作手册 功能说明` | 183.6s / 176.8s / 231.6s / 215.9s | 4/4 = 200 |

**SUMMARY: 12/12 succeeded**；耗时区间 **85.8s – 246.9s**（远低于 proxy 的
`HERMES_TIMEOUT=1800s` ⇒ 无 timeout 类故障）。
journal 侧 **0×500 / 0×502 / 0×Traceback**（`--since "2026-12-23 11:00"` 全窗口统计）。

> ⚠️ **姊妹 KB 的探针同窗口在跑**（11:00 起，**12/12 全 200**）⇒ 两侧都全绿 ⇒
> **不是共享链路的间歇性故障**（§陷阱 1 / §陷阱 20：并发压 gateway 会加剧停顿，
> 本轮两边都没有出现 502）。
> 📌 本轮探针日志**已落盘** `/tmp/e2e-2026-12-24.log`（姊妹为 `/tmp/e2e-open-2026-12-24.log`）。

---

## 五、守卫自检（改 SKILL.md 之后必跑）

| 守卫 | 结果 |
|---|---|
| `check_skill_md_integrity.py`（四问） | PASS（frontmatter 完整 / 表格 0 畸形 / 快照 54 个没删 / 引用全存在；**94,162 字符**，余量 5,838） |
| `check_snapshot_index_coverage.py`（第 5 问） | PASS（**54** 个快照全有索引行覆盖） |
| `check_duplicate_blocks.py` | PASS（无重复块） |
| `check_intra_line_dups.py`（第 7 类） | PASS（0 处单行内重复） |
| `check_mass_deletion.py` | PASS（共享文件 +0/−0，无可疑删除规模） |
| `check_shared_pitfalls_structure.py` | PASS（本库 **64 sections**） |
| `check_shared_file_sync.py`（**本轮新增**） | PASS（in sync；视角措辞差异**不算漂移**） |
| `test_shared_file_sync_regression.py`（**本轮新增**） | **REGRESSION_OK 5/5** |

**5 个既有回归测试全过**：`test_snapshot_index_coverage` / `test_skill_md_integrity` /
`test_check_duplicate_blocks` / `test_check_mass_deletion` / `test_check_intra_line_dups`。

---

## 六、收尾

- **commit / push**：见 `git log -1`
- **远端复核**（§0.9）：`merge-base --is-ancestor` = YES，HEAD == REMOTE
- **git 通道探测**（`check_git_channel.py`）：`:443` 3/3 OK、`:22` 3/3 OK
  ⇒ **走 SSH push**（`git push git@github.com:inexbot/inexbot-knowledge-base.git main:main`
  一次成功，`c971ad8..cf6cbe4`）

> ⚠️ **本轮未用 `git add -A`**（§0.24 收尾纪律第 ② 条）——
> 姊妹库当时有 **6 个文件在制品**（含 2 个 `??`），`-A` 会把她的半成品卷进我的 commit。
> ⇒ 本轮**只 `git add` 自己的 4 个路径**。
> ⚠️ **姊妹库工作树脏 ≠ 我的泄漏**（判据要带 repo 归属）。

---

## 七、待办

**无遗留。** 本轮已把 12-23 的泄漏补做入库，并修好了一个新守卫的恒红缺陷。

> 💡 **下轮开局关注**：
> ① **字符预算**（94,162 / 100,000，余量 5,838）—— 已回到安全线，但**仍低于 ~7,000**，
>    若继续新增内容应考虑再压一轮（§0.25 优先级：压单行超长行）；
> ② **上游零变化已连续 22 次** —— 若某轮 sitemap 数变化，判据放宽到
>    「孤儿 > 0 **且** sitemap 数变化」（§0.16）；
> ③ **`check_url_forms.py` 的 VERDICT 行**仍是 DUAL —— 若上游再收紧，
>    按 §陷阱 43 **按 KB 分派**修复（姊妹库 `open.inexbot.com` 不受影响）；
> ④ **共享文件同步** —— 两库的 `batch-rewrite-safety.md` / `shared-proxy-service-pitfalls.md`
>    必须**同步改**，收尾跑 `check_shared_file_sync.py`（**归一化后相等才算 OK**）；
> ⑤ **姊妹库 4 项 `verify_kb.py` 失败**（死缓存孤儿 md + 零长度 snippet）
>    仍属 `[inexbot-open]` —— 本库**无责**，但姊妹侧修好后本库会同步受益。
