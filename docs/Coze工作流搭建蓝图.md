# Coze 工作流搭建蓝图

目标：在 Coze（扣子）里复刻 `src/` 的同一套逻辑，两个工作流 + 一个知识库，30–60 分钟可搭完。
本地 Python 版本已经把全部算法验证过，Coze 里照抄节点与提示词即可，不需要重新设计。

---

## 0. 总体结构

```
工作流 A：选品分析（输入类目 → 输出看板数据 + 结论）
   开始 → 数据获取 → 代码清洗 → 大模型分析 → 代码算分 → 结束(JSON/表格)

工作流 B：素材生成（输入产品 + 白底图 → 输出文案与图片）
   开始 → 大模型(五点) → 大模型(多语言) → 图像处理/生成 → 结束

知识库：产品资料库（材质、尺码、合规词、品牌语气）
```

---

## 1. 工作流 A：选品分析

### 1.1 开始节点变量

| 变量 | 类型 | 说明 |
| --- | --- | --- |
| `category_keyword` | String | 类目关键词，如 `pet water fountain` |
| `marketplace` | String | `US` / `DE` / `JP` |
| `top_n` | Integer | 抓取 SKU 数，建议 50–100 |

### 1.2 数据获取节点（三选一）

| 方案 | 说明 | 风险 |
| --- | --- | --- |
| 插件市场的电商数据插件 | 最省事，直接返回 JSON | 部分要额度/付费，字段不全 |
| 网页抓取插件（Browser / Link Reader） | 抓榜单页 + 详情页 | 平台反爬，成功率不稳定 |
| 自建 API（第三方数据服务） | 最稳，字段最全 | 要付费，需要 Key |

> 演示建议：抓取节点保留，但**加一个「演示数据」分支**（条件判断节点），抓取失败或演示时读固定数据集，保证现场不翻车。

### 1.3 代码节点：清洗成统一结构

Python 节点入参 `raw`（JSON 字符串），输出 `products`（数组）：

```python
import json

def main(params):
    data = json.loads(params["raw"])
    out = []
    for i, it in enumerate(data[: params.get("top_n", 60)]):
        out.append({
            "sku": it.get("asin") or f"SKU-{i}",
            "title": it.get("title", ""),
            "price": float(it.get("price") or 0),
            "rating": float(it.get("rating") or 0),
            "reviews": int(it.get("reviews") or 0),
            "sellers": int(it.get("sellers") or 1),
            "bsr": int(it.get("bsr") or 999999),
            "material": it.get("material", ""),
            "size_label": it.get("size", ""),
        })
    return {"products": out}
```

### 1.4 大模型节点：类目机会分析

提示词见《AI 辅助运营操作手册》§5.1，直接把 `{类目}` 换成 `{{category_keyword}}`，
输出格式要求：JSON（价格带表 + 竞争评分 + 三条结论），便于后续节点消费。

### 1.5 代码节点：算分（与本地 `analyze.py` 一致）

```python
def main(params):
    ps = params["products"]
    bands_def = [(0,10,"< $10"),(10,15,"$10-15"),(15,20,"$15-20"),
                 (20,30,"$20-30"),(30,45,"$30-45"),(45,10**9,"> $45")]
    bands = []
    for lo, hi, label in bands_def:
        sub = [p for p in ps if lo <= p["price"] < hi]
        if not sub:
            continue
        total_rev = max(1, sum(p["reviews"] for p in sub))
        top = sorted(sub, key=lambda x: -x["reviews"])[: max(1, len(sub)//5)]
        top_share = sum(p["reviews"] for p in top) / total_rev
        sellers = sum(p["sellers"] for p in sub) / len(sub)
        rating = sum(p["rating"] for p in sub) / len(sub)
        competition = round(0.36*min(1, sellers/40)*100 + 0.34*min(1, top_share)*100
                            + 0.18*max(0, min(1,(rating-3.6)/1.3))*100, 1)
        bands.append({
            "label": label, "sku": len(sub),
            "est_sales": int(sum(50000/(max(1,p["bsr"])**0.62) for p in sub)),
            "competition": competition,
        })
    return {"bands": bands}
```

### 1.6 输出

- 文本/表格节点：价格带表 + Top3 结论（直接可读）
- 或接「卡片」节点，做成可转发的分析卡片
- 有飞书/企微插件的话，直接推到群里

---

## 2. 工作流 B：素材生成

### 2.1 开始节点变量

| 变量 | 类型 | 说明 |
| --- | --- | --- |
| `product` | JSON | 品牌/品类/材质/尺寸/目标宠物/首位痛点 |
| `white_image` | Image | 白底图 |
| `langs` | Array | 目标语言，默认 `["en","de","fr","es","ja"]` |

### 2.2 大模型节点 1：五点描述（提示词 §5.3）

输出 5 行，`enable_structured_output = false`，行数校验加条件判断节点。

### 2.3 大模型节点 2：多语言本地化（提示词 §5.4）

`langs` 用**循环节点**逐个跑，或一次性让模型输出 JSON：`{"de": {...}, "fr": {...}}`。
建议一次性输出 JSON，省节点、省额度，但要在提示词里明确 schema。

### 2.4 图片节点

| 需求 | 节点 | 说明 |
| --- | --- | --- |
| 去白底 | 图像处理插件（抠图/移除背景） | 输出透明 PNG |
| 主图 | 图像编辑插件：铺 1600×1600 白底 + 居中缩放 | 亚马逊主图规范 |
| 场景图 | 图像生成节点（文生图）或本地 `images.py` 合成 | 生成式更真实，但要控产品一致性；本地合成更稳 |
| 文案上版 | 图像编辑插件：叠字 | 主标 ≤6 词 |

> 演示建议：图片环节用本地 `images.py` 出图（稳定、可控），Coze 里只做文案。混合方案最不会翻车。

### 2.5 结束节点

返回：标题（多语言）、五点（多语言）、主图 URL、场景图 URL。

---

## 3. 知识库

- **产品资料库**：材质对照表、尺码换算、卖点库（上传 `listing.py` 里的 `MATERIAL_I18N`、`BULLETS_TPL` 导出的 CSV）
- **合规词库**：禁用词（best/#1/100%/治疗/杀菌…），大模型节点里挂上做前置约束
- 召回策略：Top-K 3–5，相似度阈值 0.5 以上

---

## 4. 搭完必须做的三件事

1. **固定测试用例**：同一份输入 `category_keyword=pet water fountain`，跑 3 次，结果应基本一致；波动大就把温度调到 0.2–0.4。
2. **加失败兜底**：抓取节点后加条件判断，空数据走演示数据集分支；大模型节点加重试 2 次。
3. **控额度**：一次完整跑 = 3–4 次模型调用；演示前用 `top_n=30` 压成本，正式跑再放开。

---

## 5. 与本地版本的关系

| 能力 | 本地 Python | Coze |
| --- | --- | --- |
| 算法可控性 | 完全可控，可版本管理 | 依赖节点配置，改动留痕弱 |
| 演示稳定性 | 高（离线、13 秒跑完） | 中（依赖插件成功率与额度） |
| 团队协作 | 要装环境 | 分享链接即可用 |
| 适合场景 | 自己用、演示、深度定制 | 团队日常跑、非技术同事使用 |

**结论**：简历里写「用 Coze 搭建」，本地这套就是同一逻辑的验证版本；两者文案与算分口径一致，可以互相对照。