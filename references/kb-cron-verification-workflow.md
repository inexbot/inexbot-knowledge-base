# KB cron 的真正交付物：验证闭环，不只是「爬虫跑过了」

2026-10-25 沉淀。适用于 `inexbot-knowledge-base` / `inexbot-open-knowledge-base` 的每日 cron。

> 📌 **姊妹 KB 同源**：本文件与姊妹 skill 的
> `inexbot-open-knowledge-base/references/kb-cron-verification-workflow.md`
> **内容同步**（改一份要同步另一份）。姊妹侧文件名可能略有差异，
> 若姊妹侧没有本文件，请把本文件整份复制过去。
>
> 📌 **配套文件**：`references/cron-round-closing-discipline.md` ——
> **「三件每轮都可能出错、且出错时不报错」的动作**
> （四问校验的基线要跟着新增走 / 同步共享文件时只 stage 自己那一个文件 /
> 统计失败次数前先验输入行数 > 0）。

## 核心认知

**「crawler 报 558/558 成功」不是交付物，是起点。**

增量爬虫的「成功」只意味着「raw/ 和 md/ 已存在 → 跳过 → 没报错」。
它对以下三类故障**完全无感**，而这些故障的共同特征是：
**所有表层健康检查全绿，但用户拿到的是坏结果**。

| 故障 | 表层检查表现 | 用户实际体验 |
|---|---|---|
| 上游正文被改 | 558/558 成功 | 检索命中旧内容 |
| 引用链接双重编码 | `/health` 全绿 | **回答里每个链接都 404** |
| md slug 解析失败 | `/health` 全绿 | 正文静默降级成 800 字摘要，附图全丢 |
| sitemap `&amp;` 未转义 | 558/558 成功 | 该页正文永久为空 |
| **proxy 上游 timeout 太短** | **全绿**（health/检索/链接全 PASS） | **长手册类问题随机 502**（2026-10-31 实测 2/4 失败） |

**所以 cron 的交付物应该是「验证闭环」**——爬取 → 漂移探针 → 检索链路实测 →
链接可达性 → **真实端到端请求** → 修复 → 部署 → 回归。历史上两个 KB 的 cron 都在
「爬取成功」就结束了，把上面那几个 bug 留了几周才被发现。

> ⚠️ **2026-10-31 的教训**：前 4 类故障全都能被表层检查抓到，唯独
> **「proxy 上游 timeout 太短」一个都抓不到** —— `/health` 绿灯、检索链路 PASS、
> 引用链接 200，**全绿**，但用户拿到的就是 502。
> **只有真正打一次完整请求（proxy → gateway → LLM）才会暴露。**
> 所以 §5b 是**必需步骤，不是可选项**。

## 标准 cron 流程（6 步）

### 0. 先读上一轮的待办（2026-10-28 新增，最容易被漏掉的一步）

`hermes cron list` 的 `Last run` 字段包含**上一轮报告的全文**，包括它的「待办」清单。

```bash
hermes cron list 2>&1 | grep -A 60 "Last run"
```

2026-10-28 现场：10-27 那轮列了 4 条「待办（本次工具额度用尽，未完成）」——
「部署 proxy 补丁」「提交并推送两处改动」「清理测试进程」「补写 skill 文档」——
**全部跨 session 泄漏了一整天**，直到 10-28 的 cron 扫到 `Last run` 才补做。

**规则**：
- 上一轮有「待办 / 未完成 / TODO」→ 那些就是本次的**前置任务**，先清
- 清不掉 → 报告里**不要**声称相关项「已修复」
- 有新增待办 → 同样要留下可追踪的证据（新 PID / commit hash）

> 💡 这条为什么重要：上一轮 agent 可能**只改了磁盘没部署**，
> 「已修复」的措辞会让下一轮直接跳过 → 补丁永远悬在半路。
> 详见 `references/proxy-runtime-freshness.md` §陷阱 4。

#### ⚠️ 本步还要跑三条**无条件**命令（2026-12-01 实测补）

**不要看 `Last run` 是 `ok` 还是 `error:`** —— 三条都要跑：

```bash
cd <skill repo>
git status -sb                            # ① 工作树脏不脏？
git ls-files --others --exclude-standard   # ② 有没有「报告点名但从没 add」的新增物？
wc -m SKILL.md                             # ③ 逼近 100,000 字符上限了吗？
```

**① 与 ② 必须同时为空**才算「无泄漏」。
⚠️ **别用「HEAD 版本号 == 工作树版本号」当判据** —— 它是**假绿灯**：

| 问 | 覆盖范围 | 能否单独作为「无泄漏」判据 |
|---|---|---|
| 版本号一致（②③ 式检查） | **只有 SKILL.md** | 🔴 **不能** —— 2026-11-30 实测：版本号完全一致，但工作树有 **144 行**未入库 |
| `git status --short` 空 | 所有**已跟踪**文件的改动 | 🟡 部分 —— 漏掉未跟踪的新增物 |
| `git ls-files --others` 空 | 所有**未跟踪**的新增物 | 🟡 部分 —— 漏掉已跟踪文件的改动 |
| **两者都空** | **全部** | ✅ **唯一完整的判据** |

**根因**：版本号只反映「SKILL.md 自身有没有被改」，**它压根不知道
`scripts/` 和 `references/` 下发生了什么** ⇒ 泄漏发生在那些目录时，版本号纹丝不动。
📌 完整论证见共享 pitfalls **§陷阱 52**。

**③ `wc -m SKILL.md`**：SKILL.md 有 **100,000 字符**硬上限，
顶破时 `skill_manage patch` **在动手之前就被拒** ⇒ 那正是你最需要写的时候。
⇒ **接近上限就主动瘦身**（把 references 表格里的历史快照行压成区间摘要，
**不删任何 reference 文件**），别等 patch 被拒才反应。
⚠️ **用字符数（`wc -m`），不是字节数（`wc -c`）** —— 中文 1 字 = 3 字节。
📌 完整处置流程见共享 pitfalls **§陷阱 53**。

#### ⚠️ **余量告急时的「换策略」判据**（2026-12-30 实测）

12-30 那轮 SKILL.md 余量只剩 **258 字符**（顶破在即）⇒ 必须压缩。
但实测**三个压缩优先级同时归零**，最终只净减 **2,050 字符**：

| 优先级 | 为何无收益 |
|---|---|
| ① 压单行超长索引行 | 索引行里唯一纯冗余是**编号枚举**（`全部陷阱号：1,2,…,64`）—— 那些编号**在 reference 文件里由 `### 陷阱 N` 小节标题本身充当索引** ⇒ 行内再列一遍是纯冗余 |
| ② 合并历史快照行 | 索引行**已是单区间形态**（`A … D`）⇒ 没有可合并的第二区间 |
| ③ 删正文里与 references 重复的复述 | 正文与 reference **事实重叠但措辞不同** ⇒ 只能压句式、不能整段删 |

⇒ **通则：余量告急时，先问「三个优先级是不是同时归零了？」**
若是 ⇒ **不要再做逐句压缩**（边际收益递减，且每轮都要重跑 9 个守卫）
⇒ **换策略：把一整节迁到 reference 文件，正文只留指针**
（12-30 的估算：`常见陷阱` 整节迁走可**一次性腾出 ~9,000 字符**）。

⚠️ **不要为了凑数而放宽压缩断言的阈值** —— 那等于把断言退化成「什么都不查」
（§陷阱 47「恒绿守卫」）。**误伤的正确修法是「换更精确的判据」，不是「放松判据」**
（§0.30）。📌 完整方法论见 `references/batch-rewrite-safety.md` **规则 12**。

### 1. 爬取

```bash
python3 ~/.hermes/skills/productivity/inexbot-knowledge-base/scripts/crawler.py
```

### 2. 漂移探针（增量爬虫的必要配套）

```bash
python3 ~/.hermes/skills/productivity/inexbot-knowledge-base/scripts/check_crawl_state.py
```

verdict 三态：`IDENTICAL`（真稳态）/ `CONTENT-DRIFT`（需 `--force` 或 `refresh_drift.py`）/
`CHANGED: N -> M`。**只有 IDENTICAL 才算「无变化」**。

> ⚠️ **`orphan md > 0`（md/raw 数 > index 条目数，但 index 条目数没变）
> = 上游把页面搬了目录**（改了 URL 路径），不是内容变更。
> `crawler.py` 增量爬虫**不会**清理旧 slug → 补跑 `refresh_drift.py`
> （**唯一会清孤儿的脚本**），**且必须重启 proxy**。
> 完整流程见 `references/upstream-url-migration.md`。
>
> ⚠️⚠️ **但「孤儿 > 0」也可能只是「历史死缓存」，不是本轮搬家」** ——
> 判据是**量级**：差 1–几个 = 重建中间态（会自愈，等）；
> **差上百上千 = 上游改名留下的死缓存（不会自愈）**。
> 而且**「本轮 index 条目数有没有变过」才是「本轮刚搬家」的判据**。
> 📌 完整判据见共享 pitfalls **§陷阱 50**。

#### ⚠️⚠️ 跑完 `refresh_drift.py` **必须核对 `url_suffix` 分布**（2026-11-29 实测，本 KB 已修）

> 📌 **`refresh_drift.py` 是唯一会覆盖真变更内容的脚本，但它重建索引的字段集
> 与 `crawler.py` 增量路径「不同源」** —— 历史上漏传过 `url_suffix`
> ⇒ 15 条目录页的 `/index.html` 后缀被**静默抹掉** ⇒ 目录页引用链接 404，
> 而**三个表层检查全绿**。已修复（2026-11-29，commit `aa0297d`）。

**⇒ 跑完 `refresh_drift.py` 立刻跑这条对账**：

```python
from collections import Counter
d = json.loads((Path.home()/".hermes/kb/inexbot/index.json").read_text(encoding="utf-8"))
print(dict(Counter(v.get("url_suffix","<none>") for v in d.values())))
# ✅ 期望：{'.html': 547, '/index.html': 15}（目录页数 = sitemap 里以 "/" 结尾的 URL 数）
# 🔴 若全是 {'.html': N} ⇒ 目录页后缀被抹掉了 ⇒ 引用链接会 404
```

**判据**：**目录页数**必须 == sitemap 里以 `/` 结尾的 zh `<loc>` 数。
`check_sitemap_count.py` 已在统计 sitemap ⇒ 两个数字一对就知道对不对。

> 💡 **通则**：**「重建索引的脚本」必须逐字复用「增量爬取脚本」的字段集。**
> `build_search_index()` 里的 `page.get(k, default)` 写法有个隐蔽风险 ——
> **任何调用方忘了传 `k`，都会静默退回默认值**：
> 不报错、不缺条目、不影响条目数，**只影响那一个字段的语义**。
> ⇒ **任何「重建/重刷」类脚本跑完，都要对账「字段分布」而不只是「条目数」** ——
> 条目数对账抓不到「只丢一个字段」的 bug。
> 📌 完整案例见共享 pitfalls **§陷阱 51**。

### 3. 索引完整性对账（廉价、高价值）

一次 `execute_code` 跑完这几条断言（任一失败都说明有隐藏故障）：

```python
# 零长度 snippet = 抓到 404 空壳页的信号
# description == "Not Found" = 同上
# 空标题 = 丢掉标题 ×4 权重
# key 里含裸 % = 双重编码 / 链接必 404
# index key → md 文件是否可解析（slug 契约）
```

#### ⚠️ 修 bug 前先看姊妹 KB 是否已修（2026-10-29 立规）

两个 KB 是**姊妹关系**（同一套 crawler 逻辑、只换目标站点），
且**姊妹 KB 经常比本 KB 先修好同类问题** —— 2026-10-29 现场：
姊妹 KB 的 `crawler.py` 早已有 `clean_text()`（去 U+200B 零宽字符）和标题兜底链，
而 `inexbot-open` 一直漏着，导致它的 index 卫生指标全面落后：

| 指标 | `inexbot`（姊妹） | `inexbot-open`（修复前） | 修复后 |
|---|---|---|---|
| 含 U+200B 的条目 | 0 | **764** | 0 |
| 空标题条目 | 0 | **39** | 0 |

**规则：动手改 `crawler.py` 之前，先 grep 姊妹 KB 的同名脚本**：

```bash
grep -n "def clean_text\|og:title\|200B" \
  ~/.hermes/skills/productivity/inexbot-knowledge-base/scripts/crawler.py
```

姊妹 KB 有现成实现 → **直接移植**（连注释一起），不要从零重写。

#### ⚠️ 字面零宽字符写进源码会被静默吞掉（2026-10-29 踩坑）

用编辑工具把 U+200B **字面量**写进 Python 源码的字符集时，它**被无声地丢掉了** ——
写完检查发现字符集里只剩 `U+200C U+200D U+FEFF`，`U+200B` 不见了。
不检查就上线，`clean_text()` 会**漏掉最常见的那个零宽字符**，且没有任何报错。

**对策：字符集用显式 codepoint 构造，绝不写字面量。**

```python
_ZERO_WIDTH = "[" + "".join(chr(c) for c in (0x200B, 0x200C, 0x200D, 0xFEFF)) + "]"
```

**写完立刻验证字符集没被吞**：

```python
for i, ln in enumerate(src.splitlines(), 1):
    if "_ZERO_WIDTH" in ln:
        print(i, repr(ln), [hex(ord(c)) for c in ln if ord(c) > 127])
```

#### ⚠️ 改完抽取逻辑 → 离线重建 + 内容完整性核对（零网络）

```bash
python3 scripts/regenerate_from_cache.py --check   # 先看会改哪些
python3 scripts/regenerate_from_cache.py             # 再写盘
python3 scripts/regenerate_from_cache.py --check   # 必须报 rewritten=0 unchanged=N
```

> ⚠️ **`rewritten=0` 只证明「抽取确定性」，不证明「没改坏内容」。**
> 改 `clean_text()` 这类会影响正文的函数时，必须额外做**内容完整性核对**：
> 用新旧两个 extractor 分别抽**未截断**的全文，比对 token 集合（旧 ⊆ 新，丢失数必须为 0）。
> ⚠️ **别用 `content_snippet` 比对** —— 它是截断后的窗口，
> 去掉一个 ZWSP 字符会让 800 字窗口**边界移动** → 长度变化是窗口效应，不是内容丢失。
> 2026-10-29 实测（open KB）：全量 799 页中 774 条完全一致、25 条仅空白差异、
> **分词级 token 丢失数 = 0** ✅

#### ⚠️ `diagnose_byte_change.py` 报 "MIXED" 可能是探针顺序假象（2026-10-29）

`regenerate_from_cache.py` 写盘时会**刷新** `references/.index-snapshot.json`，
于是该脚本拿到的「上次快照」已经是**修复后**的尺寸，
再拿修复前的 `OLD 重建` 去比 → 必然不等 → 报 `MIXED`。

**判读优先级：抓取次数 + `raw/` mtime > 脚本的 VERDICT 措辞。**
只要「crawl log 里 0 次抓取」且「`raw/` 最新 mtime 早于爬取开始」，
上游就不可能动过 —— 那就是纯本地变更。
2026-10-29 实测：`OLD 重建 = 2,453,407` = **恰好等于修复前的 index 尺寸** → 铁证。

#### ⚠️ 手写 slug 契约检查会崩在 `OSError [Errno 36]`（2026-10-29 现场）

自己拼候选文件名时，如果用 `quote(path, safe="")` 作为候选，
**超长中文路径会超过 Linux 255 字节文件名上限** → `Path.exists()` 抛
`OSError: [Errno 36] File name too long` → 检查脚本当场崩掉。

proxy 自己是用 try/except 兜住的（`read_full_content()` 里 `except OSError: continue`），
所以线上不会挂 —— 但**你的检查脚本会挂**。

✅ **最佳做法：直接复用 proxy 的候选生成函数**，别自己复刻：

```python
spec = importlib.util.spec_from_file_location("hsp", "/home/ecs-user/hermes-skill-proxy/hermes-skill-proxy.py")
mod = importlib.util.module_from_spec(spec); sys.modules["hsp"] = mod
spec.loader.exec_module(mod)

for k, v in idx.items():
    path = v.get("path") or k
    for slug in mod._md_slug_candidates(path):     # ← 复用 proxy 的实现
        cand = md_root / f"{slug}.md"
        try:
            if cand.exists():
                hit = cand; break
        except OSError:                              # ← Errno 36 必须兜住
            continue
```

2026-10-29 实测：复用 `_md_slug_candidates()` 后 **558/558 全部解析成功，
`OSError` 吞掉 0 次**（因为第一个候选就命中，根本走不到超长的 `quote()` 候选）。

> 💡 三个 slug 契约副本（proxy / `retrieve.py` / `check_crawl_state.py`）
> 必须保持一致 —— 这正是「复用而不是复刻」的价值。

### 4. 检索链路实测（snippet 长度判据）

用 `scripts/check_retrieval_chain.py`（open skill 自带）跑两个 KB：

- `content_snippet` **> 800** = 正文命中
- **== 800** = 静默降级成 index 摘要 → **BUG**
- **< 200** = 上游本来就是占位页（如伺服报错一行）→ 正常，用 md 实际字节数确认

> ⚠️ **比字符数，不比字节数**（2026-11-08 实测）：中文 1 字 = **3 字节**。
> 例：`0x0050 - 风扇故障报警（未实现）` 的 md = **71 字符 / 157 字节**，
> proxy snippet = **71 字符** → 其实是**全文命中**；比字节（157 ≠ 71）会误判。
> **正确判据（proxy 侧 snippet 字符数 vs md 字符数）**：
> `== 800` → 真静默降级；`== md 字符数` → 全文命中；`< md 字符数` → 命中 4000 上限。
>
> ⚠️ **「反查 md」的归一化必须按 KB 分派**（2026-11-10 实测，
> 见 `references/shared-proxy-service-pitfalls.md` §陷阱 24/25）：
> `inexbot` 的 key 是**已 percent 编码**（只换 `%26`/`%2B`），
> `inexbot-open` 的 key 是**明文中文**（需整体 `unquote`）。
> 用同一条规则套两个 KB → **93 条里 45 条假 miss**，看着像 KB 回归。
>
> ⚠️ **筛选/检测谓词也要先解码**（§陷阱 26）：
> 用 `re.search(r"[一-鿿]", key)` 直接匹配 index key → **恒为空集** → 兜底分支让脚本
> 静默退化成「全库随机抽」，**看起来跑通但测错了东西**。

#### ⚠️ `verify_kb.py` 的「短 snippet」note 要再判一层（2026-10-29 现场）

`verify_kb.py` 会输出：

```
note: 短 snippet  247  inexbot / 示教器 操作手册 / 操作手册  ← 疑似静默降级
```

**这个 note 并不等于「有 BUG」** —— 它只是「长度 < 800」的粗筛。
真正的判别要看 **md 文件的实际字节数**：

| `snippet_len` | md 实际字节数 | 结论 |
|---|---|---|
| `== 800` | — | **静默降级**（index 摘要兜底）→ BUG |
| `< 800` | `== snippet_len` | **正文已完整读取**，只是这一页本身就很短 → 正常 |
| `< 800` | `> snippet_len` | 部分读取 → 查 slug 契约 |

2026-10-29 实测：5 条「短 snippet」note 全部满足 `md_bytes == snippet_len`
（247 / 277 / 418 / 440 / 468 字节），即**磁盘正文被完整取出**，
这些是「示教器无法开机」「伺服错误」这类本身就两三行的 FAQ 页 → **无 BUG**。

核验脚本：

```python
for r in mod.search_single_kb("inexbot", q, 30):
    if len(r.get("content_snippet","")) < 800:
        for slug in mod._md_slug_candidates(r.get("path") or ""):
            c = md_root / f"{slug}.md"
            try:
                if c.exists(): hit = c; break
            except OSError: continue
        disk_len = len(hit.read_text(encoding="utf-8")) if hit else -1
        print(r["title"], len(r["content_snippet"]), disk_len)
```

### 5. 引用链接可达性（本次新增的盲区）

**`/health` 绿灯 + 检索命中 ≠ 用户点得到链接。**
必须实网 curl 注入的 URL，断言全部 HTTP 200。

```python
# 判据：url 里 %25 数量 == 0，且逐条 curl 返回 200
```

### 5b. 真实端到端请求（2026-10-31 新增，**唯一能抓到 timeout 类故障的检查**）

**前 5 步全是「proxy 内部」检查 —— 它们无法发现「proxy → gateway → LLM」这条链路上的问题。**

**2026-10-31 现场**：所有表层检查全绿（`/health` ok、检索链路 PASS、引用链接 12/12 HTTP 200、
index IDENTICAL），但用户问「查冲压工艺手册参数」时**随机 502**。
根因是 proxy 转发到 gateway 的 `timeout=120` 太短 —— **表层检查一个都抓不到**。

**必须真打一次完整请求**（走 8643 → 8642 → LLM）：

```bash
# ⚠️ 客户端 -m 必须大于 proxy 的上游 timeout（现 300）→ 用 -m 360
# ⚠️ 故意用不存在的 model，让 gateway 快速拒绝，从而快速区分两条路径
curl -s -m 360 -o /dev/null -w '%{http_code} %{time_total}s\n' \
  -X POST http://localhost:8643/v1/chat/completions \
  -H 'Content-Type: application/json' -H 'Authorization: Bearer hermes-website-search' \
  -d '{"model":"definitely-not-a-real-model-xyz","messages":[{"role":"user","content":"C1102 控制器 通讯接口 有哪些"}],"max_tokens":16}'
```

**判读表**（`POST /v1/chat/completions`）：

| 现象 | 含义 | 动作 |
|---|---|---|
| **200** | 检索成功 + gateway 返回了 | ✅ |
| **500** | 🔴 **检索真的崩了**（slug 契约断裂 / index 读取异常） | 查 `_md_slug_candidates()` 与 `slugify()` 契约 |
| **502** | gateway 侧超时（**检索多半是成功的**） | 量网关真实耗时 → 与 proxy timeout 比对 |
| `RemoteDisconnected` | 大概率被**并发 restart** 打断 | 查 PID + journal |
| 000 | 客户端 `-m` 给太小 | 用 `-m 360` |

> ⚠️ **「502」不一定是故障** —— 它也可能是 gateway 真的慢。
> **判别方法**：直打 8642（绕过 proxy）量真实耗时。
> 2026-10-31 实测：小 prompt 1.4s / 12k 字符 KB prompt 64s / 35k 字符 135–161s。
> **真实耗时 > proxy 的 timeout → 必然 502，与 KB 无关** → 该调 timeout，不是查检索。

> ⚠️ **单次成功不算通过** —— timeout 类故障是**随机**的（实测 4 次挂 2 次）。
> **同一个问题连打 4 次，全部 200 才算通过。**

#### ⚠️ 两个 KB 的 e2e 探针会**并发打同一个 gateway** → 各自变慢（2026-11-01 实测）

两个 KB 的 cron 都定在 11:00，**两边都会跑 `check_e2e_request.py`**，
它们请求的是**同一个 gateway（8642）**，等于并发压同一个 LLM 后端。

**现象**（2026-11-01 实测）：我那轮 12 次请求（3 查询 × 4 次）跑了 **约 14 分钟**；
期间姊妹 KB 的探针也在跑（11:06 起 `--runs 3`，11:18 又起 `--runs 2`）。
单次请求耗时因此明显拉长（46–145s）。

**判读**：
- **慢 ≠ 故障** —— 先看 `journalctl` 里 POST 的**状态码**，别看耗时
- 2026-11-01 实测：两轮共 21 次请求**全部 HTTP 200**，耗时虽长但零失败
- 只要**状态码全 200**就算过；耗时高只是并发排队，不是 timeout 问题

**对策**：
```bash
# 想看真实耗时而不是排队时间 → 挑姊妹 KB 空闲的时段跑
ps aux | grep -E "check_e2e_request" | grep -v grep
```
> ⚠️ **别因此就放宽 timeout 或降低重复次数** —— 判据是**状态码**，
> 不是耗时。耗时只用来发现「gateway 真的慢到超过 proxy timeout」（那才是 502 的成因）。

#### ⚠️ **index 里的 800 截断 ≠ proxy 的静默降级**（2026-11-02 实测澄清）

两个「800」含义完全不同，混淆会得出相反结论：

| 位置 | 800 的含义 | 判据 |
|---|---|---|
| `index.json` 的 `content_snippet` | **crawler 的设计**（`crawler.py:448` → `content[:800]`） | index 里**恰好 800 是正常的**（本轮 196 条），**不是 BUG** |
| **proxy 检索结果** 的 `content_snippet` | proxy 读 md 全文后的长度（1378–4000） | **只有 proxy 返回恰好 800** 才说明它没找到 md、回落到了 index 摘要 → **静默降级（BUG）** |

> 📌 2026-11-02 实测：index 侧 196 条 `== 800`（正常摘要窗口），
> 但 proxy 侧 25 条检索结果**没有一条 == 800** → **无静默降级** ✅
>
> 💡 只看 index 的 snippet 长度就报「196 条静默降级」是**误判**。
> 静默降级只能在 **proxy 检索链路**上测（进程内 `search_single_kb()`）。

#### ⚠️ **proxy 内存索引有两个结构** —— 比 token 必须用 `_doc_scores`（2026-11-02 实测）

| 结构 | 内容 | 用途 |
|---|---|---|
| `_index_data['inexbot']` | **原始 item dict**（`title` / `description` 是**字符串**） | 看原文 |
| `_doc_scores['inexbot']` | **分词后的 token 集合**（`title_tokens` / `desc_tokens` / `content_tokens`） | **比 token 用这个** |

> ⚠️ 拿 `_index_data` 去比 token → 字段类型不对 → **558 条全不一致的假阳性**。
> 加上「必须用同一套 jieba 规则（`len(w) >= 2`）」，两条都踩会得到完全错误的结论。
>
> 正确判据（本轮实测 **0 不一致**）：
> ```python
> mem = mod._doc_scores["inexbot"][k]
> disk_tok = set(w for w in jieba.cut(disk[k]["title"]) if len(w) >= 2)
> assert disk_tok == set(mem["title_tokens"])
> ```
> （`desc_tokens` / `content_tokens` 同理，三组都比才完整。）

#### ⚠️ **e2e 探针必须「一开始就在后台起跑」，不能放到最后（2026-11-11 实测）**

**§5b 是整个闭环里最慢的一步**：12 次请求 × 30–125s ≈ **10–25 分钟**
（姊妹 KB 并发压同一个 gateway 时更长，11-01 实测跑满 14 分钟）。

2026-11-11 现场：探针在**步骤 5b** 才启动，此时前面已经用掉大半工具预算 →
跑完 10/12 次时撞上**工具调用次数上限** → **最后 2 次「示教器 操作手册 功能说明」
的结果没拿到**，报告里只能写「10/12 已完成，剩余未取得」，变成一个悬案。

**✅ 正确编排：把探针放到轮次最开始，用 `background=true` 起跑，然后一路做别的。**

```bash
# 第 0 步之后立刻起（不要等其它检查跑完）
/usr/bin/python3 scripts/check_e2e_request.py > /tmp/e2e-$(date +%F).log 2>&1
```

用 `terminal(background=true, notify_on_complete=true)` → 立刻返回 session_id；
之后所有离线检查（漂移探针 / 检索链路 / 引用链接 / 反查守卫 / token 比对）
**在它跑的同时并行做完**，最后再 `process poll` 收结果。

| 编排方式 | 结果 |
|---|---|
| ❌ 探针放最后 | 预算耗尽 → 探针未完成 → 结论悬案 |
| ✅ 探针放最前（background） | 跑完所有别的检查时它也差不多跑完 |

> 💡 **顺带收益**：探针在后台跑时，它与姊妹 KB 探针的并发窗口更长，
> 更容易撞出「随机 502」—— 这正是 §5b 存在的意义（timeout 类故障是随机的）。
>
> ⚠️ 收尾时若探针**确实没跑完**（被上限截断），**报告里必须写明「N/12 已完成、
> 剩余未取得」，并写清是哪个查询没跑完** —— 不要含糊成「全过」，
> 也不要含糊成「失败」。下一轮 cron 可在 `/tmp/e2e-<日期>.log` 里看到进度。

#### ⭐ **探针的墙钟预算由「上游单次延迟」决定，不只是「我的工具往返数」**（2026-12-30 实测，§0.32 的第二个实证）

12-11 那条讲的是「探针放最后 → 工具预算耗尽 → 跑不完」。
**本轮实测到另一种成因** —— 即使探针**一开始就后台起跑**（编排做对了），
它**仍然跑不完**：

| 现象 | 数值 |
|---|---|
| 本轮探针完成度 | **2/8**（两次都 HTTP 200：469.9s / 59.6s） |
| 正常单次耗时区间 | 57–108s |
| 本轮最慢单次 | **469.9s**（≈ 4–8 倍正常值） |
| 姊妹 KB 探针 | **8/8 全 200**（57–209s），并发打**同一个 gateway** |

⇒ **根因是上游 LLM 侧本身变慢 + 两个 KB 的探针并发压同一个 gateway**
⇒ 两边叠加 ⇒ 我的探针被挤到队尾 ⇒ **墙钟被拉到 30+ 分钟**。

⭐ **三条可复用的判据**：

1. **姊妹侧全 200 ⇒ 链路健康。** 同一 proxy / 同一 gateway / 同一模型，
   姊妹 8/8 全 200 ⇒ **「我的探针只跑完 2/8」是并发排队，不是 502/timeout 类故障**
   ⇒ **不要据此判定 proxy 坏了而去 restart**（那会打断姊妹正在跑的探针，§陷阱 1）。
2. **单次请求 >300s 就要预期「8 次跑不完」。** 探针的墙钟 ≈
   `次数 × 单次延迟`，而**单次延迟会随上游负载放大** ⇒
   **早启动的价值在于「已完成的 N/8 也是有效证据」**（它证明了
   proxy→gateway→LLM 全链路通），**而不是非要拿到满额**。
3. **收尾报告要如实写「N/M 已完成，均 HTTP 200，其余未跑完」** ——
   **不写「通过」，也不写「失败」**（§5b 末尾那条已有要求，本条补上「并发排队」这一成因）。

⇒ **下一轮的三条处置**：
① 开局先看 `/tmp/e2e-<date>.log` ⇒ **上一轮的探针可能还在跑** ⇒ 不要重复起
② **尽量错开姊妹 KB 的探针时段**
③ 必须并发时 **把 `--runs` 调小**（如 `--runs 2`）⇒ 用「少量但跑完」代替「多但不完整」

#### ⭐ **等探针完成：用日志文件当计数器，别用 `process(wait)`**（2026-12-05 实测）

> 📌 **§陷阱 19 说 `process(wait)` 的超时会被 clamp 到 60s** ——
> 但**光知道这点没用**，还需要知道**替代方案是什么**。
> 2026-12-05 实测：探针跑了约 14 分钟，用 `process(wait, timeout=600)`
> 只换来一次 60s 的空等，**白白浪费一次工具往返**。

**✅ 替代方案：探针是通过 `tee` 写日志的，那份日志就是天然的进度计数器。**

```bash
# 起跑时就带上 tee（本轮用法）
/usr/bin/python3 scripts/check_e2e_request.py 2>&1 | tee /tmp/e2e-$(date +%F).log

# 之后每隔 ~55s 查一次「已完成几次」（不用碰 process 工具）
sleep 55; grep -c "HTTP" /tmp/e2e-$(date +%F).log; tail -2 /tmp/e2e-$(date +%F).log
```

| 想知道的 | 命令 |
|---|---|
| 已完成几次 | `grep -c "HTTP" /tmp/e2e-<date>.log` |
| 最近几条的结果 | `tail -5 /tmp/e2e-<date>.log` |
| 状态码分布 | `grep -oE "HTTP [0-9]+" /tmp/e2e-<date>.log \| sort \| uniq -c` |
| 探针是否还在跑 | `ps -o pid,etime -p <探针PID>`（空输出 = 已退出） |
| 完整判定 | `tail -5` 看有没有 `SUMMARY: 12/12 succeeded` |

**为什么这比 `process(wait)` 好**：
- `process(wait)` 被 clamp 到 60s ⇒ **每次调用最多推进 60s**，14 分钟的探针要 14 次
- 轮询日志 **一次调用就能 sleep 55s + 拿到全部计数**，且能顺带看到**已完成请求的状态码**
  （不必等到最后才知道中途有没有 502）
- 轮询日志还能发现「探针卡住不动」（连续两次计数不变 + 进程还在）—— 这本身是个信号

> 💡 **顺带收益**：`grep -c "HTTP"` 在探针**跑到一半**时就已经能看到
> 「10/12 全 200、0 次 502」⇒ **中途就掌握了大部分结论**，
> 最后一两条没跑完也只是「补齐计数」，不是「悬案」。
> 这正好缓解 §5b 开头说的「探针跑不完 → 结论悬案」的焦虑。

⚠️ **注意**：日志文件是**两边 KB 共用命名**的（`/tmp/e2e-<date>.log`），
姊妹 KB 的探针**也会写同一份日志**（两个 cron 都在 11:00 起跑）——
本轮实测两份探针的行**混在同一个文件里**（12 行全是本库的查询）。
⇒ **判读时按「查询名」区分本库与姊妹**，别把姊妹的行算成自己的 12 次。

#### ⚠️ cron 里**不要用内联脚本**（2026-11-11 实测，两个独立的拦截点）

| 写法 | 结果 |
|---|---|
| `python3 -c "..."` | ⛔ `approval_required: script execution via -e/-c flag` —— **cron 无人能批，卡死** |
| `execute_code` 里 `import` proxy 模块 | ⛔ `ModuleNotFoundError: No module named 'flask'` —— 沙盒 python 没有 flask |
| `execute_code` 里做**纯数据**处理（读 json / 正则 / 计数） | ✅ 可用 |
| **写 `.py` 文件 + `terminal` 跑 `/usr/bin/python3`** | ✅ **通用解法** |

**⇒ 通则：需要跑 Python 时，把逻辑写进文件，用 `/usr/bin/python3 <file>` 执行。**
（`/usr/bin/python3` 有 flask / requests；沙盒 `python3` 和 `execute_code` 都没有。）

```python
# /tmp/token_compare_2026-11-11.py —— 写文件，再 terminal 跑
import importlib.util, sys, json
from pathlib import Path
import jieba
spec = importlib.util.spec_from_file_location("hsp", "/home/ecs-user/hermes-skill-proxy/hermes-skill-proxy.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["hsp"] = mod          # ← 必须
spec.loader.exec_module(mod)     # ← 这里需要 flask → 必须用 /usr/bin/python3
mod.load_all_indexes()            # ← 必须，否则 _doc_scores 为空
```

> 💡 `execute_code` 仍然适合**纯文本/JSON 处理**（数 sitemap 的 `<loc>`、算 sha1、
> 比对两份 md 的 sha1）—— 那些不需要 flask。
> 只有**要 import proxy 模块**时才必须落到 `/usr/bin/python3`。

### 6. 回归 + 部署

改动 proxy 代码后：`sudo systemctl restart hermes-skill-proxy`，
**分两条独立命令**（restart 和 curl 不要链在同一条 `&&` 里，见姊妹 skill 的
「同一条命令里会假性失败」章节），再跑完整回归。

#### ⚠️ **先确认「是不是已经被别人部署了」再决定要不要自己 restart**（2026-11-05 实测）

**上一轮遗留的待办是「unit 已改 `HERMES_TIMEOUT=1800`，但服务没重启 → 线上仍跑 300s」。**
本轮开工第一件事就是查部署状态 —— 结果发现：

```
ExecMainStartTimestamp=Thu 2026-11-05 11:02:58 CST     ← 进程是今天 11:02:58 起的
HERMES_TIMEOUT=1800                                    ← 已经在 environ 里了！
```

**是姊妹 KB 的 cron 在 11:02:58 已经 restart 过 proxy，顺带把 11-04 的待办部署了。**
（证据：`journalctl` 里 11-04 之前是旧 PID，11-05 11:02:58 出现新 PID + `Started`。）

**⚠️ 如果不查就自己 restart，会白白打断姊妹 KB 正在跑的 e2e 探针**
（11:05 时它的探针 PID 1845302 正在跑 4×3 次请求）→ 探针被打成 `RemoteDisconnected`，
反而制造一个**新的**假故障。

**✅ 决策流程（部署类待办的标准动作）**：

```bash
# ① 进程什么时候起的？
ps -o pid,lstart,etime -p $(pgrep -f hermes-skill-proxy.py | head -1)
# ② 目标变量到底在不在？
sudo -n tr '\0' '\n' < /proc/$(pgrep -f hermes-skill-proxy.py | head -1)/environ \
  | grep -E "^(HERMES_TIMEOUT|SKILL_NAME)="
# ③ unit 文件里有没有？
sudo -n grep -n "Environment=" /etc/systemd/system/hermes-skill-proxy.service
```

| 进程启动时间 vs unit 改动时间 | environ 里有目标变量？ | 动作 |
|---|---|---|
| 早于 unit 改动 | ❌ 没有 | **要 restart**（并按陷阱 2 带重试做健康检查） |
| **晚于 unit 改动** | ✅ **有** | ⭐ **已部署 —— 不用 restart** |
| 晚于 unit 改动 | ❌ 没有 | ⚠️ unit 写错了 → 查 `Unknown key name`（陷阱 6） |
| 早于 unit 改动 | ✅ 有 | 代码默认值恰好相同 → 仍建议 restart 让 unit 生效 |

**💡 通则：cron 报告要写「证据」，不是写「我部署了」。**
本轮报告的正确写法是：
> 「restart 是**姊妹 KB 的 cron** 做的（证据：`ExecMainStartTimestamp` = 11:02:58，
> environ 里 `HERMES_TIMEOUT=1800` 在位）。**证据成立即算闭环**，不必重新 restart 打断对方探针。」

**⚠️ 前提**：必须**先查并发**再决定 restart ——
`ps aux | grep -E "check_e2e_request|crawler.py|refresh_drift"` 有输出就说明姊妹在跑，
此时**任何** restart 都是净伤害（陷阱 1）。

> 📌 相关的「补丁写了 ≠ 上线」判据见 `references/proxy-runtime-freshness.md` §陷阱 4；
> 「并发 restart 打断探针」见 `references/shared-proxy-service-pitfalls.md` §陷阱 1。

> ⚠️ 这是**系统级** unit，必须 `sudo -n`（本机免密可用）。
> 不带 sudo 会报 `Interactive authentication required`。
> `systemctl --user cat hermes-skill-proxy.service` **返回不了任何东西**
> —— 它不是 user unit，配置在 `/etc/systemd/system/hermes-skill-proxy.service`。
> ⚠️ 仓库里的 `hermes-skill-proxy.service` 副本是**旧的**
> （`User=inexbot`、`WorkingDirectory=/home/inexbot`，该目录根本不存在）——
> **以 `/etc/systemd/system/` 下的为准**。

#### ⚠️ systemd `Environment=` 块写错 → 4 个环境变量被静默忽略（2026-10-29 修复）

**两个 KB 共用同一个 proxy unit，所以这条对两边都成立。**

unit 里若写成：

```ini
Environment=
  PROXY_PORT=8643
  HERMES_URL=http://localhost:8642
  HERMES_API_KEY=hermes-website-search
  SKILL_NAME=inexbot-knowledge-base
```

**systemd 不支持 `Environment=` 后跟缩进续行** —— 它把 `PROXY_PORT=8643` 当成一个
未知名的 directive key，于是**这 4 个变量全部被丢弃**。
`Environment=` 后接续行是 shell `.env` 的写法，systemd 不认。

**症状**（`journalctl -u hermes-skill-proxy` 反复出现）：

```
hermes-skill-proxy.service:11: Unknown key name 'PROXY_PORT' in section 'Service', ignoring.
hermes-skill-proxy.service:12: Unknown key name 'HERMES_URL' in section 'Service', ignoring.
hermes-skill-proxy.service:13: Unknown key name 'HERMES_API_KEY' in section 'Service', ignoring.
hermes-skill-proxy.service:14: Unknown key name 'SKILL_NAME' in section 'Service', ignoring.
```

`systemctl show hermes-skill-proxy -p Environment` → 输出 `Environment=`（空）。

**正确写法（每行一个 `Environment=`）**：

```ini
Environment="PROXY_PORT=8643"
Environment="HERMES_URL=http://localhost:8642"
Environment="HERMES_API_KEY=hermes-website-search"
Environment="SKILL_NAME=inexbot-knowledge-base"
```

**复现 / 验证（不改线上文件）**：

```bash
systemd-analyze verify /tmp/probe-fixed.service 2>&1 | grep probe-fixed
```

旧写法 → 每行一条 `Unknown key name ... ignoring.`；新写法 → 对该 unit 零告警。

> ⚠️ **`systemd-analyze verify` 要求文件名以 `.service` 结尾**。
> 用 `.fixed` / `.txt` 会报 `Failed to prepare filename ...: Invalid argument`，
> 看起来像「修复无效」其实是文件名问题 —— 先 `cp` 成 `xxx.service` 再验。

> ⚠️ **改 `HERMES_API_KEY` 前先比对**（2026-10-31 更正）：
> 旧文档说「`/etc` 部署版里是被截断的占位符 `hermes...arch`（len=13）」——
> **那是本工具链的输出脱敏（redaction），不是文件里的真实内容**。
> 实测：`char codes` 显示部署版 unit 里是完整的
> `HERMES_API_KEY=hermes-website-search`（len=36 含前缀，值本身 len=21，
> sha256 前 12 位 `23760f4462da`），**与代码默认值、gateway `config.yaml`
> 的 `api_server.api_key` 三处一致**；渲染后的 repo 模板与 `/etc` 部署版**逐字节相同**。
> **不要**因为看到省略号就去「修」这个 key —— 修之前必须用 sha 摘要比对。
> 比对时用 sha 摘要，别把 key 明文打进日志。

> ⚠️ 这个 unit 在 **proxy repo 模板 + `/etc/systemd/system/` 部署版各有一份**，
> **两份都要改**，否则下次 `setup.sh` 重装会把旧写法写回去。

> ⚠️ `/etc/systemd/system/` 下的文件普通用户**不可写**（`PermissionError`）。
> 流程是：读原文件 → 在 `/tmp` 生成修正版 → `sudo -n cp` 覆盖 → `sudo -n systemctl daemon-reload`。
> 覆盖后用 `systemctl show ... -p Environment` 确认 4 个变量都在。

### 6b. 什么时候**必须**重启 proxy（不能只等 5h 自动重载）

| 情况 | 要重启？ |
|---|---|
| 只是正文改了，URL 路径没变 | 不必须 |
| **上游改了 URL 路径**（旧 md 被删） | **必须** —— 旧内存索引指向已删文件 → 404 引用链接 |
| 改了 proxy 代码 | **必须** |
| 改了 `slugify()` / 清洗逻辑 | **必须** —— md 文件名变了 |

判据：`index.json` 的 mtime **晚于** proxy 启动时间 → 内存索引已过期。

```bash
ls -la ~/.hermes/kb/inexbot/index.json
ps -o pid,lstart -p $(pgrep -f hermes-skill-proxy.py | head -1)
```

细节见 `references/proxy-runtime-freshness.md`。

## ⚠️ 两个 KB 的 cron 会并发改同一个 proxy 文件

**这是真实的互相覆盖风险，不是理论问题。**

2026-10-25 现场：改 `hermes-skill-proxy.py` 时，姊妹 KB 的 cron 正在
`git fetch` / `git pull` 同一个 repo。`skill_manage` / `patch` 返回了：

```
_warning: hermes-skill-proxy.py was modified by sibling subagent
          'f2fb7174-...' but this agent never read it
```

**对策**：
1. 动手前 `ps aux | grep -E 'git (pull|push|fetch|merge)|crawler.py'` 看有没有并发作业
2. **patch 之后、commit 之前**必须 `git diff` 复核，确认对方的改动还在
   （本次正是靠 `git diff --stat` 发现 sibling 的 `_md_slug_candidates()` 修复没被覆盖）
3. commit 前再 grep 一次关键函数名，两个 KB 的修复都要在
4. 姊妹 KB 的 SKILL.md 里有同样的警告，**两边都要遵守**

#### ⚠️ 并发改的可能是**你 skill 自己的 SKILL.md**（2026-11-01 新增）

上面的规则针对的是 **proxy repo**。2026-11-01 实测发现：**姊妹 KB 的 agent
会直接写进本 skill 的 `SKILL.md`** —— 我打 version 补丁时收到：

```
_warning: .../inexbot-knowledge-base/SKILL.md was modified by sibling subagent
          'b3c9f7dc-...' but this agent never read it.
```

对方加的是「长手册别把文件名当版本归属」一节（改 JSON 协议工艺章行数 2183→2097），
**我此前从未读过**。

**✅ 处置**：先 `git diff` 看清对方加了什么 → 不冲突就**在对方改动之上增量 patch**
→ 冲突就**不要覆盖**，报告里点名。**尤其别用 `edit` 全文重写。**

> ⚠️ **本 skill 的 cron 每轮都可能撞上这个**（两个 KB 都定在 11:00，
> 且它们会写进彼此的 skill 目录）。把它当常态，而不是意外。
> 详见 `references/shared-proxy-service-pitfalls.md` §陷阱 13。

#### ⭐ **姊妹的「瞬时触碰」变体：警告响了，但 diff 是空的**（2026-12-05 实测）

2026-12-05 实测：`patch` 改 `SKILL.md` 时收到

```
_warning: .../inexbot-knowledge-base/SKILL.md was modified by sibling subagent
          'bb0b7a24-...' but this agent never read it.
```

**但 `git diff --stat` 显示只有我自己的 3 处改动**（version / 页面总数行 / 表格行），
`git status -sb` 也**没有**任何姊妹的未提交内容
⇒ 姊妹的 agent 只是**读了一下**文件（触发了 mtime 变化），
**并没有写入任何内容**。

**⇒ 处置**：**不要因此回滚、不要因此 panic、更不要放弃 patch**。
正确动作是**用 `git diff` 判定「警告对应的内容是否真的在磁盘上」**：

| `git diff` 显示 | 含义 | 动作 |
|---|---|---|
| 只有**我自己的**改动 | 姊妹只是触碰，**没写内容** | ✅ 继续，把自己的改动提交 |
| 出现**我没写过的** hunk | 姊妹真的改了同一个文件 | ⚠️ 读那段内容，在**它之上**增量 patch（§陷阱 13） |
| 姊妹改动与我的**冲突** | 同一处两种写法 | ⚠️ 不要覆盖，报告里点名 |

> 💡 **通则**：**`_warning` 只说明「mtime 变了」，不说明「内容被改了」。**
> 判据永远是 `git diff` —— 它是内容寻址的，不会被 mtime 噪声骗。
> ⚠️ 反过来：**如果 `git diff` 出现了你没写过的 hunk，那你就必须读它**
> —— 哪怕只是「它把表格行换了个顺序」。

#### ⭐ **开局自检也是「顺手」的温床**（2026-12-05 实测，§陷阱 56 第 3 次复发）

§陷阱 56 原本只警告**收尾阶段**。2026-12-05 实测发现违规点**蔓延到了开局**：

> 开局探「沙盒 `python3` 有没有装 `httpx`」时顺手写了
> `python3 -c "import httpx; print('ok')"` ⇒ **当场被 policy 拦下**
> ⇒ 白费一次工具往返（cron 无人能批）。

**⇒ 判据要覆盖「任何阶段」**，尤其是**开局**那种「先确认一下环境」的反射动作 ——
开局自检看着最无害，实际同样是「图省事」。

**✅ 替代方案**（都不需要内联脚本）：

| 想确认 | 用这个 |
|---|---|
| proxy 运行环境是否正常 | 直接跑 `scripts/check_proxy_env.py`（它已经校验环境） |
| 沙盒/系统 python 有没有某模块 | 让**目标脚本自己报**（它的 import 失败就会报错） |
| 纯数据对比 / 统计 | `execute_code` 沙盒（不过 shell 扫描器） |
| 需要 import proxy 模块 / 联网 | 写 `.py` 文件 + `/usr/bin/python3 <file>` |

> 💡 **通则**：**不要为了「确认环境」而单独起一条内联命令** ——
> 真正要跑的那个脚本，本身就会告诉你环境对不对。
>
> ⚠️ **2026-12-30 实测：第 4 次复发，复发点仍在「开局自检」。**
> 本轮开局为确认「python 沙盒有没有某模块」写了
> `/usr/bin/python3 -c "..."` ⇒ **当场被 policy 拦下**
> ⇒ 浪费一次工具往返（cron 无人能批）。
> ⚠️ 注意 `/usr/bin/python3 -c` **也一样被拦** —— 拦的是 `-c` 这个 flag，**不是哪个解释器**。
> ⇒ **判据要写成「任何解释器 + `-c`/`-e` flag 一律被拦」**，
> 而不是「沙盒 `python3 -c` 被拦」⇒ 否则会误以为换 `/usr/bin/python3` 就能绕过。
>
> ⭐ **触发条件是「顺手」而不是「不懂」** —— 复发形态高度一致：
> 都是「就查一下环境 / 就看一眼字段」的反射动作。
> ⇒ **开局自检的标准动作只有三个**：① 跑目标探针（它自己会校验环境）
> ② `execute_code` 做纯数据对比 ③ 写 `.py` 文件 + `/usr/bin/python3 <file>`。
> **没有第四个选项。**

### ⚠️ `patch` 改含疑似密钥的行 → 会把代码**改坏**（2026-10-31 现场）

**症状**：`patch` 改 `hermes-skill-proxy.py` 的配置区后，
`ast.parse` 抛 `SyntaxError: unterminated string literal (detected at line 39)`，
而**第 39 行是 agent 根本没碰过的那行**。

**根因**：工具链的 **secret redaction** 把 `os.getenv("HERMES_API_KEY"` 替换成
`os.get...EY`（中间省略形式），**并把这个被改写的文本真的写进了磁盘**。
脱敏不只是「显示层」—— **它会污染 patch 的输入**。

**对策（4 步）**：
1. 改完**立刻** `ast.parse()` / `py_compile` 验证语法
2. 语法报错行**不是**你改的那行 → 高度怀疑脱敏污染
3. **从 git 取回那行**（`git show HEAD:file` → 按前缀筛出原行 → 替换），**不要重新手打**
   —— 手打会再被脱敏一次
4. 用 **`char codes`**（`[ord(c) for c in line]`）验证 —— 它不受脱敏影响

完整可复制代码见 `SKILL.md` 的「patch 工具写含密钥的行会把代码改坏」一节
与 `references/shared-proxy-service-pitfalls.md` §陷阱 9。

> ⚠️ 同理，**看到输出里的 `hermes...arch` / `hermes...rch` 不要当成截断占位符** ——
> 那是脱敏。先跑 sha 摘要 / char codes 比对再下结论，否则会去「修」一个没坏的东西。

## ⚠️ 工作树里可能有长期未提交的重要改动

2026-10-25 发现：`crawler.py` 的 VitePress v2 alpha 迁移（sitemap 发现 +
`slugify()` unquote + MD5 截断 + `html.unescape()`）**一直在工作树里没进版本库**。
任何人 `git pull` 到旧版都会退回 `config.js` 发现逻辑——那条路在 v2 alpha 上
**已经失效**（sidebar 整个被拆到外部 JS chunk）。

**cron 收尾时应该顺手检查**：

```bash
cd <skill repo> && git status -sb
```

看到 `M scripts/crawler.py` 或一批 `?? references/` / `?? scripts/*.py`，
说明有重要改动没进版本库 → **提交并推送**，否则下次 pull 会静默回退。

#### ⚠️ 上一轮报告说「已完成」但工作树其实没提交（2026-10-29 现场）

**上一轮的 `Last run` 报告里写着「已提交并推送 `c7bbf5e`」，**
但本轮 `git status` 仍显示 3 个文件 `M`（`SKILL.md` /
`references/kb-cron-verification-workflow.md` / `references/proxy-runtime-freshness.md`，
共 217 行新增）—— 也就是说**上一轮提交的是另一个 commit，
本轮这些改动根本没进版本库**。

规律：**报告里的 commit hash 只证明「那个 commit 在库里」，
不证明「工作树此刻是干净的」。** 第 ② 项检查（`git status -sb`）
必须**每轮都独立跑**，不能因为上一轮报告说了「已提交」就跳过。

本次已补做：`a87aa82` → push 首次即成功。

#### ⚠️ 无人值守 cron 下的删除操作会被卡住（2026-10-29 现场）

清理 `/tmp` 下的压测残留时：

```
rm -f /tmp/proxy_chain_test.py /tmp/proxy_reload_test.py ...
→ ⚠️ delete in root path. Asking the user for approval.
```

`/tmp` 属于「root path」，删除需要**用户审批**。cron 场景**没有人能批**
→ 这次清理做不成。

✅ 正确做法：
- **优先清进程**（`kill <PID>`）而不是清文件 —— 进程才是占端口/吃资源的实体，
  残留的 `.py`/`.log` 文件不占端口、不影响服务
- 确需删文件时，**在报告里写明残留清单 + 理由**（如「均为无进程占用的死文件，
  不影响服务，清理需审批故保留」），把决定权交回给用户

> 💡 压测残留**最该盯的是进程和端口**，不是文件。
> 2026-10-29 检查：`ss -ltnp | grep -E "864[0-9]"` 只有 8643 + 8642 →
> 端口干净 → `/tmp` 里的 `.py` 残留**不影响交付**，可以放着。

## 报告该怎么写

用户要的是「知识库更新了没有 + 有什么值得注意的」，不是爬虫日志转录。

好的报告包含：
1. **爬取结果表**（页数/耗时/index 大小/漂移 verdict）
2. **发现并修复的问题**（如果有）——这是最有价值的部分
3. **部署状态**（proxy 是否已重启、健康检查结果）
4. **提醒**（比如「工作树里有未提交的改动，已一并提交」）

坏的报告：把 60 行「跳过（已存在）」日志贴出来。

### ⚠️ 报告里的「已修复」必须附证据（2026-10-28 新增）

**只写「已修复」会被下一个 session 当成「已收尾」而跳过** —— 补丁就永远悬在半路。

写「已修复」时必须同时给出：

| 声称 | 必须附的证据 |
|---|---|
| proxy 补丁已部署 | 新 PID + `ActiveEnterTimestamp`（晚于补丁 mtime）+ 补丁特征 `grep` 结果 |
| 定时器链健在 | `ls /proc/<PID>/task \| wc -l` = **2**（main + timer；=1 说明链断了） |
| 代码已入库 | commit hash + push 成功输出 |
| 链接可用 | 抽样 URL 的 HTTP 状态码数量（如 `20/20 全部 200`） |

2026-10-28 的报告因为给出了「新 PID 1761173 / 启动于 11:08:34 / commit 1b8c523 /
threads=2 / 20 条 URL 全 200」，所以下一轮 cron 能一眼看出状态，不会重复劳动或误判。

## ⚠️ cron 收尾清单（别只跑爬虫就结束）

```bash
# ① 上一轮待办是否已清空（见 §0）
hermes cron list 2>&1 | grep -A 60 "Last run"

# ② 两个 repo 是否有未提交改动
for r in /home/ecs-user/hermes-skill-proxy \
         ~/.hermes/skills/productivity/inexbot-knowledge-base \
         ~/.hermes/skills/productivity/inexbot-open-knowledge-base; do
  echo "--- $r"; git -C $r status -sb | head -5
done

# ③ 遗留压测进程 / 端口占用（应只有 8643 proxy + 8642 gateway）
ss -ltnp | grep -E "864[0-9]"
ps aux | grep -E "proxy_reload|proxy-unbuf" | grep -v grep

# ④ 线上 proxy 是否带最新补丁（补丁 mtime 晚于进程启动 = 没带）
stat -c '%y %n' /home/ecs-user/hermes-skill-proxy/hermes-skill-proxy.py
ps -o pid,lstart,etime -p $(pgrep -f hermes-skill-proxy.py | head -1)

# ⑤ 真实端到端请求（唯一能抓到 timeout 类故障的检查，见 §5b）
#    ⚠️ -m 360（> proxy 的 300s 上游 timeout）；同一问题连打 4 次，全 200 才算过
for i in 1 2 3 4; do
  curl -s -m 360 -o /dev/null -w "%{http_code} %{time_total}s\n" \
    -X POST http://localhost:8643/v1/chat/completions \
    -H 'Content-Type: application/json' \
    -H 'Authorization: Bearer hermes-website-search' \
    -d '{"model":"definitely-not-a-real-model-xyz","messages":[{"role":"user","content":"C1102 控制器 通讯接口 有哪些"}],"max_tokens":16}'
done
```

> ⚠️ 第 ⑤ 项**不是可选项** —— 2026-10-31 证明：其他所有检查全绿的情况下，
> 用户仍可能拿到 502。**timeout 类故障是随机的**，单次 200 也不能证明通过。

> ⚠️ 第 ② 项若看到**姊妹 KB** 的 repo 有未提交改动 —— **不要替它提交**。
> 姊妹 KB 的 cron 正在跑（同一时刻 11:00），它的改动归它自己收尾。
> 只在报告里**指出**即可：「姊妹 KB 工作树有未提交改动，属于其 cron 职责」。
> 2026-10-28 就是这么处理的 —— 姊妹 KB 的 `crawler.py` 工作树版本已含原子写，
> 但未入库；**若它自己的 cron 不提交，下次 `git pull` 会退回非原子写版本**，
> 那正是 proxy 重载链断裂的潜在触发点，值得在报告里点名。
>
> ⚠️ **例外**：`references/shared-proxy-service-pitfalls.md` 是**两个 KB 共用**的文件，
> 本 KB 改了它就**要同步到姊妹仓库**（否则姊妹的版本会缺这条坑）。
> 同步规则见 `references/shared-proxy-service-pitfalls.md` §陷阱 23（方向判定）
> 与 §陷阱 27（**时序**：sync 必须在所有编辑之后，sha1 核对放最后一步）。

### ⚠️ 同步**共享脚本**到姊妹 KB：不要只用「姊妹独有行 = 0」判定（2026-11-23 实测）

> ⚠️ **本条补充 §陷阱 23 的判据。** §陷阱 23 说「姊妹独有行 = 0 ⇒ 可以直接 cp 覆盖」——
> 那条对**共享文档**（`shared-proxy-service-pitfalls.md`）成立，
> 但对**共享脚本**（两个 KB 各有一份同名 `scripts/*.py`）**会误判**。

#### 现场（2026-11-23，修 `check_url_forms.py`）

我方改了 `scripts/check_url_forms.py`（修一个 unpack bug），需要同步到姊妹 KB 的同名副本。
按 §陷阱 23 跑集合差集：

```
sister-only (would be lost by cp): 7
ours-only   (bug fix to propagate): 7
```

⇒ **sister-only = 7 ≠ 0** ⇒ 按 §陷阱 23 的字面判据，**不能 cp 覆盖**。

**但那 7 行「姊妹独有行」恰恰就是需要被替换掉的 buggy 行本身**：

```
SISTER-ONLY: picked = rnd.sample(pool, min(sample_n, len(pool)))
SISTER-ONLY: chosen = {k: v for k, v in picked}
SISTER-ONLY: for k, v in picked:
SISTER-ONLY: if k not in chosen:
SISTER-ONLY: chosen[k] = v
SISTER-ONLY: picked = list(chosen.values())
SISTER-ONLY: print("抽样: %d 条..." % (len(picked), sample_n, forced))
```

⇒ **姊妹没有「独有内容」**，只是**内容不同**。

#### ✅ 正确判据：「变化行是否全部与本次改动相关」

```python
import difflib
hunks = [l for l in difflib.unified_diff(sister.splitlines(), ours.splitlines(), lineterm="", n=0)
         if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))]
# 把「变化涉及的标识符」列出来
related_tokens = ("picked", "chosen", "by_key", "picked_keys")
unrelated = [l for l in hunks if not any(t in l for t in related_tokens)]
if not unrelated:
    sister_path.write_text(ours)     # 安全：全部差异都跟本次改动有关
```

| 判据 | 含义 | 动作 |
|---|---|---|
| `sister-only == 0` | 姊妹是**子集** | ✅ 直接 cp（§陷阱 23） |
| 变化行**全部**与本次改动相关 | 姊妹只是**内容不同**，没有独有内容 | ✅ 可以覆盖 |
| 存在**无关**的变化行 | 姊妹有**真正的独有内容** | ⚠️ 不能覆盖 → 手动合并 |

#### 💡 通则

> **「姊妹独有行 = 0」是「共享文档」的安全判据，不是「共享脚本」的。**
> 脚本在被同步时**本来就会两边不同**（我方在修 bug，姊妹还是旧版）。
> ⇒ 对**脚本**要用「**变化行是否全部相关**」判定；
> 对**文档**才用「姊妹独有行 = 0」。
>
> ⚠️ **别把两者混用**：对脚本套 §陷阱 23 会得到「不能覆盖」的错误结论，
> 于是 bug 修复**只留在一个 KB**，另一个 KB 继续跑着同一个坏脚本 ——
> **而两边跑的是同一个 proxy**，等于没修。

#### ⚠️⚠️ **「方向对了」不等于「内容对」——必须用损坏样本实测两个版本**（2026-11-26 实测）

> 📌 **本条补充上表的判据。** 上表判的是**同步方向**（谁的内容该被采纳），
> 但**判不出「对方的内容对不对」**。一个「内容不同但同样自洽」的版本会被
> 「变化行是否全部相关」判为「可以覆盖」⇒ **把有缺陷的版本覆盖了姊妹。**

**2026-11-26 实证**：我方 11-25 独立重写的 `check_shared_pitfalls_structure.py`
对「末尾孤儿体」损坏样本 **exit 0（假绿！）**，
姊妹较旧的 `SIG_LINES=8` 版 **exit 1（正确报 `DUPLICATE_BLOCK`）**
⇒ **「新版」≠「更好」**（根因：「整段正文 sha256」替代不了「固定长度前缀签名」）。

**⇒ 同步共享脚本的「五步纪律」（造损坏样本 → 两版各跑损坏样本 → 两版各跑完好样本
→ 采纳能报出损坏的那个 → sha1 双向核对）**
完整命令、判读表、三个必避的坑见
**`references/shared-script-sync-direction.md`**。

> ⚠️ **两个样本都要跑**：只跑完好样本查不出**假绿**（漏报真损坏），
> 只跑损坏样本查不出**恒红**（把正常当损坏，§陷阱 47）
> ⇒ **「恒红」与「恒绿」同样无用**。

#### 同步后必须做 sha1 双向核对

```bash
sha1sum <our>/scripts/check_url_forms.py <sister>/scripts/check_url_forms.py
# 两个 sha1 必须完全相同
```

2026-11-23 实测：同步后两侧 sha1 均为 `5041d0e938873a57d572fd4564ab66ca3e6ccfdb` ✅

### ⚠️ 新脚本入库前必须**真跑一次**（2026-11-23 实测，补充 §陷阱 46）

**判据不是「脚本在仓库里」，而是「脚本的**末尾判定行**出现了」。**

```bash
/usr/bin/python3 scripts/check_url_forms.py | tail -5
# ✅ 期望：末尾出现 "VERDICT: ..." 且退出码 0
# ❌ 若只看到头部统计行（url_suffix 分布 / 池子大小）而末尾没有 VERDICT
#    ⇒ 脚本中途崩了（异常被顶层 except 吞掉，仍 exit 1）
```

⚠️ **头部输出正常不能证明跑通** —— 一个在 60% 处崩溃的探针会先打印一屏漂亮的统计行。
⇒ **验收新脚本时，永远 `tail` 一下末尾的汇总/判定行。**

#### ⚠️⚠️ **「新增物」必须用 `git add -A`，不能用 `git add -u`**（2026-11-24 实测）

> 📌 姊妹 KB 侧在 2026-11-24 独立复盘了**连续三轮**（11-21: 5 处 / 11-22: 2 处 / 11-23: 4 处）
> 的同一形态泄漏，得出一个比「记得做」更强的结论。

| 轮次 | 未入库处数 | 上一轮 `Last run` | 是否被它自己报告点名 |
|---|---|---|---|
| 11-21 | 5 | `ok` | ✅ 是（含 2 个 `??` 新增物） |
| 11-22 | 2 | `ok` | ✅ 是 |
| 11-23 | 4 | `ok` | ✅ 是（含 `?? crawl-state-2026-11-23-skill-updates.md`） |

⇒ **三轮的 `Last run` 全是 `ok`**（**没有 `error:`、没有超时、没有任何信号**），
且**每一轮「没入库的东西」恰好就是那一轮自己报告里点名的「新增物」**。
⇒ **这不是偶发失误，是「写报告」排在「commit + push」之后的结构性缺陷。**

**⚠️ 最容易踩的具体那一步**：

> **`git add -u` 不新增未跟踪文件。**
> ⇒ 报告点名的 `??` 新增物（新建的脚本 / 快照）会被**静默漏掉** ——
> `git add -u` 只 stage 已跟踪文件的修改，**新建的 `??` 文件根本不在暂存区**。
> ⇒ **一律用 `git add -A`**，或**显式列出新增物路径**。

```bash
# ✅ 正确：一条命令把「修改 + 新增」都带上
git add -A && git commit -m "<ascii only>"

# ❌ 危险：漏掉报告点名的 ?? 新增物
git add -u && git commit -m "..."     # 新建的脚本/快照不在暂存区！
```

**⇒ 结论（比「记得做」强得多）**：
**凡是需要「下一轮生效」的东西，必须在 commit 之前 `git add`；
收尾必须机械地跑一遍核验清单，而不是依赖「我记得」。**

```bash
# 顺序铁律：改 → add → commit → push → 核验远端 → 写报告
git add -A && git commit -m "<ascii only>"
git push origin main
git merge-base --is-ancestor <commit> refs/remotes/sshcheck/main && echo "IN remote"
git status --short && git ls-files --others --exclude-standard   # 两者都必须为空
```

> 💡 **推论**：cron 的产出**不是报告**，而是**「仓库里多了一次提交」**。
> 报告只是产物；**仓库状态才是交付物**。

### ⚠️ 共享文档同步的最简判据：**两侧 `HEAD` blob 相同 ⇒ 直接 `git apply` 前向 diff**（2026-11-24 实测）

**这是 §陷阱 23 / 45（集合差集判据）之外的第三条路，且是本轮实测最省事的一条。**

**场景**：两个 KB 各有一个 repo，共同维护 `references/shared-proxy-service-pitfalls.md`。
本轮需要把姊妹的改动同步过来。

**判据（比集合差集更快、更安全）**：

```bash
# ① 比两侧 HEAD blob —— 只需 2 次本地 git 调用，零网络
git -C <our_repo>   rev-parse HEAD:references/shared-proxy-service-pitfalls.md
git -C <sis_repo>   rev-parse HEAD:references/shared-proxy-service-pitfalls.md
```

**若两侧输出的 sha 相同** ⇒ 姊妹的工作树是**同基线的干净前向 diff**
⇒ **导出 + apply 即可，零手工合并、零冲突**：

```bash
# ② 在姊妹 repo 里导出「从共同基线到当前工作树」的 diff
cd <sis_repo>
git diff <common_blob> -- references/shared-proxy-service-pitfalls.md > /tmp/sister-shared.patch

# ③ 在本 repo 里 apply（先 --check 再真 apply）
cd <our_repo>
git apply --check /tmp/sister-shared.patch && echo "APPLY_CHECK: OK"
git apply /tmp/sister-shared.patch
```

2026-11-24 实测：两侧 `HEAD` blob 同为 `0341e8d` ⇒ `git apply --check` 通过 ⇒
`git apply` **一次成功、零冲突**（姊妹独有 46 行）。姊妹随后又提交了新块 ⇒
**再跑一次同一套流程**（新基线 blob `c713f68`）⇒ 又是**一次成功、零冲突**。

**⇒ 同步后必须做 sha1 双向核对**（陷阱 37 的三问之三）：

```bash
sha1sum <our>/references/shared-proxy-service-pitfalls.md \
        <sis>/references/shared-proxy-service-pitfalls.md
# 两个 sha1 必须完全相同
```

**⚠️ 什么时候不能用这条路**：

| 情况 | 该用哪条 |
|---|---|
| 两侧 `HEAD` blob **相同** | ⭐ **本条**：`git diff` + `git apply`（最快，零手工合并） |
| 两侧 `HEAD` blob **不同** | 退回 §陷阱 23 / 45 的**集合差集 / 变化行相关性**判据 |
| 同步的是**共享脚本**（同名 `scripts/*.py`） | 用「变化行是否全部与本次改动相关」判据（陷阱 45） |

> 💡 **通则**：**共享文件的同步，优先找「共同基线」** ——
> git 天生就是内容寻址的，**两侧 `HEAD` blob 相同 = 有共同祖先 commit = 可以用 diff 直接搬**。
> 比逐行集合比对更快、也更不容易漏。
>
> ⚠️ 但**「有共同基线」不等于「可以直接覆盖我方」** ——
> 姊妹的工作树只有**它自己那一侧的新增**，我方的独立改动不在 diff 里。
> ⇒ **必须用 `git apply`（增量），不要用 `cp`（覆盖）。**

### ⚠️ 收尾的**时序**比收尾的内容更容易出错（2026-11-10 实测）

> 📌 **本轮（2026-12-10）补充的三件「安静出错」的事** ——
> `--baseline-snapshots` 基线没跟着更新 ⇒ **假红灯**；
> 同步共享文件时 `git add -A` ⇒ **把姊妹的在制品卷进我的 commit**；
> 统计 journal 失败次数 ⇒ **命令没跑成却输出 0**。
> 完整版见 **`references/cron-round-closing-discipline.md`**。

#### ⭐ `check_skill_md_integrity.py --baseline-snapshots` 的基线要**跟着新增走**（2026-12-10 实测）

校验 3 的语义是「**压缩有没有把快照文件删掉**」⇒ 它的正确基线是
**「压缩前 + 本轮新增的快照数」**，**不是**上一轮的数字。

```bash
# ✅ 正确：先数实际值，再拿它当基线
N=$(ls references/crawl-state-*.md | wc -l)
/usr/bin/python3 scripts/check_skill_md_integrity.py --baseline-snapshots "$N"
# 然后跑第 5 问（互补：保证「每个快照都有索引行」）
/usr/bin/python3 scripts/check_snapshot_index_coverage.py
```

**判读**：「期望 N，实际 **N+1**」= 本轮新增了快照 ⇒ **正常**，用 N+1 重跑；
「实际 **N-1**」= **真故障**（查 `git log` 找回）。
⚠️ FAIL 措辞「与基线不一致」**不区分「多了」和「少了」** ⇒ 极易被误读成「删了快照」。
📌 完整版见 `references/cron-round-closing-discipline.md` §一。

#### ⭐ 同步共享文件时**只 stage 自己那一个文件**（2026-12-10 实测）

姊妹库的工作树里可能有**她自己的在制品**（本轮实测 4 项）⇒
**用 `git add -A` 会把她的半成品一起提交进我的 commit**。
⇒ **一律 `git add references/shared-proxy-service-pitfalls.md`（单个路径）**，
共享内容用增量 `git apply` 搬（§0.11 笔记②），绝不 `cp` 覆盖。

**判据要带 repo 归属**：**姊妹 repo 脏 ≠ 本库漏提交**；**本库脏 ≠ 姊妹漏提交**。
报告里要写明「我核过了、但我没动它」。

#### ⭐ 统计失败次数前**先验输入行数 > 0**（2026-12-10 实测，陷阱 57）

`grep -c` 对「无匹配」和「无输入」返回**同一个 0** ⇒
**命令失败与「真的零错误」在输出上无法区分**。
⇒ **`grep -c` 之前先 `wc -l` 看输入行数**：**输入 0 行 + 输出 0 个匹配 = 可疑**。
📌 完整版见 `references/cron-round-closing-discipline.md` §三。

**跨 session 泄漏已复发 5 次**（10-27 / 10-28 / 10-29 / 11-06-11-07 / 11-09），
根因从来不是「忘了做」，而是**做的顺序**：

| 顺序 | 风险 |
|---|---|
| ❌ 「改 → 写报告 → commit → push」 | 报告太长时**很可能在 commit 之前被打断**（429 / 额度耗尽 / 工具上限）⇒ 改动泄漏 |
| ✅ 「改 → **commit → push** → 写报告」 | 收尾动作先完成；报告里写的 commit hash **当场就是真的** |

⇒ **硬规则：commit + push 放在生成报告正文之前。**
⇒ 报告里引用 commit hash 时，那个 commit **已经推上去了**。

**双仓库都要独立核验**（本 KB 一个、姊妹 KB 一个）：

```bash
for r in ~/.hermes/skills/productivity/inexbot-knowledge-base \
         ~/.hermes/skills/productivity/inexbot-open-knowledge-base; do
  echo "--- $r"; git -C $r status -sb | head -5; git -C $r log --oneline -2
done
```

**共享文件的 sha1 核对要放最后** —— 同步后又编辑会再次分叉（§陷阱 27）。

### 🔴 补充：**连续两轮复现、且两轮 `Last run` 都是 `ok`** ⇒ 「三问」必须**无条件**跑（2026-11-28 实测）

| 轮次 | 未入库处数 | 上一轮 `Last run` | 泄漏内容是否 = 上一轮报告点名的「新增物」 |
|---|---|---|---|
| 11-26 | 3 文件 175 行 | **`ok`** | ✅ 是 |
| **11-27** | **3 文件 168 行** | **`ok`** | ✅ 是 |

⇒ **连续两轮、`Last run` 全是 `ok`、泄漏内容全是上一轮自己点名的「新增物」。**
⇒ 这**不是**「上一轮被打断」造成的（`ok` = 没被打断），
而是**「新增物排在 commit 之后」这个结构性缺陷**（陷阱 44）的稳定复现。

**⇒ 结论（三条命令必须无条件跑，不看 `Last run`）**：

```bash
cd <skill repo>
git status -sb                          # ① 工作树脏不脏？
git show HEAD:SKILL.md | grep '^version:' # ② HEAD 版本号
grep '^version:' SKILL.md                # ③ 工作树版本号（②≠③ ⇒ 上一轮规则没落地）
```

**② ≠ ③ ⇒ 判定为泄漏 ⇒ 开局即补做**（`git add -A` → commit → SSH push → §0.9 复核），
**不要等爬虫跑完** —— 泄漏越早补，代价越小。

> 💡 **2026-11-28 实测**：② = `2.44.0`、③ = `2.45.0` ⇒ 不等 ⇒ 判定泄漏
> ⇒ 补做 commit `d8e7f7f` + SSH push **一次成功**（`49964bb..d8e7f7f`）
> ⇒ §0.9 复核 HEAD == REMOTE == `d8e7f7f` ⇒ `git update-ref` 同步陈旧跟踪 ref。
>
> ⚠️ **本轮再次证明 SSH push 通道可用且稳定**（陷阱 30）：
> 两次 push（`d8e7f7f`、`66fb700`）**各一次成功、零重试**。
> ⇒ **默认走 SSH**（`git push git@github.com:owner/repo.git main:main`），
> 别在 HTTPS :443 上等 130s 超时。

### ⚠️ 姊妹 KB 的 `Last run` 带 `error:` ⇒ 它的报告结论**一律作废**

`hermes cron list` 里**两个 KB 的条目都要看**（姊妹的 `Last run` 在自己的条目下）。
姊妹带 `error:` ⇒ 按 §0.6，**它那份报告里的一切结论（已提交 / 已推送 / 遗留：无）都当作未完成**，
由姊妹自己核对。**本 KB 不要替它补做**（陷阱 14 的分类表），
只在报告里点名：「姊妹 KB 上一轮被中断，其收尾状态需自行核对」。

### ⚠️ 姊妹 KB 的 `verify_kb.py` 失败：先分清「中间态」还是「死缓存」

`verify_kb.py` 同时检查两个 KB，失败项带 `[KB 名]` 前缀分组。
**只有 `[inexbot]` 分组下的失败才算本 KB 的回归。**

⚠️ 但姊妹侧的失败**要按孤儿量级分两类**（2026-11-28 实测更正）：

| 孤儿量级 | 形态 | 会自愈吗 | 本 KB 该做什么 |
|---|---|---|---|
| 差 1–几个 | 姊妹的**重建中间态** | ✅ 会 | 什么都不做（等） |
| **差上百上千** | 上游**目录改名**留下的**死缓存** | 🔴 **不会** | 报告里点名，让姊妹自己决定是否 `refresh_drift.py` |

2026-11-28 实测：姊妹 `md/raw 2077 vs index 944`（差 **1133**）
⇒ 根因是上游 `04.dev-rt` → `05.dev-rt` **改名** ⇒ **死缓存，不会自愈**
⇒ **11-27 那轮把它记成「重建中间态」是误判**。

> 📌 完整判据见共享 pitfalls **§陷阱 50**。

### ⚠️⚠️ 「把规则写下来」≠「规则被执行」—— 规则本身也要**先 commit**（2026-11-12 实测，跨 session 泄漏第 6 次）

11-11 那轮**已经把「commit + push 必须在报告正文之前」这条规则写进了 SKILL.md**
（工作树里 `version: 2.26.0` 的「编排铁律」小节就是它）——
**但那条规则自己也没进版本库**。

⇒ 下一轮读到的仍是**旧版 SKILL.md**（HEAD 里是 `version: 2.25.0`），
于是又按旧顺序执行 → 又被打断 → 又泄漏。
⇒ **写规则的那一轮被打断，等于规则从来没存在过。**

#### 判别方法（每轮独立跑，零成本）

```bash
cd <skill repo>
git show HEAD:SKILL.md | grep '^version:'   # HEAD 里的版本号
grep '^version:' SKILL.md                    # 工作树里的版本号
```

**两个版本号不一致 ⇒ 上一轮的规则没落地**（工作树比 HEAD 新）。

#### ⭐ 时戳自检（最有效的一招）

```bash
git log -1 --format='%ci'          # 最后一次 commit 的时间
stat -c '%y %n' SKILL.md references/*.md   # 各文件的工作树 mtime
```

**若文件 mtime 晚于最后一次 commit 的时间 ⇒ 那几处改动就是「报告写完之后才补的」**
⇒ **最容易被下一轮的中断丢掉**。

2026-11-12 实测：11-11 的 commit 时间是 **11:14:41**，
而三处改动的 mtime 是 **11:20:50 / 11:21:16 / 11:22:29** —— 全部晚于 commit ⇒ 全部丢失。

#### ✅ 强化后的硬规则

1. **「写规则」这个动作本身必须第一个 commit** —— 不能和内容改动混在一个 commit 里
2. **规则 commit 完成后立刻 `git push`**（别攒到轮次末尾）
3. 收尾顺序永远是：**改 → commit → push → 写报告正文**
4. 报告正文里**不要**先写「已提交」再去 commit —— 顺序反了就会被 429 / 工具上限打断

> 💡 **推论**：cron 的产出**不是报告**，而是**「仓库里多了一次提交」**。
> 报告只是产物；**仓库状态才是交付物**。报告写得再漂亮，
> 如果仓库没多 commit，**下一轮拿到的还是旧世界**。

## ⚠️ 结论要区分「已证实的故障」和「我怀疑的故障」

2026-10-27 现场：看到 journal 里 48 小时没有 proxy 重载记录，
一度断定「定时重载链断了，线上 48 小时用的是过期索引」。
深挖后**推翻了** —— systemd 下 stdout 块缓冲，小段输出几十小时不刷进 journal；
加 `PYTHONUNBUFFERED=1` 实测 10s 间隔重载**完全正常**。

**教训**：
- 中途的推测**不要**直接写进报告当结论 —— 先做完证伪实验再落笔
- 补丁本身可以照样打（加固无坏处），但**定性**要改口：
  「已发生 48 小时不重载」→ 「重载链遇异常会断裂，已加固」
- 报告里如果写了未经证实的因果，要明确标注是**推测**还是**实测**

判定某个行为「坏了」之前，先确认**观测手段本身**是否可信
（本次的观测手段 = journal，而 journal 因为缓冲不可信）。
这跟「增量爬虫报成功不代表上游没变」是同一类错误的两个方向：
一个是被假绿灯骗了，一个是**被假红灯骗了**。

## 无变化时也要说点什么

如果确实零变化（IDENTICAL + 全部检查通过），**不要静默**——
cron 的交付物是「已确认无变化，且无隐藏故障」。报告应该短：

> 558/558 成功，漂移探针 IDENTICAL，检索链路与链接可达性 17 项检查全 PASS，无变化。

这比沉默更有价值：它证明**今天没人偷偷把链路搞坏**。
