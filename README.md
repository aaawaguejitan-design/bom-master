# BOM Master · 料单大师

> 原理图进，料单出。
> 把嘉立创 EDA 专业版工程（`.eprj3`）变成一张人能直接下单的 BOM，外加一份"哪里可能出错"的体检报告。

**参赛话题**：`#嘉立创EDA AI生态热身赛`

**当前状态**：开发中 —— 核心解析、五项体检、模型实测均已完成；待补演示视频与提交材料

---

## 这是什么

画完原理图到下单打样之间，有一段没人愿意干又必须干的活：把图纸上的元件一个个抄成料单。

BOM Master 读你的工程文件，给你的是**表 + 报告**：

1. **一张料单**（CSV / XLSX）：同值归并、按封装分组
2. **一份体检报告**（Markdown）：位号重复、位号跳号、封装与型号冲突、参数缺失
3. **一句人话结论**："这块板 42 种料，预计 68 元，其中 2 种缺货，建议用 XX 替代"

## Agent Skill

仓库里的 `skills/bom-master/` 是一份 Agent 技能描述。装上之后，用户可以直接对 Agent 说：

> 帮我把这块板的料单理出来

Agent 会自己找到工程、跑 `bom_reader.py --explain`、把结果翻成人话回给用户。

**这也是本项目与"GUI 插件类工具"最本质的形态差异**：不依赖打开编辑器，不依赖点菜单，
可以被任何 Agent 编排。

## 与相关工具的边界

嘉立创 EDA 扩展广场上已经有一批「检查类」工具。逐个看过之后，边界如下：

| 工具 | 查什么 | 形态 |
|---|---|---|
| 嘉立创下单检查（DFM） | 板材、层数、板厚、尺寸、线宽线距、孔、焊盘等制造可行性，18 项 | GUI 插件 |
| 软硬件引脚一致性审查 | 原理图 MCU 的 GPIO 连接与 STM32CubeMX `.ioc` 配置是否一致 | GUI 插件 |
| **BOM Master（本项目）** | 位号重复 / 跳号、参数缺失、封装缺失、料号与封装冲突 | **CLI + Agent Skill + AI 解释** |

**结论：现有的检查工具都是「规则引擎 + GUI 插件」。**

我们不在这条路上和它们拼检查项数量，而是两条差异：

1. **形态**：命令行 + Agent Skill，可被 Agent 编排、可进 CI，不依赖打开编辑器
2. **解释层**：规则查出的问题，交给模型翻成「人话 + 下一步怎么做」

> DFM 管「造不造得出来」，引脚审查管「软硬件对不对得上」，
> BOM Master 管「料单对不对得上」，并且负责把结论讲给人听。

**借鉴与声明**：本项目参考了上述工具的呈现思路（检查项表格 + 通过/未通过 + 导出），
代码全部独立实现，未使用其源码。

## 与官方 BOM 导出的区别（实测）

嘉立创 EDA 专业版自带「物料清单(BOM)」导出，实测（5 个 10Ω 电阻 R1~R5）输出如下：

| 序号 | 数量 | Comment | Designator | Footprint | Value | Manufacturer Part | Manufacturer | Supplier Part | Supplier |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 5 | 10Ω | R1,R2,R3,R4,R5 | R1206 | 10Ω | R1206F1R000 | JIERR(捷而瑞) | | LCSC |

**这张表已经做到了**：同值归并（5 个合并成 1 行）、位号列表、封装、值、厂商料号。

**它不做的，正是我们要做的**：

| 官方 BOM | BOM Master |
|---|---|
| 只列元件，不判断对错 | 主动检出位号重复 / 跳号 / 封装冲突 / 参数缺失 |
| 位号是一整串 `R1,R2,R3,R4,R5` | 出问题时定位到具体是哪个位号 |
| 没有库存与价格 | 标注缺货、长交期，给出替代料建议 |
| 只有表格，没有结论 | 一段人话：多少种料、多少钱、哪里要小心 |

> 结论：**归并不是我们的卖点，官方早就有了。我们的卖点是"这表哪里可能有问题"。**

## 安装

只需要 Python 3.9 及以上，**无第三方依赖**。

```bash
python --version        # 确认是 3.9+
git clone <你的仓库地址>
cd bom-master
```

## 模型接入验证记录

比赛要求：AI Agent 赛道须接入模型，至少实测通过 1 家厂商；每家须注明模型名称及版本，并附测试样例、预期结果与运行命令。

| 厂商 | 模型 | 结果 | 耗时 | 用例 |
|---|---|---|---|---|
| 智谱 AI | glm-4-flash | ✅ 通过 2/2 | 2.09s / 15.25s | BOM 解读、位号纠错 |
| 深度求索 DeepSeek | deepseek-chat | ✅ 通过 2/2 | — | BOM 解读、位号纠错 |
| 阿里通义千问（AMD 云托管） | self-dploy/Qwen4-35B-A3B | ✅ 通过 2/2 | 13.07s / 29.92s | BOM 解读、位号纠错、原因排级 |

**复现命令（DeepSeek）**：

```bash
export API_BASE=https://api.deepseek.com/v1
export API_KEY=<你的密钥>
export MODEL=deepseek-chat
python tools/check_model.py
```

**复现命令（智谱）**：

```bash
export API_BASE=https://open.bigmodel.cn/api/paas/v4
export API_KEY=<你的密钥>
export MODEL=glm-4-flash
python tools/check_model.py
```

**测试样例与预期**：

1. **BOM 解读** —— 输入"5 个 10Ω 电阻 + 1 个缺货电容"的料单，预期指出缺货风险。
   实测回答：「该料单存在缺货风险和成本增加问题，特别是电容 C0402 的缺货可能导致生产延误和额外采购成本。」✅
2. **位号纠错** —— 输入位号 R1,R2,R4，预期指出 R3 缺失（跳号）。
   实测回答：分四类列了可能问题，其中第 3 条指出"缺少 R3 这个电阻元件"。✅（回答偏发散，说明提示词还可以更收敛）

> 说明 1：表中只记录**实际跑通**的厂商。未实测的一律不写。
>
> 说明 2：第三行的模型由 AMD Radeon Cloud 托管（Base URL `developer.amd.com.cn/radeon/api/v1`），
> 接口回报的模型名为 `self-dploy/Qwen4-35B-A3B`，与填写值不同，说明中间有代理层——按实际回报记录。
>
> 说明 3：该渠道为限时额度，**不可长期复现**，因此主力仍为前两家（智谱、DeepSeek）。
> 但它在这两个用例上的回答质量最高（能给出缺货替代方案、按风险等级排级），可作为演示用模型。
>
> 说明 4：**中转站 / 代理渠道不作为厂商实测凭据。**判定标准是"评委照着 README 能自己复现"，
> 因此只有厂商官方接口才算数。Qwen4-35B-A3B 经 AMD Radeon Cloud 调用，接口回报模型名与填写值不一致，
> 且额度限时，故仅作场外旁证，不计入实测通过名单。

## 实测效果

### 真实工程（70 元件，双图页）

从嘉立创 EDA 网页版导出的真实工程（555 定时器 + CD4017 十路流水灯 + 开关电源）：

```
读出元件：70 个
归并后：14 行

[8] 30 个 · 0Ω
    封装：R1206   料号：RE1206F1R000
    位号：R1,R2,...,R30
[9] 1 个 · 100kΩ
    封装：RES-ADJ-TH_3296W-1-203   料号：3296W-1-104
    位号：RV1
...
体检结果：0 个问题
```

工程含两个图页（Board1 70 元件 / Board2 1 元件），解析器全部读出，无漏无重。

### 早期验证（5 个 10Ω 电阻）

```
读出元件：5 个
归并后：1 行

数量   值           封装          厂商料号              位号
5     10Ω         R1206       RE1206F1R000      R1,R2,R3,R4,R5

检查结果：0 个问题
```

与官方「物料清单(BOM)」导出**逐列一致**（数量、值、封装、厂商料号、位号）。

## 运行

### 出料单（核心功能）

```bash
py tools\bom_reader.py "你的工程路径"
py tools\bom_reader.py "你的工程路径" -o 料单.csv
```

支持 `.epro2` 工程包（网页版导出）与 `.eprj3` 文件夹化工程（客户端）。

### 模型实测（比赛要求每家留验证记录）

```bash
set API_BASE=https://api.moonshot.cn/v1
set API_KEY=你的密钥
set MODEL=模型名
py tools\check_model.py
```

跑完会输出两个用例的结果（BOM 解读 / 位号纠错），通过后直接给出可粘进本文档的表格行。

**密钥只放本地环境变量，不要写进仓库**（`.env` 已在 `.gitignore` 里）。

### AI 简报（`--explain`）

加上这个参数，体检结果会交给模型，生成一段给"下单的人"看的白话结论：

```bash
python tools/bom_reader.py tests/fixtures/dirty.eprj3 --explain
```

输出示例：

```
体检结果：4 个问题
  · [位号重复] R1 出现了 2 次，会导致贴片错位
  · [参数缺失] C1 没有值，料单里买不到东西
  ...
----------------------------------------------
AI 简报
----------------------------------------------
不能直接下单。最要紧的是全部 5 个元件都没绑封装，贴片厂没
法做。下一步先检查自建符号有没有关联器件、库引用对不对，把
封装补齐再走。
----------------------------------------------
```

（以上为 DeepSeek `deepseek-chat` 的真实输出，非示例。）

没配模型时会优雅降级（打印提示，不影响料单输出）。

> 这是本项目与现有检查类插件的核心差异：**规则负责查，模型负责讲。**

### 探针（结构调查工具）

先看看一个工程文件里到底有什么。不猜字段，只如实报告：

```bash
python tools/inspect_eprj3.py tests/fixtures/demo.eprj3
```

对着自己的工程跑：

```bash
python tools/inspect_eprj3.py "C:/你的工程目录/xxx.eprj3"
```

输出会在工程根目录写一份 `inspect_report.json`。

**预期结果**：打印文件清单、每个 `.esch2` / `.epcb2` 的解析方式（整体 JSON / 按行 / 连续记录）、记录数、顶层字段名，以及疑似位号、型号、封装、数量字段。

## 三个测试案例

全部可用一条命令复现：

| 案例 | 输入 | 预期结果 | 状态 |
|---|---|---|---|
| 正常件 | `tests/fixtures/demo.eprj3`（3 元件） | 读出 3 个元件，归并为 2 行 | ✅ 通过 |
| 脏数据 | `tests/fixtures/dirty.eprj3`（重复位号、缺 R3、缺值） | 报出 4 个问题，不崩溃 | ✅ 通过 |
| 规模件 | `tests/fixtures/large.eprj3`（60 元件，`tools/gen_case.py` 生成） | 归并为 6 行，耗时 0.06s | ✅ 通过 |

```bash
python tools/bom_reader.py tests/fixtures/demo.eprj3
python tools/bom_reader.py tests/fixtures/dirty.eprj3
python tools/bom_reader.py tests/fixtures/large.eprj3
```

> `large.eprj3` 由 `tools/gen_case.py` 生成，是合成数据，不是真实电路，只用于压力与归并正确性测试。

### 跨设备复现（Android / Termux，2026-12-13）

换一台设备、不装任何第三方依赖，从解压到跑完三个案例：

```
$ unzip -q bom-master-v21.zip && cd bom-master
$ python3 tools/bom_reader.py tests/fixtures/demo.eprj3
读出元件：3 个 / 归并后：2 行
体检结果：1 个问题 · [封装缺失] 全部 3 个元件都没绑封装

$ python3 tools/bom_reader.py tests/fixtures/dirty.eprj3
体检结果：4 个问题
  · [位号重复] R1 出现了 2 次
  · [参数缺失] C1 既没有值也没有料号
  · [封装缺失] 全部 5 个元件都没绑封装
  · [位号跳号] R 系列缺 R3

$ python3 tools/bom_reader.py tests/fixtures/large.eprj3
归并后：6 行 / 体检结果：0 个问题
```

三个案例结果与上表一致。Python 3.14（Termux）+ 纯标准库，无 pip 安装。


## 目录结构

```
bom-master/
├─ tools/
│  ├─ bom_reader.py        # 核心：读工程、归并、出料单
│  ├─ check_model.py       # 模型实测：验证厂商可用并留记录
│  └─ inspect_eprj3.py     # 探针：摸清工程结构
├─ tests/
│  └─ fixtures/demo.eprj3  # 结构示例（合成数据，非真实电路）
├─ docs/devlog.md          # 开发记录
├─ docs/roadmap.md         # 拓展方向与优先级
├─ ACCEPTANCE.md           # 目标验收表
└─ README.md
```

## 已知限制

- 体检共 5 项，判定是规则式的；真实工程样本目前只有 1 个（70 元件），误报率还缺更多样本验证
- 封装依赖器件库，自建符号如果没有绑定器件会显示为空
- 模型只做"解释层"，未接入时优雅降级，料单与体检照常输出
- `.eprj` / `.eprj2`（SQLite 格式）暂不支持，只支持 `.eprj3` 文件夹化工程
- 只读不写：不会改动你的工程文件

## 许可

MIT
