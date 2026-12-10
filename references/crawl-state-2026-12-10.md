# 纳博特知识库爬取报告 — 2026-12-10

## 一、爬虫结果：上游零变化，565 持平（连续第 8 次逐字节一致）

| 项 | 结果 |
|---|---|
| `crawler.py` | **565/565 成功，失败 0**（全缓存命中），耗时 **3m14s**（11:00:36 → 11:03:52） |
| `index.json` | 565 条 / **1,780,038 bytes** / sha12 `9f0161f1a09b` — **与 12-09 逐字节相同** |
| md / raw | 565 / 565；`check_crawl_state.py` 判定 **IDENTICAL**（SAME 25/25） |
| 网络抓取次数 | **0**（日志「跳过（已存在）」= 565，实际抓取 = 0）⇒ 上游零变更 |
| 姊妹 KB | 944（`inexbot-open` 并发同窗口运行） |

**独立佐证**（不依赖本地缓存）：`check_sitemap_count.py` → 上游 sitemap 总 `<loc>` **1112**、
zh **565** == 本地 **565** ⇒ **上游既无新增也无下线**。

## 二、验证闭环：全绿

| 检查 | 结果 |
|---|---|
| 端到端（proxy→gateway→LLM） | **12/12 全 200**，0×502，耗时 **40.2–139.2s**（avg 77.9s） |
| journal（当日显式时间戳窗口） | 209 行；请求 **27×200** + 4×404（裸路径探测，预期）；**0×500、0×502、0×Traceback、0×RemoteDisconnected、0×Read timed out** |
| 漂移探针 | **IDENTICAL**（SAME 25/25），index 逐字节未变 |
| 引用链接实网 | **75/75 全 200**（含全部 15 条目录页），网络错误 0 |
| 检索链路 | 真静默降级（==800）**0**；短正文 9 条（伺服报警占位页，md 字符数 == snippet 字符数 ⇒ 全文命中） |
| URL → index-key 反查 | **94/94**；no-md lookup 0；双重编码 `%25` = 0 |
| token 级一致性 | 两库均 **0 不一致**（inexbot 565 / inexbot-open 944，key 集合相同） |
| proxy 新鲜度 | 内存 **565 == 磁盘 565** ⇒ **无需重启**；重载链存活（定时器 tid=2252916，上次 08:22:37，下次 13:22:37） |
| proxy 环境变量 | 线上 5 变量 + 两份 unit **sha12 三处一致**（`HERMES_TIMEOUT` sha12 `e49ec846db75` = 1800s） |
| 索引字段分布 | `url_suffix` 分布 `{'.html': 550, '/index.html': 15}` == 上游 sitemap 目录页数 **15** |
| 上游「URL 形态」 | **DUAL**（两库皆然）⇒ **不改代码**，保留 `url_suffix` 兼容层（§陷阱 43） |
| `verify_kb.py` | **本库 `[inexbot]` 0 失败**（4 项失败全属 `[inexbot-open]` 死缓存，§陷阱 50） |
| 守卫脚本 | 四问 + 第 5 问（快照覆盖 **40/40**）+ 两个回归测试（REGRESSION_OK）+ 共享 pitfalls 结构自检（两库各 57 sections）全 PASS |
| 短 snippet 分类 | 132 条**全部是伺服报错占位页**（正文本身就短）⇒ 空壳页 **0** |

> ⚠️ `check_url_forms.py` 打印的 5 条 `FAIL html 404` **不是故障** —— 那是**目录页**
> （`url_suffix` = `/index.html`，拿 `.html` 去打当然 404）⇒ 已由 `check_citation_links.py`
> 的 **75/75 全 200** 交叉验证（§二 探针「假 FAIL」判读表）。

## 三、本轮两个真实发现

### ① ⭐ 新陷阱 57：`journalctl --since "today 00:00"` **解析失败** ⇒ `grep -c` 恒为 0 ⇒ **假绿灯**

本轮统计当日 journal 的 500/502 计数时用了这个看起来很自然的写法：

```bash
sudo -n journalctl -u hermes-skill-proxy.service --since "today 00:00" --no-pager 2>/dev/null \
  | grep -oE "HTTP [0-9]{3}|500|502|Traceback|ERROR" | sort | uniq -c
```

⇒ 输出**只有一个 `0`**，看起来像「今天零错误」。**但那是假的。**

**根因**：`journalctl` 的 `--since` 解析失败时**只往 stderr 打一行错误然后正常退出**：

```
$ journalctl -u hermes-skill-proxy.service --since "today 00:00" --no-pager 2>&1 | cat -A
Failed to parse timestamp: today 00:00$
```

**两个放大因素叠加**：
1. **`2>/dev/null` 把这行错误吞了** ⇒ 屏幕什么都不剩，**只剩 `grep -c` 的 0**；
2. **`grep -c` 对「无匹配」和「无输入」返回同一个 0** ⇒
   **「解析失败」与「今天确实零错误」在输出上完全无法区分**。

⇒ **这是一个「恒绿」的守卫** —— 它**永远不会报红**，所以永远不会被怀疑。

**✅ 实测对照表**（本机 `journalctl` 接受的形式）：

| 写法 | 结果 |
|---|---|
| `--since "today 00:00"` | ❌ **`Failed to parse timestamp: today 00:00`** |
| `--since "today"` | ✅ 19 行 |
| `--since "2026-12-10 00:00:00"` | ✅ 19 行（**最稳**） |
| `--since "3 days ago"` | ✅ 678 行 |
| `--since "11:00"` | ✅ 13 行 |

**✅ 修法**：① 时间戳用**显式日期时间**；② 按当前进程启动时间切片（姊妹 KB 纪律）；
③ **把 stderr 并进 stdout**（`2>&1`）并断言输出里没有 `Failed to parse`。

> ⭐ **通则：「恒绿」的守卫比「恒红」的守卫更危险** ——
> 恒红（§陷阱 47）每次报红 ⇒ 告警疲劳，但**至少会被人看见**；
> 恒绿（本条）**永不报红** ⇒ 没人会去看它 ⇒ **它守护的东西早坏了没人知道**。
> ⇒ **判据：任何「统计失败次数」的检查，都必须先验证「这条命令真的跑起来了」** ——
> `grep -c` 之前先 `wc -l` 看**输入行数是否 > 0**：
> **输入 0 行 + 输出 0 个匹配 = 可疑，而不是「零错误」。**

📌 已写入共享 pitfalls **§陷阱 57**（两个 KB 的 `shared-proxy-service-pitfalls.md` 已**逐字节同步**，
sha1 `e027229cb51526bddea3a02db9cc2648bf702489`），并已加进 SKILL.md 的「最会改变操作方式的条目」索引行。

### ② 开局无泄漏 + 本轮无新增物（对照 §0.10 / §0.13 的判据）

§0.13 强调「版本号一致是**假绿灯**」—— 本轮**不**依赖版本号，而用完整判据：

```bash
git status -sb                            # → ## main...origin/main（无 M、无 ??）
git ls-files --others --exclude-standard   # → 空
git show HEAD:SKILL.md | grep '^version:' # → 2.62.0
grep '^version:' SKILL.md                  # → 2.62.0（辅助信号）
```

⇒ **两者都空** ⇒ **无跨 session 泄漏**（§0.13 的唯一完整判据）。
本轮**也没有新增物**（报告点名的两个文件 —— 共享 pitfalls 与 12-10 快照 —— 均在 commit 前入库）。

> 📌 **注**：本轮开局还额外核了**姊妹库**的工作树 —— 她有 4 个未入库的在制品
> （`SKILL.md` / `.index-snapshot.json` / 3 个新增文件）⇒ **那是她自己的在制品，不是我的泄漏**，
> **未被触碰**。共享文件用**增量 `git apply`** 单独提交，零冲突。

**§0.9 远端复核**（不依赖 HTTPS）：`git fetch git@github.com:… main:refs/remotes/sshcheck/main` →
`merge-base --is-ancestor HEAD refs/remotes/sshcheck/main` = **YES**，
且 `rev-parse HEAD` 与 `rev-parse refs/remotes/sshcheck/main` **同为 `b14e74519f25…`**
⇒ 上一轮（12-09）的 push **真的落地**了。

## 四、提交与推送（§0.9 远端复核）

| commit | 内容 |
|---|---|
| （上一轮） | `b14e745` — 12-09 快照 + SKILL.md 压缩（v2.62.0） |
| **本库 `e095caa`** | 12-10 快照 + 共享 pitfalls §陷阱 57 + SKILL.md 索引行更新（v2.63.0）—— 3 文件 211 行 |
| **姊妹库 `eaee87e`** | 仅同步共享 pitfalls §陷阱 57（1 文件 74 行）—— **姊妹她自己的在制品（SKILL.md / `.index-snapshot.json` / 3 个新增文件）未被触碰** |

**共享文件一致性**：两库的 `references/shared-proxy-service-pitfalls.md` **逐字节相同**
（sha1 `e027229cb51526bddea3a02db9cc2648bf702489`，170,377 bytes，各 57 sections）⇒
**用增量 `git apply` 同步**（不是 `cp` 覆盖），零冲突（§0.11 笔记②）。

**推送通道**：`check_git_channel.py` → `:443` 3/3 OK、`:22` 3/3 OK
⇒ **HTTPS 可用**，但按 §陷阱 30 与姊妹 KB 的既有惯例**优先走 SSH**
（`git push git@github.com:inexbot/inexbot-knowledge-base.git main:main`），
避开 github.com:443 的间歇性超时（每次失败要等 ~130s）。
⇒ **两个库均一次 push 成功，未重试。**

**§0.9 远端复核**（不依赖 HTTPS，两个库都查）：
- 本库：`merge-base --is-ancestor HEAD refs/remotes/sshcheck/main` = **YES**，
  `rev-parse HEAD` 与 `rev-parse refs/remotes/sshcheck/main` **同为 `e095caad4e67d310bc2c5513eff0f082bcbf5332`**
- 姊妹库：同样 **YES**，两者同为 `eaee87ec10484ae6f13f34ebccfb271791ec76d2`
- 两个库随后 `git update-ref refs/remotes/origin/main <remote sha>` 同步陈旧跟踪 ref ⇒ `git status -sb` 均无 ahead

## 五、遗留（下一轮前置）

**无。** 本轮所有产物（12-10 快照、共享 pitfalls §陷阱 57、SKILL.md 索引行）均已入库并推送，
收尾按「改 → commit → push → 核验远端 → 写报告」顺序执行。

> 💡 **给下一轮的三条提醒**：
> 1. **§0.10 的核验要对着「上一轮报告点名的新增物清单」逐行核** —— 本轮开局
>    `git status --short` + `git ls-files --others` **双双为空**，是「无泄漏」的完整判据；
> 2. **统计 journal 前先 `wc -l` 验输入行数 > 0**（陷阱 57）——
>    `--since "today 00:00"` 会解析失败并静默返回 0，**用显式 `YYYY-MM-DD HH:MM:SS`**；
> 3. **SKILL.md 字符预算**：本轮 93,312 → **93,366**（余量仍 6,634）⇒
>    若下轮仍需压缩，用**降序**应用行号区间（或内容锚点定位），压完必跑**五问**
>    （⚠️ `--baseline-snapshots` 要跟着新增快照数 **+1**）。
