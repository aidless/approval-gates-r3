# 五问 · approval-gates-r3（2026-12-04, full 级）

- 底物：本仓**独立 git**（`approval-gates-r3/.git`），HEAD `a3d2104`；`git status --short` 有他人未提交改动（`M .gitattributes`、`M paper/main.tex`、`?? dist/`），本轮未触碰。
- 规模：`git ls-files` 计 11,688 个文件（`evidence/` 7,806 + `reports/` 3,730），但**可执行代码只有 5,622 行 py**（`scripts/` 22 个文件 + `tests/`）；其余是证据快照与逐 episode 报告。
- 验收基线（命令 + 原始输出）：
  - `python3 -m pytest tests -q` → `2 passed in 0.91s`（三次 0.91/1.09/1.10 s）。
  - `python3 scripts/make_descriptive_tables.py` → `Validated 54 files / 1620 rows; generated five descriptive tables; cross-checked …`，`wall 1.80 / 1.12 / 0.91 s`，`maxrss 28160 / 28204 / 27956 KB`。
  - `python3 scripts/verify_claim_ledger.py .` → `## Summary: 602 PASS, 0 FAIL, 1 WARN, 0 BLOCKED`，`rc=0`。
  - 机器护栏：项目内没有 `scripts/resource-guard.py`（属工作区根），本轮命令都是秒级，未触发；早先 `python3 scripts/resource-guard.py --check` 在项目内报 `[Errno 2]`，属调用路径错，**记录在此避免误读为「门红」**。

---

## 第 1 节 · 性能提升 100 倍

**裁决：不采纳。唯一可复算的重活是离线复算链（`make_descriptive_tables.py`），它 0.53 s CPU / 0.9–1.8 s 墙钟，100× 落点 5 ms 低于解释器地板；且它的成本几乎全是「读 108 个 per-seed JSON + 断言」，砍掉就不再是复算。**

**基线（可复算）**
```
$ python3 -m cProfile -s cumtime scripts/make_descriptive_tables.py
Validated 54 files / 1620 rows; ...
         76196 function calls (66656 primitive calls) in 0.533 seconds
   ncalls  tottime  cumtime  function
        1    0.009    0.566  make_descriptive_tables.py:44(main)
        4    0.007    0.322  make_descriptive_tables.py:14(load_grid)     ← 57%
        2    0.007    0.182  make_descriptive_tables.py:31(summarize)     ← 32%
     3582    0.064    0.165  {built-in method builtins.sum}
      108    0.004    0.119  pathlib.py:663(relative_to)                  ← 22%（见下，profiler 假象）
      112    0.001    0.111  json/__init__.py:299(loads)
```
- `load_grid`（`scripts/make_descriptive_tables.py:14`）对两个臂 × 27 个 `per_seed/*.json` 做「解析 + 12 类断言 + sha256」，108 次文件读取是**不可省的**：它就是「从原始记录复算」这件事本身。
- `relative_to` 那条 119 ms 是 **profiler 假象**，微基准实测：
  ```
  relative_to x108: 3.6 ms | str-slice: 0.0 ms
  ```
  所以「优化 `relative_to`」没有意义（3.6 ms = 0.7%）；这条写出来是为了**否证**一个看起来最像热点的行。
- `pytest --version` 单跑 `wall 3.00 s`，而 `pytest tests` 的用例时间只要 `0.91 s`——启动开销在**环境**（pytest 插件自动加载），不在本仓；因此本仓的「100×」只能落在 `make_descriptive_tables` 这块 0.53 s 上。
- 100× 判据：`0.533 s / 100 = 5.3 ms`，低于 `python3 -c pass` 的 0.19 s 地板；把 108 个 JSON 换成一次缓存摘要能把它压到 ~50 ms（≈10×），但**那正是复算闸要防的事**（见第 4 节）。剩余真实可挤空间 ≈1.5×（`sum` 3582 次调用可改成生成器内联），不值得为它改语义。

**结论**：实测 0.53 s CPU，无 100× 路径；不采纳。

---

## 第 2 节 · 删掉一半代码、保留所有功能

**裁决：不采纳。生产代码 orphan = 0；唯一的大块重复是 `reports/` 里一份**字节相同**的历史副本，删它属于删历史归档，需仓主授权。**

判据（AST + 全仓引用计数）：
```
defs: 113   orphans: []   lines: 0
```
113 个模块级 def/class（`scripts/*.py`）没有一个零引用；5,622 行里没有可安全删除的生产代码。

重复项（唯一）：
```
$ cmp -s reports/make_tables.before-r2.py scripts/make_tables.py && echo IDENTICAL
IDENTICAL
$ grep -rn "make_tables.before-r2" --include=*.py --include=*.md --include=*.yml . | grep -v '^./reports/make_tables.before-r2.py'
（0 命中）
```
即 `reports/make_tables.before-r2.py`（424 行，占 5,622 行的 **7.5%**）与 `scripts/make_tables.py` 完全一致且无人引用。**为什么不本轮删**：`reports/` 是本仓的证据归档区（3,730 个文件，逐 episode 报告与生成清单都在里面），「`.before-r2`」是当时轮次的留痕；删历史文件属于不可逆操作，按题面第 6 条与 AGENTS 第 3 条须先问仓主。**本轮删了 0 行。**

---

## 第 3 节 · 边界条件与逻辑漏洞

**(1) 仓库根跑 `pytest` 直接中断（已修）**
```
$ python3 -m pytest --collect-only -q          # 改动前
ALL PASS                                       ← 注意：import 时就把套件跑完并打印
=========================== short test summary info ============================
ERROR evidence/supplement/.../vendor/agent-governance-python/agent-mesh/tests/test_approval_protocol.py
ERROR scripts/test_harness_v5_audit.py - SystemExit: 0
!!!!!!!!!!!!!!!!!! Interrupted: 2 errors during collection !!!!!!!!!!!!!!!!!!!
2 tests collected, 2 errors in 6.37s
```
两个原因：①`scripts/test_harness_v5_audit.py:198`（该文件末尾）在模块级 `sys.exit(0)`，pytest 收集期就会抛 `SystemExit`；②`evidence/` 里 vendored 的第三方测试被一并收集。**修法**：新增仓根 `conftest.py`（2 项 `collect_ignore_glob`，注释说明「脚本形态套件仍由 `make audit` 跑」）。**验证**：
```
$ python3 -m pytest --collect-only -q           # 改动后
2 tests collected in 2.00s
$ python3 -m pytest tests -q
2 passed in 0.30s
```
这不是 skip：两个脚本套件仍单独执行，`python3 scripts/test_harness_v5_audit.py` → `checks: 70 failures: 0 / ALL PASS`，`python3 scripts/test_analysis_v5.py` → `checks: 94 failures: 0 / ALL PASS`。

**(2) README 与 GATE 的现状不一致（文档完整性缺陷，已记录未改 README）**
README 三处（`README.md:15`、`:90`、`:114`）声称 `python3 scripts/verify_claim_ledger.py` **exit 3 / `CANONICAL_NOT_FOUND`**，并称其为「known deterministic failure, not fixed in this pass」。实测两种调用：
```
$ python3 scripts/verify_claim_ledger.py
verify_claim_ledger.py: error: target required (or use --selftest)   # argparse，rc=2
$ python3 scripts/verify_claim_ledger.py .
## Summary: 602 PASS, 0 FAIL, 1 WARN, 0 BLOCKED                       # rc=0
```
即：不带参数现在是 **argparse 用法错（2）** 而不是 3；带 target 则**完全通过**。README 的「已知确定性失败」在这一版复现不出来，反而会让人以为闸是坏的。这在本仓尤其要紧——它卖的就是「evidence integrity」，README 关于自己闸的描述是**唯一**对外口径。**为什么不改**：README 的口径由仓主决定（`README_R3.md`/`ROUND_R3.md` 里也有同一句），改它等于改对外声明，超出五问范围，进待办。

**(3) 164 条回归检查不在任何 CI 里（已查）**
```
$ ls .github/workflows
packaging.yml  pr-checks.yml  publish.yml  sast.yml  static-checks.yml
$ sed -n '18p' .github/workflows/pr-checks.yml
        run: python -m compileall -q .
```
四类工作流全是 compileall / packaging / SAST，**没有 `pytest` 步骤**：`tests/` 的 2 条 + `scripts/test_*.py` 的 70 + 94 条检查在任何 push 上都不跑（commit 信息里的「测试由 ci.yml 负责」并无对应文件）。这是本节最该修的一条（见第 5 节）。

**(4) 已查无命中的类**
- 并发：本仓是离线复算 + 静态证据，无服务/线程/锁；`make` 串行，无共享写路径。
- 失败注入：`verify_claim_ledger.py --selftest` → `selftest 分节夹具: 11/11 格通过，生产路径 rc=1`（闸有能变红的反证，符合 AGENTS 第 8 条）。
- 资源上限：复算 maxrss 28 MB、无网络、无临时大文件；`evidence/dataset/travel` 固定 54 文件。
- 时序/权限：无运行时权限边界；`evidence_manifest.json` 的哈希由 `tests/test_offline_recompute.py:14` 用 4 个输出文件的 digest 比对兜住（已跑绿）。

---

## 第 4 节 · 无限时间重审方案

**裁决：采纳 1 条（CI + 闸的自动执行），不推翻复算架构。**

- **最贵的决定**：把「证据可信」定义成**每次校验都从原始 per-seed JSON 重算**（`scripts/make_descriptive_tables.py:14` 108 次读 + 断言，0.53 s）。这个决定**是对的**：它让「结果没被手改」可离线复算，`tests/test_offline_recompute.py:14` 正是用「跑一遍再看 4 个输出 digest 是否字节一致」来锁死这一点。代价是 0.5 s CPU——**在 0.5 s 与「可离线复算」之间换，毫无疑问选后者**，所以 Q1 的「100×」在这里不该做。
- **真正贵的不是算力，是不可见**：仓里 164 条回归检查 + 2 条 pytest 从未被 CI 执行（第 3 节 (3)），README 对自家闸的描述已过期（第 3 节 (2)）。今天重做会加的第一样东西不是算法，而是「`make verify` 一条命令跑完全部闸，且 CI 每次都跑」。
- **今天重做会怎么设计**：①`conftest.py` 声明脚本套件出收集范围（**本轮已做**）；②`Makefile` 增加 `verify:`（复算 + 台账）与 `audit:`（两个脚本套件）——**本轮已做**；③CI 加一步 `make verify && make audit`，失败即红；④把 README 里「gate 的现状」改成**由 `make verify` 的输出生成**（而不是手写），从结构上消灭第 3 节 (2) 这类漂移。
- **真该改 vs 只是更优雅**：真该改 = ①③④；只是更优雅 = 把 22 个 `scripts/*.py` 收进一个包（现在都是脚本 + `sys.path` 相对导入，重排只增风险，且 5,622 行不值得）。
- **迁移成本与回滚点**：②③是纯新增（回滚 = 删几行 Makefile / 删一个 CI 步骤）；④要改 README 三处与 `ROUND_R3.md`，回滚点 = 单个 commit。
- **与 1/2 条交叉**：Q1 结论「不做 100×」与本节「复算必须保留」是同一个判断的两面；Q2 的 424 行重复副本若删掉，不影响任何闸——但属于仓主决策，不并入本轮。

---

## 第 5 节 · 顶级工程师打磨

| # | 现状证据 | 差距 | 改法 | 验证 |
|---|---|---|---|---|
| 5.1 | `pytest --collect-only -q` 曾 `2 tests collected, 2 errors`（第 3 节 (1)） | 仓根 `pytest` 不可用；脚本套件在 import 期产生副作用 | 仓根 `conftest.py` 声明 `collect_ignore_glob` | **已做**：`2 tests collected in 2.00s`；`pytest tests -q` → `2 passed` |
| 5.2 | `Makefile` 只有 `eval:`（= `pytest tests`），复算闸与台账闸**无入口** | 新人只跑得到 2 条测试，跑不到 602 条台账断言与 164 条脚本检查 | 加 `verify:`（复算 + 台账）与 `audit:`（两个脚本套件） | **已做**：`make audit` → `checks: 94 failures: 0 / ALL PASS` + `checks: 70 failures: 0 / ALL PASS`；`make verify` → `Validated 54 files / 1620 rows` + `## Summary: 602 PASS, 0 FAIL, 1 WARN, 0 BLOCKED`（注意 `make verify` 里 ledger 的目标是 `.`，这是**新**的、可复现的调用） |
| 5.3 | `.github/workflows/` 只有 compileall/packaging/SAST（第 3 节 (3)） | 164 + 2 条检查不在 CI | 新增 `checks.yml`：`make verify && make audit` | CI 绿；故意改坏一条断言 → CI 红（判据，本轮未建 CI，**未测量**） |
| 5.4 | `requirements.txt` 只有 `pytest`（无版本）；`README.md:15/90/114` 的 gate 描述过期 | 复现性 + 文档漂移 | pin `pytest>=8,<9`；README 的 gate 状态改由 `make verify` 输出生成 | `pip install -r requirements.txt` 后 `pytest tests -q` 仍 `2 passed`；README 与 `make verify` 输出逐字一致 |
| 5.5 | 无任何测试覆盖「闸变红」：`tests/` 2 条只测复算与 trace | 闸的失败路径只有 `--selftest`（11/11），没有 pytest 级断言 | 加 `test_verify_claim_ledger_fails_closed`：篡改台账里一个值 → 期望 rc≠0 | 新增测试在**未篡改**时绿、篡改时红（反证由脚本构造） |

本轮只做了 5.1 与 5.2（都能当场验证），其余进待办。

---

## 待办 / 未做

- **优先**：CI 加 `make verify && make audit`（5.3）；README 三处 gate 口径与实测对齐（第 3 节 (2)）——**仓主决策**，本轮只记录。
- **次优**：`test_verify_claim_ledger_fails_closed`（5.5）；pin pytest（5.4）；删 `reports/make_tables.before-r2.py`（424 行，需授权）。
- **未做/做不到**：未推翻复算架构（Q1 100× 明确不采纳）；未改 README/ROUND_R3 的对外声明；`dist/` 与 `paper/main.tex` 的他人未提交改动未触碰；`make verify` 只在本机跑，**CI 侧未测量**；未 push。
- **一句话**：把 `make verify && make audit` 接进 CI——本仓 164 条回归检查与 602 条台账断言现在全靠人手跑，而 README 还在描述一个已经不存在的 exit 3。
