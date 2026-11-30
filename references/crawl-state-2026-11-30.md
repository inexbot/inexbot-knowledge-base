# 纳博特知识库（inexbot）基线快照 — 2026-11-30

> 本轮：**上游零变化 → 562 持平**（连续 **39** 次）+ **开局补做 11-29 的跨 session 泄漏**

## 一、上游状态

| 项 | 值 | 判读 |
|---|---|---|
| 页面总数 | **562** | 与 11-25 ~ 11-29 持平（连续 **39** 次） |
| sitemap zh `<loc>` | **562** | == 本地 index 条目数 ⇒ 上游**无新增也无下线**（独立于本地缓存的佐证） |
| sitemap total `<loc>` | 1109 | zh 562 + en 547 |
| index.json | **1,764,667 bytes** | sha12 `3e710a359b8e`（**与 11-29 逐字节相同**，`cmp` 证实 BYTE_IDENTICAL） |
| md / raw 文件数 | 562 / 562 | == index 条目数，孤儿 **0** |
| `url_suffix` 分布 | `{'.html': 547, '/index.html': 15}` | ✅ 与 11-29 基线**一致** |

## 二、漂移

`check_crawl_state.py` verdict = **IDENTICAL**（抽样 25 页 → **SAME 25/25**，无 IMG_ONLY）。
`crawler.py` 562/562 成功、0 失败、耗时 3:22（**全部命中 raw 缓存**，0 次网络抓取）。

⇒ **上游零变化**，无需跑 `refresh_drift.py`。

## 三、⭐ 开局补做：11-29 的跨 session 泄漏（第 15 次复发）

11-29 那轮 `Last run` = **`ok`**（根本没被打断），但工作树实测有 **4 处未入库**：

```
 M references/crawl-state-2026-11-29.md        (+41)
 M references/kb-cron-verification-workflow.md (+34)
 M scripts/check_crawl_state.py                 (+4)
?? scripts/check_index_field_dist.py            (新增 159 行)
```

**时戳自检命中（§0.7）**：11-29 的 commit 时间 `11:21:11`，而 4 处改动 mtime 是
`11:22:17` / `11:22:36` / `11:22:45` / `11:22:49` —— **全部晚于 commit** ⇒
**「报告写完之后才补的」改动，全部没进库** ⇒ 下次 `git pull` 会静默丢掉。

⇒ **处置（一次成功）**：`git add -A` → commit `5a78f6c` → **SSH push 一次成功**
（`aa0297d..5a78f6c`）→ §0.9 直查远端复核 **HEAD == REMOTE == `5a78f6c`**
（`merge-base --is-ancestor` = YES）→ `git update-ref` 同步陈旧跟踪 ref。

⚠️ **教训再次印证（§0.12）**：**「上一轮 `Last run` = `ok`」恰恰是最危险的形态** ——
它让 §0.6/§0.10 的「被打断 ⇒ 报告结论作废」判据**完全不触发**，
于是**根本没有理由去查**。⇒ **开局三问必须无条件跑**：

```bash
git status -sb                          # ① 工作树脏不脏？
git show HEAD:SKILL.md | grep '^version:' # ② HEAD 版本号
grep '^version:' SKILL.md                # ③ 工作树版本号（②≠③ ⇒ 上一轮规则没落地）
```

本轮实测：② = `2.48.0`、③ = `2.48.0`（版本号一致，**因为泄漏的是新增文件+文档而非 SKILL.md**）
⇒ **版本号一致也不能证明没泄漏** ⇒ 判据**必须**包含 `git status --short` 本身。

## 四、验证闭环（本轮全部实测）

| 检查 | 结果 |
|---|---|
| `crawler.py` | **562/562** 成功，0 失败，耗时 3:22（全命中 raw 缓存，0 次网络抓取） |
| `check_crawl_state.py --sample 25` | **IDENTICAL**，SAME 25/25，missing md 0 / orphan md 0，health OK |
| `check_sitemap_count.py` | **PASS**：zh **562 == 562**（total loc 1109） |
| `check_index_field_dist.py`（新增探针） | **PASS**：`{'.html': 547, '/index.html': 15}`，sitemap 实时交叉核对目录页 **15 == 15** |
| `check_short_snippet_class.py` | **PASS**：132 条短 snippet **全是**「常见问题/伺服报错」占位页，空壳页 **0**，md 无法定位 0 |
| `verify_kb.py` | `[inexbot]` **全 PASS**（562/562 slug 契约、含图可反查、零长度 snippet 0、无裸 `%`） |
| `check_citation_links.py` | **75/75 全 200**（含全部 **15 条目录页**，强制并入样本） |
| `check_retrieval_chain.py` | **PASS**：**真静默降级 0**，md 全部可定位 |
| `check_url_to_index_key.py` | **94/94** 反查命中，真静默降级 **0**（39 全文 + 55 命中 4000 上限） |
| `check_token_consistency.py` | 两个 KB **token 级 0 不一致**（内存 562/944 == 磁盘 562/944，key 集合相同） |
| `check_proxy_env.py --units` | 线上进程 5 个变量**三处一致**（进程 environ / `/etc` unit / repo 模板） |
| `check_reload_timer.py` | 重载链**存活**：定时器 tid=2125280，**11-30 11:07:19 触发**，下次 16:07:19；内存 562 == 磁盘 562 |
| `check_url_forms.py` | **两个 KB 均为 DUAL（两套并存）** ⇒ **不改代码**，保留 `url_suffix` 兼容层 |
| `check_shared_pitfalls_structure.py` | 两库**结构完好**（51 节 / 110 子标题 / 2870 行，sha1 两侧同为 `769d3fe0f5c7`） |
| journal（按当日切片） | **0 × 500、0 × 502、0 × Unknown key name、0 × Traceback** |
| **端到端 `check_e2e_request.py`** | **12/12 全 200**，**0 次 502**（区间 44.0–357.5s；姊妹 KB 同窗口亦 12/12 全 200） |

## 五、上游「URL 形态」：仍是「两套并存」⇒ 不改代码

`check_url_forms.py`：
- **inexbot**：bare ✅ / `.html` ✅ / `/index.html` ✅ ⇒ **DUAL**
- **inexbot-open**：bare 30/30 ✅ ⇒ **DUAL**（姊妹 KB **未受影响**）

⇒ 按处置原则表：**形态放宽 ⇒ 不改代码**（现状已可达）。
⚠️ **绝不因「裸形态现在能用」就删掉 `url_suffix` 兼容层**（§陷阱 43：上游形态是反复漂移的变量，
一周内切过两次且方向相反；保留后缀在两种路由下都可达 ⇒ 零成本更稳）。

## 六、⚠️ `verify_kb.py` 的 4 项失败**全属 `[inexbot-open]`** ⇒ 非本 KB 回归

| 失败项 | 判读 |
|---|---|
| md 文件数 == index 条目数 | 姊妹 KB **md/raw 2077 vs index 944** |
| raw 文件数 == index 条目数 | 同上 |
| 无零长度 snippet | 同上（死缓存带来的历史噪声） |
| 含图 md 全部可从 index 反查 | 同上 |

**⚠️ 量级判据（§陷阱 50，本轮实测复核）**：
- 姊妹 KB **md − index = 1133**、**raw − index = 1133**
- ⇒ **差上千 = 上游改名留下的死缓存**，**不会自愈**（差 1–几个才是「重建中间态」）
- 孤儿 md **1226** 个，样本形如 `04.控制器-01.示例-01.自定义指令-…`
  ⇒ 上游把 `04.dev-rt` → `05.dev-rt` 之类目录改名 ⇒ 旧 md 成了**架构上不可达**的死缓存
- ⇒ **处置权在姊妹 KB**（本 KB **不替它跑** `refresh_drift.py` —— 那会动它的缓存）

## 七、共享 pitfalls 同步

两侧 `references/shared-proxy-service-pitfalls.md` **sha1 完全相同**（`769d3fe0f5c7`，87345 字符）
⇒ **无需合并**（结构比对四问全等：164 标题 / 188 围栏 / 264 表格行 / 45 命令）。

## 八、遗留

**无。** 本轮全部新增物（`scripts/check_index_field_dist.py` + `SKILL.md` 表格登记 +
`references/kb-cron-verification-workflow.md` 补充 + 11-29 快照追加 + 本快照）
**已全部 commit `5a78f6c` 并经 §0.9 复核落地远端**（HEAD == REMOTE == `5a78f6c`）。

> ⚠️ **姊妹 KB 侧仍待处理**（不属本 KB 职责，仅记录）：
> `inexbot-open` 的 1133 个死缓存 md/raw 需要姊妹自己跑 `refresh_drift.py` 清理；
> 姊妹 KB 工作树当时为 `ahead 2`（未 push）—— 由姊妹自己的 cron 收尾。
