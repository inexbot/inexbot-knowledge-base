# cron 轮次的「收尾纪律」—— 三件每轮都要做、但极易做错的事

> 📌 适用：`inexbot-knowledge-base`（本库）与姊妹 KB `inexbot-open-knowledge-base` 通用。
> 姊妹侧若没有本文件，请整份复制过去。
>
> **本文沉淀的是「每轮都可能出错、且出错时不报错」的三类动作** ——
> 它们不像「漏提交」那样会留下 `git status` 的痕迹，
> 而是**安静地产出一份看起来正常的报告**。

---

## 一、`--baseline-snapshots` 是**绝对计数** ⇒ 新增快照必然触发假红灯

### 现象

一轮结束时加了新快照（`references/crawl-state-2026-12-10.md`），
跑四问校验：

```
=== 3. reference 快照文件数 ===
  crawl-state-*.md on disk: 41
  [FAIL] 快照文件数与基线不一致：期望 40，实际 41
```

**⚠️ 这不是故障。** 校验 3 的语义是「**压缩有没有把快照文件删掉**」
⇒ 它的正确基线是**「压缩前 + 本轮新增的快照数」**，不是上一轮的数字。

### 根因

`check_skill_md_integrity.py` 的校验 3 比较的是**绝对数量**：

```python
if n_snap != args.baseline_snapshots:   # 绝对相等
```

⇒ 任何**新增**快照都会让这个断言 FAIL。
⇒ 而 FAIL 的措辞（「与基线不一致」）**没有区分「多了」和「少了」**
⇒ 于是「我刚加了一个快照」被读成「我删了别人的快照」。

### ✅ 正确用法（两步）

```bash
# ① 先数一遍实际值 —— 这一步的输出就是本轮该用的基线
ls references/crawl-state-*.md | wc -l

# ② 用**当前实际值**当基线跑校验
/usr/bin/python3 scripts/check_skill_md_integrity.py --baseline-snapshots 41
```

**判读表**：

| 现象 | 含义 | 动作 |
|---|---|---|
| 期望 N，实际 **N+1**（本轮新增了快照） | ✅ **正常** | 用 N+1 重跑 |
| 期望 N，实际 **N-1**（少了文件） | 🔴 **真故障** | 查 `git log` 找回被删的文件 |
| 期望 N，实际 **N±更多** | 🔴 **真故障** | 同上 |

> 💡 **通则**：**校验项的语义决定了基线怎么取。**
> 校验 3 问的是「**有没有被删**」⇒ 基线必须包含本轮的**新增**。
> ⇒ **每轮跑之前先 `ls | wc -l` 看实际值**，别直接抄上一轮的基线数字。
>
> ⚠️ 这与 §陷阱 47（恒红）同源但方向相反：
> **恒红 = 判据恒错**；**本条 = 判据对、基线没跟着更新**。
> 两者的共同症状都是「**报告里出现一条红色 FAIL，但它其实不是故障**」。

### ⭐ 更稳的做法：**先写快照，再数基线，最后校验**

顺序反过来就会踩坑：

```bash
# ✅ 正确顺序
#   ① 写 references/crawl-state-<date>.md
#   ② 更新 SKILL.md 的索引行（把它加进区间/列表）
#   ③ 数实际快照数
N=$(ls references/crawl-state-*.md | wc -l)
#   ④ 用 N 当基线校验
/usr/bin/python3 scripts/check_skill_md_integrity.py --baseline-snapshots "$N"
#   ⑤ 第 5 问（快照索引覆盖）—— 确认新快照有索引行
/usr/bin/python3 scripts/check_snapshot_index_coverage.py
```

> ⚠️ 第 ⑤ 步**与第 ④ 步互补**：
> ④ 保证「文件一个没少」，⑤ 保证「**每个文件都有索引行**」（§0.21 的第 5 问）。
> **只跑④会漏掉「文件在但索引行没了」** —— 2026-12-07 实测踩过。

---

## 二、共享文件同步时**只提交自己那一个文件**（姊妹可能有在制品）

### 场景

本库给 `references/shared-proxy-service-pitfalls.md` 加了一条新陷阱，
需要同步到姊妹库。但姊妹库的工作树里**同时有她自己的 4 个在制品**
（`SKILL.md` / `.index-snapshot.json` / 2 个新增文件）。

### ✅ 正确做法：增量 `git apply` + **路径限定的 commit**

```bash
# ① 确认姊妹的工作树状态（那些是她的在制品，不是我的泄漏）
cd <sis_repo> && git status --short

# ② 从「姊妹 HEAD」导出到「我方工作树」的前向 diff
git -C <sis_repo> show HEAD:references/shared-proxy-service-pitfalls.md > /tmp/sis_head.md
diff -u --label a/references/shared-proxy-service-pitfalls.md \
        --label b/references/shared-proxy-service-pitfalls.md \
        /tmp/sis_head.md <our_repo>/references/shared-proxy-service-pitfalls.md > /tmp/shared.patch

# ③ 先 --check 再 apply（零手工合并、零冲突）
cd <sis_repo> && git apply --check /tmp/shared.patch && git apply /tmp/shared.patch

# ④ ⭐ 只 stage 那一个文件 —— 绝不用 git add -A（会把她的在制品一起卷进来）
git add references/shared-proxy-service-pitfalls.md
git commit -m "docs(references): sync shared proxy pitfalls - add trap NN (short ascii reason)"

# ⑤ 核验：她的在制品必须还在
git status --short        # 她的 4 项仍在 = 我没误伤
sha1sum references/shared-proxy-service-pitfalls.md <our_repo>/references/shared-proxy-service-pitfalls.md
```

### ⚠️ 三条容易踩的点

| 坑 | 后果 | 正确做法 |
|---|---|---|
| 用 `git add -A` | **把姊妹的在制品一起提交进我的 commit** | `git add <单个文件路径>` |
| 用 `cp` 覆盖 | 抹掉姊妹工作树里**她自己**的独立改动 | 增量 `git apply`（§0.11 笔记②） |
| 以为姊妹的未提交内容是「泄漏」 | **替她提交了半成品**，或误报自己泄漏 | 那是**她的在制品**，不是我的 |

> 💡 **通则**：**「工作树脏」是相对某个 repo 而言的**。
> 姊妹 repo 脏 ≠ 本库漏提交；本库脏 ≠ 姊妹漏提交。
> ⇒ **判据要带 repo 归属**（§0.13 的「信号的覆盖范围」表的同一原则）。

### ⭐ 报告里怎么写

> 「姊妹 KB 工作树有 4 个未入库的在制品 ⇒ **那是她自己的在制品，不是本轮的泄漏**，
> **未被触碰**。共享文件用增量 `git apply` 单独提交，零冲突。」

—— 明确写出「**我核过了、但我没动它**」，下一轮才不会误以为该补做。

---

## 三、探针统计失败次数 ⇒ **先验输入行数 > 0**

### 现象

统计当日 journal 的 500/502：

```bash
sudo -n journalctl -u hermes-skill-proxy.service --since "today 00:00" --no-pager 2>/dev/null \
  | grep -oE "HTTP [0-9]{3}|500|502|Traceback|ERROR" | sort | uniq -c
```

⇒ 输出**只有一个 `0`** —— 看着像「今天零错误」。**实际是命令根本没跑成。**

### 根因（两个放大因素叠加）

1. **`--since "today 00:00"` 本机 `journalctl` 解析不了** ——
   它只往 stderr 打一行 `Failed to parse timestamp: today 00:00` 然后**正常退出**；
   而 `2>/dev/null` 把这行吞了；
2. **`grep -c` 对「无匹配」和「无输入」返回同一个 0** ——
   ⇒ **「命令失败」与「确实零错误」在输出上完全无法区分**。

### ✅ 修法（三条一起）

```bash
# ① 时间戳用「显式日期时间」，别用 "today 00:00"
sudo -n journalctl -u hermes-skill-proxy.service --since "2026-12-10 00:00:00" --no-pager

# ② 按当前进程启动时间切片（姊妹 KB 纪律）
PID=$(pgrep -f hermes-skill-proxy.py | head -1)
TS=$(date -d "$(ps -o lstart= -p $PID)" "+%Y-%m-%d %H:%M:%S")

# ③ ⭐ 判「命令本身成功了吗」：把 stderr 并进 stdout，并先看输入行数
sudo -n journalctl -u hermes-skill-proxy.service --since "$TS" --no-pager 2>&1 \
  | tee /tmp/j.log | wc -l          # ← 输入行数 > 0 吗？
grep -cE '" 5[0-9]{2} |Traceback' /tmp/j.log
```

**判据**：

| 输入行数 | 输出匹配数 | 结论 |
|---|---|---|
| **0** | 0 | 🔴 **可疑** —— 多半是命令本身失败（时间戳写错 / unit 名错） |
| > 0 | 0 | ✅ 真的零错误 |
| > 0 | > 0 | 真故障，按状态码分诊 |

### ✅ 本机 `journalctl --since` 接受的形式（实测对照）

| 写法 | 结果 |
|---|---|
| `--since "today 00:00"` | ❌ `Failed to parse timestamp: today 00:00` |
| `--since "today"` | ✅ |
| `--since "2026-12-10 00:00:00"` | ✅ **最稳** |
| `--since "3 days ago"` | ✅ |
| `--since "11:00"` | ✅（隐含今天） |

### ⭐ 通则：「恒绿」的守卫比「恒红」的更危险

- **恒红**（§陷阱 47）：每次报红 ⇒ 告警疲劳 ⇒ 真故障被淹没，
  但**至少会被人看见**；
- **恒绿**（本条）：**永不报红** ⇒ 没人会去看它 ⇒
  **它守护的东西早坏了，没人知道**。

⇒ **判据：任何「统计失败次数 / 计数异常」的检查，
都必须先验证「这条命令真的跑起来了」。**
⇒ **最省事的自检**：`grep -c` 之前先 `wc -l` 看**输入行数是否 > 0** ——
**输入 0 行 + 输出 0 个匹配 = 可疑，而不是「零错误」。**

📌 已写成共享 pitfalls **§陷阱 57**（两库 `shared-proxy-service-pitfalls.md` 逐字节同步）。

---

## 四、收尾的「顺序」仍然是最容易出错的地方（复述 + 本轮实测）

本轮再次验证了 **「改 → commit → push → 核验远端 → 写报告」** 这条铁律：

| 轮次 | commit | push | 复核 |
|---|---|---|---|
| 本库 | `e095caa` + `adaae7b` | SSH **各一次成功** | HEAD == REMOTE，`merge-base --is-ancestor` = YES |
| 姊妹库 | `eaee87e`（仅共享文件） | SSH **一次成功** | HEAD == REMOTE = YES |

**⚠️ 本轮的一个细节**：姊妹库在收尾时**自己**也提交并推送了
（HEAD 从 `eaee87e` 变成 `4d86b93`）⇒ 我先前 push 的 commit 仍在历史里
⇒ 用 `merge-base --is-ancestor` 复核仍是 **YES**。

⇒ **「姊妹在我之后又提交了」不影响我的 push 判定** ——
`--is-ancestor` 判的是「**我的 commit 在不在远端历史里**」，不是「远端 HEAD 是不是我的 commit」。

### ✅ 收尾核验清单（每轮跑）

```bash
# ① 本库
git status --short                          # 必须空
git ls-files --others --exclude-standard     # 必须空
git fetch git@github.com:<owner>/<repo>.git main:refs/remotes/sshcheck/main
git merge-base --is-ancestor HEAD refs/remotes/sshcheck/main && echo "IN remote"
git rev-parse HEAD refs/remotes/sshcheck/main     # 两者应当同 sha
git update-ref refs/remotes/origin/main $(git rev-parse refs/remotes/sshcheck/main)

# ② 姊妹库：只看「我的那个 commit」在不在（不要碰她的工作树）
cd <sis_repo> && git merge-base --is-ancestor <my_commit> refs/remotes/sshcheck/main && echo "SISTER_IN remote"
git status --short        # 她的在制品应当仍在（我没误伤）
```

> ⚠️ **不要**用「远端 HEAD == 我的 HEAD」当判据 ——
> 姊妹并发提交时远端 HEAD 会往前走，**但我的 commit 照样在远端**。
> ⇒ **`--is-ancestor` 是唯一正确的判据。**

---

## 五、给下一轮的提醒（本轮三条）

1. **跑四问校验前先 `ls references/crawl-state-*.md | wc -l` 取基线**
   —— 本轮新增了快照 ⇒ 基线 **+1** ⇒ 否则校验 3 会假红灯（本文件 §一）。
2. **同步共享文件时 `git add <单个路径>`，不用 `git add -A`**
   —— 姊妹可能有在制品，`-A` 会把她半成品卷进我的 commit（本文件 §二）。
3. **统计 journal 前先 `wc -l` 验输入行数 > 0**
   —— `--since "today 00:00"` 会解析失败并静默返回 0（陷阱 57，本文件 §三）。

📌 本轮完整案例见 `references/crawl-state-2026-12-10.md`。
