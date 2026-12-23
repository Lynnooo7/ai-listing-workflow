# -*- coding: utf-8 -*-
"""选品分析引擎：价格带 / 痛点 / 竞争强度 / 机会评分。

输入：data/products.csv, data/reviews.csv
输出：结构化 dict，供看板、Excel 报告、Listing 生成共用。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd

import categories
import clean
import config


def _scale(series, lo=0.0, hi=100.0):
    """min-max 归一到 [lo, hi]；全等时取中值。"""
    s = pd.Series(series).astype(float)
    mn, mx = s.min(), s.max()
    if mx - mn < 1e-9:
        return pd.Series([(lo + hi) / 2] * len(s), index=s.index)
    return (s - mn) / (mx - mn) * (hi - lo) + lo


def load_data():
    products, reviews, clean_log = clean.load_cleaned(config.PRODUCTS_CSV, config.REVIEWS_CSV)
    # BSR → 月销估算（经验模型，非平台官方数据，仅用于横向比较）
    products["est_monthly_sales"] = (50000 / (products["bsr"].astype(float) ** 0.62)).clip(lower=1).round(0)
    return products, reviews, clean_log


def _competition(sub: pd.DataFrame):
    """竞争强度 0-100，越高越卷。"""
    if len(sub) == 0:
        return 0.0
    sellers = sub["sellers"].mean()
    total_rev = max(sub["reviews"].sum(), 1)
    top20 = sub.nlargest(max(1, int(len(sub) * 0.2)), "reviews")["reviews"].sum()
    top_share = top20 / total_rev                       # 头部集中度 0-1
    rating = sub["rating"].mean()                        # 评分高说明成熟玩家多
    new_share = (sub["launch_months"] <= 6).mean()       # 新品占比：高=仍有机会，略降竞争分

    seller_n = min(1.0, sellers / 40) * 100
    hhi_n = min(1.0, top_share) * 100
    rating_n = max(0.0, min(1.0, (rating - 3.6) / 1.3)) * 100
    new_n = new_share * 100

    score = 0.36 * seller_n + 0.34 * hhi_n + 0.18 * rating_n + 0.12 * new_n
    return round(score, 1)


def analyze(category=None):
    if category:
        config.set_category(category)
    products, reviews, clean_log = load_data()
    n_sku = len(products)

    # ---------- 价格带 ----------
    bands = []
    for lo, hi, label in config.PRICE_BANDS:
        sub = products[(products.price >= lo) & (products.price < hi)]
        if len(sub) == 0:
            continue
        bands.append({
            "label": label,
            "sku": int(len(sub)),
            "share": round(len(sub) / n_sku * 100, 1),
            "avg_price": round(float(sub.price.mean()), 2),
            "avg_rating": round(float(sub.rating.mean()), 2),
            "median_reviews": int(sub.reviews.median()),
            "avg_return": round(float(sub.return_rate.mean()), 1),
            "est_sales": int(sub.est_monthly_sales.sum()),
            "competition": _competition(sub),
        })

    # ---------- 细分品类 ----------
    seg_rows = []
    for seg, sub in products.groupby("segment"):
        seg_rows.append({
            "segment": seg,
            "segment_cn": sub["segment_cn"].iloc[0],
            "sku": int(len(sub)),
            "avg_price": round(float(sub.price.mean()), 2),
            "avg_rating": round(float(sub.rating.mean()), 2),
            "median_reviews": int(sub.reviews.median()),
            "avg_sellers": round(float(sub.sellers.mean()), 1),
            "avg_return": round(float(sub.return_rate.mean()), 1),
            "est_sales": int(sub.est_monthly_sales.sum()),
            "video_rate": round(float((sub.has_video == "yes").mean() * 100), 0),
            "competition": _competition(sub),
        })
    seg_df = pd.DataFrame(seg_rows)

    # ---------- 痛点 ----------
    neg = reviews[reviews.polarity == "neg"]
    pain_rows = []
    for tag, g in neg.groupby("pain_tag"):
        asins = g.asin.unique()
        sub_p = products[products.asin.isin(asins)]
        meta = categories.pain_meta(config.ACTIVE, tag)
        pain_rows.append({
            "tag": tag,
            "label": meta.get("label", tag),
            "theme": meta.get("theme", ""),
            "mentions": int(len(g)),
            "share": round(len(g) / max(1, len(neg)) * 100, 1),
            "sku_affected": int(len(asins)),
            "avg_rating": round(float(sub_p.rating.mean()), 2) if len(sub_p) else 0,
            "avg_return": round(float(sub_p.return_rate.mean()), 1) if len(sub_p) else 0,
            "improvement": meta.get("improvement", ""),
            "example": g.text.iloc[0],
        })
    pain_df = pd.DataFrame(pain_rows).sort_values("mentions", ascending=False).reset_index(drop=True)

    # ---------- 机会评分 ----------
    # 需求（预估销量）40% + 低竞争 35% + 痛点可解 25%，再按退货率扣分
    seg_df["demand_n"] = _scale(seg_df["est_sales"])
    seg_df["anti_comp"] = 100 - _scale(seg_df["competition"])
    pain_by_seg = neg.groupby("segment").size()
    seg_df["pain_n"] = seg_df["segment"].map(
        lambda s: float(pain_by_seg.get(s, 0)) / max(1, neg.groupby("segment").size().max())
    ) * 100
    seg_df["opportunity"] = (
        0.40 * seg_df["demand_n"] + 0.35 * seg_df["anti_comp"] + 0.25 * seg_df["pain_n"]
    )
    seg_df["opportunity"] = (seg_df["opportunity"] - seg_df["avg_return"] * 1.2).clip(lower=0).round(1)
    seg_df = seg_df.sort_values("opportunity", ascending=False).reset_index(drop=True)

    # ---------- 类目整体 ----------
    overall_comp = _competition(products)
    summary = {
        "category": config.CATEGORY_NAME,
        "sku_count": n_sku,
        "review_sample": int(len(reviews)),
        "neg_sample": int(len(neg)),
        "median_price": round(float(products.price.median()), 2),
        "avg_rating": round(float(products.rating.mean()), 2),
        "avg_return": round(float(products.return_rate.mean()), 1),
        "est_sales": int(products.est_monthly_sales.sum()),
        "competition": overall_comp,
        "competition_level": (
            "极高" if overall_comp >= 75 else "偏高" if overall_comp >= 55 else "中等" if overall_comp >= 35 else "较低"
        ),
        "per_sku_sales": int(products.est_monthly_sales.median()),
    }

    # ---------- 结论 ----------
    # 单个 SKU 的价格带不做推荐（样本太少，容易被一个爆款带偏）
    eligible = [b for b in bands if b["sku"] >= 2] or bands
    best_band = max(eligible, key=lambda b: b["est_sales"] / max(1, b["sku"]) * (1 - b["competition"] / 130))
    best_seg = seg_df.iloc[0]
    top_pains = pain_df.head(3)

    conclusions = [
        f"价格带机会最大的是 {best_band['label']}：{best_band['sku']} 个 SKU 分摊约 {best_band['est_sales']:,} 件/月，"
        f"竞争强度 {best_band['competition']}/100，单 SKU 平均需求高于类目中位。",
        f"细分赛道优先做 {best_seg['segment_cn']}（{best_seg['segment']}）：机会分 {best_seg['opportunity']}/100，"
        f"均价 ${best_seg['avg_price']}，退货率 {best_seg['avg_return']}%。",
        "差异化切入点（按痛点提及量排序）：" + "、".join(
            f"{r['label']}（{r['share']}%，涉及 {r['sku_affected']} 个 SKU）" for _, r in top_pains.iterrows()
        ) + "。",
        f"类目整体竞争强度 {overall_comp}/100（{summary['competition_level']}），"
        f"平均评分 {summary['avg_rating']}、平均退货率 {summary['avg_return']}%，新品仍有切入口。",
    ]

    return {
        "summary": summary,
        "bands": bands,
        "segments": seg_df.to_dict(orient="records"),
        "pains": pain_df.to_dict(orient="records"),
        "conclusions": conclusions,
        "products": products,
        "reviews": reviews,
        "clean_log": clean_log,
    }


if __name__ == "__main__":
    _cat = sys.argv[1] if len(sys.argv) > 1 else None
    r = analyze(_cat)
    s = r["summary"]
    print(f"[analyze] 类目 {s['category']}")
    print(f"[analyze] SKU {s['sku_count']} / 评论样本 {s['review_sample']} / 中位价 ${s['median_price']}")
    print(f"[analyze] 类目竞争强度 {s['competition']}/100（{s['competition_level']}）")
    print("[analyze] 价格带：")
    for b in r["bands"]:
        print(f"   {b['label']:>9} | SKU {b['sku']:>2} | 均价 ${b['avg_price']:>6} | 评分 {b['avg_rating']} "
              f"| 竞争 {b['competition']:>5} | 预估月销 {b['est_sales']:>6}")
    print("[analyze] Top5 细分机会：")
    for s_ in r["segments"][:5]:
        print(f"   {s_['segment_cn']:<12} 机会分 {s_['opportunity']:>5} 竞争 {s_['competition']:>5} 均价 ${s_['avg_price']}")
    print("[analyze] Top5 痛点：")
    for p in r["pains"][:5]:
        print(f"   {p['label']:<16} {p['mentions']:>3} 条 / {p['share']:>4}% / 影响 {p['sku_affected']} SKU")
    print("[analyze] 结论：")
    for c in r["conclusions"]:
        print("   -", c)