# -*- coding: utf-8 -*-
"""一键流水线：数据 → 分析 → 看板 → 文案 → 图片 → 报告。

用法：
    python src/pipeline.py                # 全流程（默认打开看板）
    python src/pipeline.py --no-open      # 不自动打开浏览器
    python src/pipeline.py --sku BRUSH-1234 --image D:/my_white.jpg
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import config


def _banner(n, total, text):
    print(f"\n[{n}/{total}] {text}")
    print("-" * 62)


def _write_listing_md(L, product, path):
    lines = []
    lines.append(f"# {product['brand']} · {product['segment_cn']}  Listing 素材包\n")
    lines.append(f"- SKU：`{L['sku']}`　ASIN：`{L['asin']}`")
    lines.append(f"- 材质：{L['material']}　尺寸：{L['size']}")
    if L["pain_focus"]["label"]:
        lines.append(f"- 痛点对策：**{L['pain_focus']['label']}** → {L['pain_focus']['action']}")
    lines.append("\n## 一、多语言标题\n")
    lines.append("| 语言 | 标题 |")
    lines.append("| --- | --- |")
    for lang, t in L["titles"].items():
        lines.append(f"| {lang.upper()} | {t} |")
    lines.append("\n## 二、五点描述\n")
    for lang, arr in L["bullets"].items():
        lines.append(f"### {lang.upper()}")
        for i, b in enumerate(arr, 1):
            lines.append(f"{i}. {b}")
        lines.append("")
    lines.append("## 三、场景图文案（用于图片合成）\n")
    for i, (hl, sub) in enumerate(L["scenes"], 1):
        lines.append(f"{i}. **{hl}** — {sub}")
    lines.append("\n## 四、生成说明\n")
    lines.append("- 文案由内置多语言模板引擎生成，材质/尺寸/受众按 SKU 自动替换；")
    lines.append("- 配置 `LLM_API_KEY` 后，英文五点会额外经过一次 AI 润色（失败自动回退模板）；")
    lines.append("- 主图与场景图为 1600×1600，主图纯白背景可直接上传亚马逊。")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def run(sku=None, image=None, open_dash=True, category=None):
    if category:
        config.set_category(category)
    total = 6
    t0 = time.time()

    print("=" * 62)
    print("  跨境电商 AI 自动化运营工作台 · 本地流水线 v1.0")
    print(f"  类目：{config.CATEGORY_NAME}｜输出目录：{config.OUT_DIR}")
    print("=" * 62)

    _banner(1, total, "载入数据（缺失时自动生成演示数据集）")
    from dataset import ensure_dataset

    created = ensure_dataset()
    print("   数据已就绪" if not created else "   首次运行：已生成演示数据集")

    _banner(2, total, "选品分析：价格带 / 痛点 / 竞争强度 / 机会分")
    from analyze import analyze

    res = analyze()
    s = res["summary"]
    for line in res["clean_log"]["actions"][:6]:
        print(f"   · 清洗：{line}")
    if len(res["clean_log"]["actions"]) > 6:
        print(f"   · 清洗：其余 {len(res['clean_log']['actions']) - 6} 项修正见 Excel「数据清洗」页")
    print(f"   {s['sku_count']} 个 SKU，{s['review_sample']} 条评论，竞争强度 {s['competition']}/100（{s['competition_level']}）")

    _banner(3, total, "生成可视化选品看板")
    from dashboard import build as build_dash

    dash_path = build_dash(res)
    print(f"   {dash_path}")

    _banner(4, total, "生成多语言 Listing 文案")
    from listing import build_listing

    df = res["products"]
    if sku:
        hit = df[df.sku == sku]
        if hit.empty:
            print(f"   ⚠ 未找到 SKU {sku}，改为自动挑选")
            sku = None
    if not sku:
        top_seg = res["segments"][0]["segment"]
        cand = df[df.segment == top_seg]
        sku = (cand if len(cand) else df).sort_values("reviews", ascending=False).iloc[0]["sku"]

    product = df[df.sku == sku].iloc[0].to_dict()
    seg_neg = res["reviews"][
        (res["reviews"]["segment"] == product["segment"]) & (res["reviews"]["polarity"] == "neg")
    ]
    seg_pain = None
    if len(seg_neg):
        _tag = seg_neg["pain_tag"].value_counts().index[0]
        seg_pain = next((p for p in res["pains"] if p["tag"] == _tag), None)
    L = build_listing(product, seg_pain)
    slug = sku.lower().replace("_", "-")
    md_path = _write_listing_md(L, product, os.path.join(config.OUT_DIR, f"listing_{slug}.md"))
    print(f"   选中 {sku}（{product['segment_cn']}）")
    print(f"   {md_path}")

    _banner(5, total, "生成主图 / 场景图（1600×1600）")
    from images import build_all, ensure_source

    src = image or ensure_source()
    print(f"   源图：{src}")
    imgs = build_all(src, L["scenes"], out_dir=config.OUT_DIR, slug=slug,
                     social=(product["brand"], product["segment_cn"], f"{L['segment']} · {L['size']}"))
    for k in ("main", "scene_1", "scene_2", "scene_3", "social"):
        print(f"   {k:9} {os.path.basename(imgs[k])}")

    _banner(6, total, "导出 Excel 分析报告")
    from report import build as build_report

    xlsx = build_report(res)
    print(f"   {xlsx}")

    cost = time.time() - t0
    print("\n" + "=" * 62)
    print(f"  完成，用时 {cost:.1f} 秒。")
    print(f"  演示入口：{os.path.relpath(dash_path, config.BASE_DIR)}（浏览器打开）")
    print("=" * 62)

    if open_dash:
        try:
            os.startfile(dash_path)
        except Exception:
            pass
    return {"dashboard": dash_path, "report": xlsx, "listing": md_path, "images": imgs}


if __name__ == "__main__":
    import categories

    ap = argparse.ArgumentParser(description="AI 选品 + 素材生成流水线")
    ap.add_argument("--category", choices=sorted(categories.CATEGORIES), help="类目 key（默认读环境变量或宠物用品）")
    ap.add_argument("--sku", help="指定要生成素材的 SKU")
    ap.add_argument("--image", help="自定义白底图路径")
    ap.add_argument("--no-open", action="store_true", help="不自动打开看板")
    a = ap.parse_args()
    run(sku=a.sku, image=a.image, open_dash=not a.no_open, category=a.category)