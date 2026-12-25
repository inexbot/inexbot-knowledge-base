# 共享文件同步探针：跨库「合法不对称」会让守卫恒红

> ⚠️ **姊妹 KB 同源**：本文件与姊妹 skill 的
> `inexbot-open-knowledge-base/references/shared-file-sync-probe.md` **内容同步**（改一份要同步另一份）。
> ⚠️ **别只信这句声明** —— 用 `scripts/check_shared_file_sync.py` 实测 sha12：
> 12-23 发现姊妹副本**整段缺了规则 11b**（两边早已漂移，而声明一直写在头上没人核）。
> ⇒ **改这份文件后必跑那个脚本**（收尾时），它会打印两份的 sha12 + 字符数差异。

---

## 一、这个探针解决什么问题

两个 KB 的 skill 目录里有**共享文件**（同一份内容的两份副本）：

| 文件 | 内容 |
|---|---|
| `references/batch-rewrite-safety.md` | 批量改写脚本的安全性（断言 + 顺序） |
| `references/shared-proxy-service-pitfalls.md` | 两个 KB 共用的 proxy 运维坑（**跨 KB 权威来源**） |
| `references/cron-round-closing-discipline.md` | cron 轮次收尾纪律 |

文件头上写着「**姊妹 KB 同源：改一份要同步另一份**」——
但**声明本身没有任何强制力**，两边会静默漂移。

> 📌 **实测（12-23）**：姊妹库的 `batch-rewrite-safety.md` 副本**整段缺了规则 11b**
> ⇒ 声明一直写在头上，**没人核过**，漂移已持续多日。
> ⇒ 这就是「把声明变成可验证的」的动机。

---

## 二、⭐⭐ 判据必须「归一化后再比」——否则守卫**恒红**

### 2.1 现象（2026-12-24 实测）

探针首版直接比对两份共享文件的 sha12。**第一次真跑就报 FAIL**：

```
[FAIL] references/batch-rewrite-safety.md  ours=f8c9aadaa784(26770) sister=3742400049e5(26765)  delta=+5
```

### 2.2 根因：**合法的视角不对称**

两份文件的**开头那句「姊妹 KB 同源」声明，各自写的是对方的 skill 名**：

```
本库（inexbot-knowledge-base）:   > `inexbot-open-knowledge-base/references/batch-rewrite-safety.md` **内容同步**
姊妹（inexbot-open-…）:          > `inexbot-knowledge-base/references/batch-rewrite-safety.md` **内容同步**
```

⇒ 这一行**必然不同**，且**是正确的**（各指向对方）⇒ 不是漂移。
⇒ 直接比 sha12 ⇒ **每一轮都红** ⇒ §陷阱 47「恒红守卫 ⇒ 告警疲劳 ⇒ 真故障被淹没」。

> 💡 **这是 §陷阱 47 的镜像形态**：§陷阱 47 讲「老守卫恒红」；
> 本条讲「**新写的守卫第一次跑就恒红**」—— 更危险，因为没人会去质疑一个刚写的守卫。
> ⇒ **通则：新守卫首跑若报红，先怀疑「这条差异是不是合法的」**，而不是立刻去「修」被检对象。

### 2.3 ✅ 正确判据：**三态分类**

```
归一化后相等            ⇒ [OK]   （identical 或 perspective-wording，都不算漂移）
归一化后不等            ⇒ [FAIL] （真漂移，打印归一化后的 diff 摘要）
文件在姊妹库缺失        ⇒ [FAIL] （MISSING）
```

**归一化 = 把两个 KB 名 token 替换成同一个占位符**：

```python
KB_NAME_TOKENS = ("inexbot-open-knowledge-base", "inexbot-knowledge-base")
_NORM_RE = re.compile("|".join(re.escape(n) for n in KB_NAME_TOKENS))

def normalize(text):
    return _NORM_RE.sub("__KB__", text)
```

⚠️ **归一化要覆盖「两个方向」的 token**：只换其中一个 ⇒ 另一半仍然不同 ⇒ 仍然恒红。

---

## 三、⭐ 同步方向判定：**「新」≠「对」**（§陷阱 45 五步纪律）

发现姊妹版本更新时，**不要直接 `cp` 覆盖**。
「哪个版本更新」与「哪个版本正确」是**两个独立问题** ——
一个「内容不同但同样自洽」的版本会被判为「可以覆盖」⇒ **把有缺陷的版本覆盖了姊妹**。

### 五步纪律

| # | 动作 | 目的 |
|---|---|---|
| ① | 用**真文件的真实结构**造损坏样本 | 样本必须像真损坏，不能是随手编的 |
| ② | 两版**各跑损坏样本** | 查「假绿」（漏报真损坏） |
| ③ | 两版**各跑完好样本** | 查「恒红」（合法差异被误报） |
| ④ | 采纳「能报出损坏」的那个；**两个都报不出 ⇒ 自己写判据** | 决胜 |
| ⑤ | sha1 双向核对 | 确认只差预期的那几行 |

⚠️ **②③ 都要跑**：只跑完好样本查不出**假绿**；只跑损坏样本查不出**恒红**
⇒ **「恒红」与「恒绿」同样无用**（§陷阱 47 + §陷阱 48 合并成同一条纪律）。

### 2026-12-24 实测结果

| 步骤 | 结果 |
|---|---|
| ① 损坏样本（姊妹副本删掉规则 11c 整段） | 合成样本就绪 |
| ② 损坏样本 | OURS rc=1 ✅ / SISTER rc=1 ✅ |
| ③ 完好样本 | OURS rc=0 ✅ / SISTER rc=0 ✅ |
| ④ 择优 | **两者都合格** ⇒ 再按**功能**择优 |
| ⑤ 双向核对 | 本库与姊妹**仅差 1 行**（KB 名视角行） |

⇒ 采纳**姊妹版**（三态判别 + 路径动态推导 + `--repo/--sister` 覆盖参数 ⇒ 支持回归测试）
⇒ 并把姊妹的**回归测试文件一并移植**（探针和它的测试应当成套走）。

> ⭐ **「两者都合格」时的择优维度**：
> ① **判据更细**（三态 vs 二态）；② **路径不写死**（能从自身位置推导姊妹目录 ⇒ 换机器不用改）；
> ③ **可测**（有 `--repo/--sister` 覆盖 ⇒ 能造合成样本做回归测试）。

---

## 四、怎么跑

```bash
# 默认：比两个 SKILL.md 里登记的共享文件
/usr/bin/python3 scripts/check_shared_file_sync.py

# 只比指定文件
/usr/bin/python3 scripts/check_shared_file_sync.py references/batch-rewrite-safety.md

# 回归测试（五样本）
/usr/bin/python3 scripts/test_shared_file_sync_regression.py
# REGRESSION_OK 5/5
#   identical / perspective-wording / real-drift-missing-section
#   / real-drift-different-body / missing-in-sister
```

**退出码**：`0` = 一致（或仅差视角措辞）；`1` = 有真漂移；`2` = 找不到姊妹库 / 文件缺失。

---

## 五、⭐ 收尾纪律：同步共享文件时**只 `git add <单个路径>`**

**绝不用 `git add -A`**（§0.24 收尾纪律第 ② 条）。

**原因**：姊妹库可能在同一窗口有**在制品**（`M` + `??`）——
`-A` 会把她的半成品**卷进我的 commit** ⇒ 她没写完的东西被我提交了 ⇒
她的工作树状态被污染，且她的 commit 会带着我的内容。

⚠️ **姊妹库工作树脏 ≠ 我的泄漏** —— 判据要**带 repo 归属**：
「我的库脏」才是我的泄漏；「姊妹的库脏」是她的在制品。

**正确做法**：

```bash
git add SKILL.md references/shared-file-sync-probe.md scripts/check_shared_file_sync.py
git commit -m "..."
```

⚠️ **`git add -A` 的另一重风险**：它会把**未跟踪**的临时文件（探针日志、
`/tmp` 软链等）一并入库 ⇒ 污染版本库 ⇒ 下一轮 `git ls-files --others` 不再为空
⇒ §0.13 的「无泄漏」判据被自己的临时文件破坏。

---

## 六、通则

> **「声明」不等于「约束」；「更新」不等于「更对」。**
>
> - 共享文件头写着「内容同步」⇒ **必须有一个探针把它变成可验证的**，
>   否则漂移会在「没人核」的情况下持续累积；
> - 探针的判据必须**容忍合法的不对称**（各指向对方的 KB 名），
>   否则它会恒红并被当成噪声忽略；
> - 采纳姊妹的版本前，**必须用损坏样本实测两版**（§陷阱 45 五步纪律），
>   因为「更新」和「正确」是两个独立问题。
