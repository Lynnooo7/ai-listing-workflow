# 跨境电商 AI 自动化运营工作台

一个人做跨境店铺的全流程提效工具：**选品调研 → 多语言 Listing 文案 → 主图/场景图 → 分析报告**，一次命令跑完。

> 这是可运行、可演示的本地实现。核心算法（价格带机会分、竞争强度、痛点聚类）与文案/图片生成全部在本地完成，**不需要任何账号和 API Key 就能跑**；配置 LLM Key 后文案会额外走一次 AI 润色。

---

## 一、跑起来（30 秒）

双击 `run_demo.bat`，或在 PowerShell 里：

```powershell
cd C:\Users\Ljq666888\Desktop\AI-Listing-Workflow
python src\pipeline.py
```

跑完会自动打开选品看板。全流程约 10–15 秒。

指定 SKU / 换自己的白底图 / 换类目：

```powershell
python src\pipeline.py --sku FOUNTAIN-1527 --image D:\my_white.jpg
python src\pipeline.py --no-open
python src\pipeline.py --category kitchen --no-open   # 换成厨房小工具
```

内置两个可跑类目（同一套引擎，证明不是写死一个类目的脚本）：

| key | 类目 | SKU / 评论 | 细分 |
| --- | --- | --- | --- |
| `pet_supplies` | 宠物用品（默认） | 60 / 419 | 狗窝、梳毛刷、慢食盆、猫砂垫、饮水机、牵引绳、背包、磨牙玩具 |
| `kitchen` | 厨房小工具 | 42 / 288 | 切菜器、烘焙垫、磨刀器、香料研磨器、量杯套装、喷油壶、蒜泥压 |

依赖：Python 3.9+、`pandas`、`openpyxl`、`Pillow`。项目已自带独立虚拟环境 `.venv`（`run_demo.bat` 会自动优先使用），无需配置 PATH；换机器时执行 `python -m venv .venv && .venv\Scripts\pip install -r requirements.txt` 即可重建。

---

## 二、输出物

全部落在 `output/<类目>/` 下（`output/pet_supplies/`、`output/kitchen/`），换类目不覆盖。

| 文件 | 内容 |
| --- | --- |
| `output/<类目>/dashboard.html` | 选品分析看板：KPI、价格带需求、细分机会地图、痛点 TOP8 与对策、明细表（单文件，可离线打开、可投屏） |
| `output/<类目>/选品分析报告.xlsx` | 6 个 Sheet：类目概览 / 价格带（含柱状图）/ 细分机会 / 用户痛点 / SKU 明细 / 数据清洗日志 |
| `output/<类目>/listing_<sku>.md` | 6 语言标题 + 五点描述（英/德/法/西/日/中）+ 场景图文案 |
| `output/<类目>/<sku>_01_main.jpg` | 亚马逊主图 1600×1600，纯白背景 |
| `output/<类目>/<sku>_02~04_scene*.jpg` | 3 张场景图 1600×1600，渐变背景 + 卖点文案 |
| `output/<类目>/<sku>_05_social_1080.jpg` | 社媒方图 1080×1080 |
| `output/<类目>/<sku>_00_contact_sheet.jpg` | 整套素材拼图（一眼看全） |

---

## 三、目录结构

```
AI-Listing-Workflow/
├─ run_demo.bat              一键运行（默认跑两个类目）
├─ data/
│  ├─ pet_supplies/          products.csv + reviews.csv（宠物用品）
│  └─ kitchen/               同上（厨房小工具）
├─ assets/
│  └─ source_white_<类目>.png  示例白底图（可替换为真实产品图）
├─ src/
│  ├─ categories.py          类目配置：细分/材质/尺码/痛点/价格带（加类目只改这里）
│  ├─ config.py              路径、当前类目、LLM 配置
│  ├─ dataset.py             演示数据集生成（固定种子，可复现）
│  ├─ clean.py               数据清洗：字段标准化/缺失填补/去重/异常值修正 + 清洗日志
│  ├─ analyze.py             分析引擎：价格带/痛点/竞争强度/机会分
│  ├─ dashboard.py           看板 HTML 生成（内联 SVG，无外部依赖）
│  ├─ listing.py             多语言文案引擎（内置模板 + 可选 LLM）
│  ├─ images.py              白底图 → 主图/场景图（自动抠白底、加投影、排版文案）
│  ├─ jimeng.py              即梦（火山方舟 Seedream）图生图适配器（可选）
│  ├─ report.py              Excel 报告导出
│  └─ pipeline.py            流水线串联（CLI）
├─ docs/
│  ├─ AI辅助运营操作手册.md    SOP：流程、判定标准、提示词、校验清单
│  ├─ Coze工作流搭建蓝图.md    在 Coze 里复制同一套逻辑的节点设计
│  └─ 即梦生图接入指南.md      开通、环境变量、提示词与核验清单
└─ output/<类目>/            运行结果
```

### 加一个新类目（约 20 分钟）

在 `src/categories.py` 里复制一份配置，改 `segments`（细分名/价格区间/材质/尺码/痛点标签）、`pains`（痛点中文名 + 主题 + 改进建议 + 评论模板）、`price_bands`，然后在 `src/listing.py` 的 `SEG_I18N` / `MATERIAL_I18N` 补多语言词条。分析、看板、报告、图片会自动适配；文案里查不到词条时自动回退成英文名，不会串到别的产品。

---

## 四、数据说明（重要）

`data/<类目>/*.csv` 是**结构化演示数据**：字段与真实类目抓取结果完全一致（SKU/ASIN/价格/评分/评论数/卖家数/BSR/材质/尺寸/退货率/痛点标签），用固定随机种子生成，可复现。

换成真实数据只需要：把抓取结果整理成同样的列名，覆盖 `data/<类目>/products.csv` 与 `data/<类目>/reviews.csv`，重跑即可——`src/clean.py` 会自动做字段标准化、缺失值填补、SKU/ASIN 去重与价格/评分/退货率越界修正，并把每一步写进 Excel「数据清洗」页与看板页脚，随后分析、看板、报告、文案全部自动适配。

> 演示时如果被问到数据来源，直接说：这份是结构对齐的样本数据，真实跑的时候接的是榜单抓取/第三方数据源。不要说是实时抓取的。

模型口径：
- **预估月销** = `50000 / BSR^0.62`，经验换算，用于横向比较，不是平台官方数据；
- **竞争强度** = 卖家密度 36% + 头部评论集中度 34% + 平均评分 18% + 新品占比 12%，0–100；
- **机会分** = 需求 40% + 低竞争 35% + 痛点可解度 25%，再按退货率扣减。

---

## 五、接 LLM（可选）

```powershell
$env:DASHSCOPE_API_KEY="sk-xxx"          # 或 DEEPSEEK_API_KEY / OPENAI_API_KEY
$env:LLM_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:LLM_MODEL="qwen-plus"
python src\pipeline.py
```

配置后英文五点会走一次模型润色；接口失败自动回退模板，不影响出结果。

---

## 六、接即梦生图（可选，场景图升级）

默认场景图为本地排版合成（离线可跑、不花钱）。配置火山方舟 Key 后，3 张场景图自动切换为**即梦图生图**（保持白底图产品外观不变，生成真实生活场景），主图仍为本地纯白合成以保证合规：

```powershell
$env:ARK_API_KEY = "你的方舟APIKey"
.venv\Scripts\python.exe src\pipeline.py --no-open --image "D:\你的真实白底图.jpg"
```

开通、模型 ID、提示词改动与踩坑说明见 **`docs/即梦生图接入指南.md`**。无 Key 或调用失败时逐张自动回退本地合成，流水线不中断。

---

## 七、5 分钟演示脚本

1. **0:00 痛点**：一个人做店，选品调研 3 天、上架素材 2 小时。——「现在用一条命令。」
2. **0:30 跑流水线**：双击 `run_demo.bat`，展示 6 个步骤滚动跑，两个类目各 14 秒左右结束。
3. **1:00 看板**：先讲 KPI（宠物竞争强度 49.8/100、中等），再讲价格带（哪个带需求集中又没被头部吃死），再讲细分机会地图（气泡大小 = SKU 数，数字 = 机会分），最后落在「三个差异化切入点 + 对应改进动作」。
4. **2:30 换类目（通用性证明）**：`python src\pipeline.py --category kitchen`，30 秒后再开看板——类目换成厨房小工具，竞争强度 56.4/100，第一机会变成多功能切菜器（69.9），痛点变成「难清洗 / 尺寸不符 / 刀片变钝」。一句「同一套引擎，换类目只改一份配置」。
5. **3:00 报告**：打开 xlsx，展示 6 个 Sheet（含「数据清洗」日志）和价格带柱状图——「选品会要的材料直接导出。」
6. **3:30 素材**：打开 listing md（6 语言标题 + 五点）+ contact sheet（主图 + 3 张场景图）。强调：一张白底图进去，多语言文案 + 5 张图出来；文案里的材质/容量/受众随 SKU 自动换，痛点头号对应当前细分的真实差评。
7. **4:30 SOP**：展示《AI 辅助运营操作手册》——判定标准、提示词、校验清单，「换类目换人也能跑」。
8. **收尾**：把耗时换算成「3 天→10 分钟 / 2 小时→15 分钟」，这就是简历上那句话的出处。

---

## 八、边界（别在演示时说过头）

- 不做真实平台抓取（反爬、账号风险），接数据靠外部导入；
- 未配 `ARK_API_KEY` 时图片是**排版合成**（抠背景 + 渐变 + 文案），不是 AI 生成真实场景图；配 Key 后场景图走即梦图生图（见 §六），主图始终本地合成；
- 多语言是模板 + 词表翻译，质量达到「可直接上架」的通用文案水平，专业术语仍需人工过一遍。
