# 纳博特知识库（inexbot）基线快照 — 2026-11-29

> 本轮：**上游正文变更（3 页）+ 脚本 bug 修复（refresh_drift 丢 url_suffix）**

## 一、上游状态

| 项 | 值 | 判读 |
|---|---|---|
| 页面总数 | **562** | 与 11-25/11-26/11-27/11-28 持平（连续 **38** 次） |
| sitemap zh `<loc>` | **562** | == 本地 index 条目数 ⇒ 上游**无新增也无下线** |
| sitemap total `<loc>` | 1109 | zh 562 + en 547 |
| index.json | **1,764,667 bytes** | sha12 `3e710a359b8e`（11-28 为 `726ba3ba259d`，**字节变化 = 正文更新**） |
| md / raw 文件数 | 562 / 562 | == index 条目数，孤儿 0 |
| `url_suffix` 分布 | `{'.html': 547, '/index.html': 15}` | ✅ 与 11-28 基线**一致**（修复后） |

## 二、漂移

`check_crawl_state.py` 首轮 verdict = **CONTENT-DRIFT**（抽样 25 页：SAME 24 / CONTENT 1）
⇒ 触发 `refresh_drift.py` 全量刷新 ⇒ 实际发现 **3 页正文变更**：

1. `/zh/技术资料/支持的机器人类型` —— 机器人类型码表新增
   （`CBCBCBA` / `CBBBCBC` / `CACACAC` / `XCCCABB` = 七轴串联机器人；`ZCCABC` 替换 `CBBCBA`）
2. `/zh/操作手册/24.03版本/线激光视觉环境搭建步骤` —— 新增「所需文件」清单
   （`pkg-pcl-1.12.0-x64-g++-9.tar.gz` / `runVision3D.sh` / `deploy.sh`）
3. `/zh/操作手册/纳博特机器人自动标定系统NexAutoCail标定操作手册` ——
   轴限位/最小移动距离表重写（新增「激光起点（MCS,mm）」「生成测试点」「停止」等行）

修复后复跑 `refresh_drift.py` → **SAME 562**（全部落定，exit 0）；
`check_crawl_state.py` 复跑 verdict = **HEALTHY**（SAME 25/25，exit 0）。

## 三、⭐ 本轮发现并修复的脚本 bug（陷阱 51）

**`refresh_drift.py` 重建索引时丢掉 `url_suffix`** ⇒ 15 条目录页的 `/index.html` 后缀被静默抹掉。

- 根因：`refresh_drift.py` 的索引重建路径与 `crawler.py` 的增量路径**不同源** ——
  前者只设 `d["path"] = link`，**没设** `d["url_suffix"]`，
  于是 `build_search_index()` 的 `page.get("url_suffix", ".html")` **永远取默认值**。
- 危害：**三个表层检查全绿** —— `verify_kb.py` PASS、`check_crawl_state.py` HEALTHY、
  `check_citation_links.py` 随机抽样 60 条全 200（15 条目录页只占 2.7%，抽不到）。
- 修复：`refresh_drift.py` 重建索引时从 `meta["suffix_map"]` 取后缀写入
  （raw 主路径 + md 兜底路径**都**写），与 `crawler.py` 同源。
- 验证：`url_suffix` 分布恢复 `{'.html': 547, '/index.html': 15}`；
  `refresh_drift.py` 复跑 SAME 562；`check_citation_links.py` **75/75 全 200**（含全部 15 目录页）。
- 📌 已写入共享 pitfalls **§陷阱 51**。

## 四、验证闭环（本轮全部实测）

| 检查 | 结果 |
|---|---|
| `crawler.py` | 562/562 成功，0 失败，耗时 3:38（全命中 raw 缓存） |
| `refresh_drift.py` | SAME 562（修复后复跑），exit 0 |
| `check_crawl_state.py` | HEALTHY，SAME 25/25，missing md 0 / orphan md 0 |
| `check_sitemap_count.py` | PASS：562 == 562（total loc 1109） |
| `check_short_snippet_class.py` | PASS：132 条短 snippet **全是**「常见问题/伺服报错」占位页，空壳页 **0** |
| `verify_kb.py` | `[inexbot]` **全 PASS**（562/562 slug 契约、含图 160/160、零长度 snippet 0） |
| `check_citation_links.py` | **75/75 全 200**（含全部 15 目录页，强制并入） |
| `check_url_to_index_key.py` | **94/94** 反查命中，真静默降级 **0**（39 全文 + 55 命中 4000 上限） |
| `check_token_consistency.py` | 两个 KB **token 级 0 不一致**（内存 562/944 == 磁盘 562/944，key 集合相同） |
| `check_proxy_env.py --units` | 线上进程 5 个变量**三处一致**（进程 environ / `/etc` unit / repo 模板） |
| `check_reload_timer.py` | 重载链**存活**：定时器 tid=2112822，11-29 10:07:04 触发，下次 15:07:04；内存 562 == 磁盘 562 |
| `check_url_forms.py` | **DUAL（两套并存）**：inexbot bare 42/42、`.html` 27/27、`/index.html` 15/15，0 硬失败；姊妹 KB 亦 DUAL ⇒ **不改代码** |
| `check_shared_pitfalls_structure.py` | PASS：姊妹 50 节 / 我方 **51** 节，结构完好，无重复/孤儿/交错 |
| journal（按进程启动时间切片） | **0×500、0×502、0×Unknown key name、0×Traceback**（proxy PID 2016323，11-20 11:04:53 启动） |
| **端到端 e2e** | **12/12 全 200**（C1102 60.7/33.8/39.4/53.3s、冲压 70.7/56.8/71.1/42.5s、示教器 72.6/88.4/95.1/59.8s；区间 **33.8–95.1s**，0 次 502） |
| 姊妹 KB e2e（同窗口） | **12/12 全 200** ⇒ 共享链路健康，本 KB 的 12/12 不是「运气」 |

## 五、git 收尾

| 项 | 值 |
|---|---|
| 上一轮 `Last run` | 2026-11-28T11:20:35 **ok**（**没被打断**） |
| 开局工作树 | **3 文件 140 行未入库**（SKILL.md 2.46.0→2.47.0 + kb-cron-verification-workflow.md + shared-proxy-service-pitfalls.md） |
| mtime 自检 | 11:21:43 / 11:21:08 / 11:21:00 **全部晚于** commit 11:20:13 ⇒ **§0.7 命中** |
| HEAD 版本号 vs 工作树 | `2.46.0` ≠ `2.47.0` ⇒ **§0.12 判定泄漏** |
| 补做 commit | `d34f303`（先补做，未等爬虫跑完） |
| push | **SSH 一次成功**：`66fb700..d34f303 main -> main`（未走 HTTPS，避开陷阱 30） |
| §0.9 远端复核 | `merge-base --is-ancestor` = **YES**，HEAD == REMOTE == `d34f30340cf396b37e59e181bcf06c9981addc67` |
| 跟踪 ref 同步 | `git update-ref refs/remotes/origin/main` ⇒ 无「假 ahead」 |

## 六、⚠️ 姊妹 KB 状态（处置权在姊妹，本 KB 不代劳）

- `verify_kb.py` 的 **4 项 FAIL 全属 `[inexbot-open]`**：
  md/raw **2077 vs index 944**（差 **1133**）+ 零长度 snippet + 含图反查 73/177。
- 按**陷阱 50**：差 1133 ⇒ 是上游 `04.dev-rt` → `05.dev-rt` **目录改名留下的死缓存**，
  **不会自愈**（增量爬虫从不清理孤儿）⇒ 需姊妹自己决定是否跑其重建脚本。
  **架构上不可达**（不在 index ⇒ proxy 读不到）⇒ 对检索质量零影响。
- 姊妹 KB 本轮 `Last run` 带 `error:`（11-28）⇒ 其报告结论一律作废（§0.6），
  由其自己核对收尾状态。
- 姊妹 KB 本轮 e2e **12/12 全 200** ⇒ 其代理链路正常。

## 七、遗留

**无。** 本轮所有新增物（`scripts/refresh_drift.py` 修复 + `references/shared-proxy-service-pitfalls.md`
§陷阱 51 + 本快照）已在 commit 中入库并推送（HEAD == REMOTE）。

> ⚠️ **收尾后的追加（§0.10 纪律）**：本快照写入 commit `aa0297d` **之后**，
> 又追加了两项**新物**（下一轮 cron 的 agent 必须把它们入库，否则 `git pull` 会静默丢掉）：
> 1. `references/kb-cron-verification-workflow.md` —— 新增「跑完 `refresh_drift.py` 必须核对
>    `url_suffix` 分布」小节 + `orphan md` 的量级判据补充
> 2. `scripts/check_index_field_dist.py` —— **新增常驻探针**（字段分布对账，含 sitemap 实时交叉核对）
>
> **⇒ 下一轮开局按 §0.12 跑那三条命令**（`git status -sb` / HEAD 版本号 / 工作树版本号）
> ⇒ 若 §三/§八 的内容尚未入库 ⇒ **开局即补做**（`git add -A` → commit → SSH push → §0.9 复核）。

## 八、⭐ 给下一轮的**可执行检查项**（本轮新固化的两条）

### 1) 跑完 `refresh_drift.py` → **立刻对账 `url_suffix` 分布**

```python
from collections import Counter
d = json.loads((Path.home()/".hermes/kb/inexbot/index.json").read_text(encoding="utf-8"))
print(dict(Counter(v.get("url_suffix","<none>") for v in d.values())))
# ✅ 期望 {'.html': 547, '/index.html': 15}
#    目录页数必须 == sitemap 里以 "/" 结尾的 zh <loc> 数
```

**为什么必须加这一步**：`refresh_drift.py` 的重建路径曾与 `crawler.py` 增量路径**不同源**
（漏传 `url_suffix`）⇒ 15 条目录页后缀被静默抹掉 ⇒ 目录页引用链接 404，
而 **三个表层检查全绿**（`verify_kb.py` PASS / `check_crawl_state.py` HEALTHY /
引用链接**随机**抽样 60 条全 200 —— 目录页只占 CJK 池 2.7%，随机抽不到）。
⇒ **只有「强制并入全部目录页」的抽样才能抓到它。**
📌 完整案例见共享 pitfalls **§陷阱 51**。

### 2) 通用通则：**对账「字段分布」，别只对账「条目数」**

`build_search_index()` 用的是 `page.get(k, default)` ⇒ **任何调用方忘了传 `k`，
都会静默退回默认值** —— 不报错、不缺条目、不影响条目数，**只影响那一个字段的语义**。

⇒ **任何「重建 / 重刷」类脚本跑完，都要对账「字段分布」**：
- `url_suffix` 分布 vs sitemap 统计
- `url_suffix` 分布 vs 上一轮基线（**逐字节 diff 更省事**：`cmp` 两个 index.json）

⇒ **审查任何 `build_search_index()` 调用方时，逐个核对传给 `page` 的字段集**
（`title` / `description` / `path` / `content_md` / `keywords` / **`url_suffix`**）
与 `crawler.py` 增量路径**完全一致**。
