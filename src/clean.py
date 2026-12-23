# -*- coding: utf-8 -*-
"""数据清洗模块：字段标准化 / 缺失值填补 / 去重 / 异常值修正，并输出可追溯的清洗日志。

设计原则：只做保守修正，不编造关键标识（SKU/ASIN 缺失的行直接剔除）；
每一步动作都记入 log，便于人工复核 AI _INPUT 质量。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

# 数值字段合法区间 (下限, 上限)；None 表示不设上限
PRODUCT_RANGES = {
    "price": (0.1, 2000.0),
    "rating": (1.0, 5.0),
    "reviews": (0, None),
    "sellers": (1, None),
    "bsr": (1, None),
    "return_rate": (0.0, 60.0),
    "launch_months": (0, 120),
}
NUMERIC_FILL = {
    "price": "median", "rating": "median", "reviews": 0,
    "sellers": 1, "bsr": 999999, "return_rate": "median", "launch_months": 0,
}
PRODUCT_TEXT_DEFAULTS = {
    "sku": "", "asin": "", "brand": "Unknown", "title": "",
    "segment": "other", "segment_cn": "其他", "material": "",
    "size_label": "", "has_video": "no",
}


def _norm_columns(df):
    df = df.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def clean_products(df):
    """清洗商品榜单表，返回 (df, log)。"""
    log = {"actions": [], "rows_in": len(df)}
    df = _norm_columns(df)

    # 1) 关键标识缺失的行剔除
    for col in ("sku", "asin"):
        if col not in df.columns:
            df[col] = ""
        s = df[col].astype("object")
        df[col] = s.where(s.notna(), "").astype(str).str.strip()
    bad = (df["sku"].isin(["", "nan", "None"])) | (df["asin"].isin(["", "nan", "None"]))
    if bad.any():
        df = df[~bad].copy()
        log["actions"].append(f"剔除缺少 SKU/ASIN 的记录 {int(bad.sum())} 条")

    # 2) 文本字段去空白 + 默认值
    for col, default in PRODUCT_TEXT_DEFAULTS.items():
        if col not in df.columns:
            df[col] = default
            log["actions"].append(f"补充缺失字段 {col}")
        df[col] = df[col].fillna(default).astype(str).str.strip()
        df[col] = df[col].replace({"": default, "nan": default, "None": default})
    df["has_video"] = df["has_video"].str.lower().map(
        lambda x: "yes" if x in ("yes", "true", "1", "y") else "no"
    )

    # 3) 数值类型转换 + 缺失填补 + 越界修正
    for col, (lo, hi) in PRODUCT_RANGES.items():
        if col not in df.columns:
            df[col] = np.nan
        raw = pd.to_numeric(df[col], errors="coerce")
        n_bad = int(raw.isna().sum())
        if n_bad:
            fill = raw.median() if NUMERIC_FILL[col] == "median" else NUMERIC_FILL[col]
            if pd.isna(fill):
                fill = 0
            raw = raw.fillna(fill)
            log["actions"].append(f"{col} 非数值/缺失 {n_bad} 处 → 填补为 {round(float(fill), 2)}")
        clipped = raw.clip(lower=lo, upper=hi)
        n_clip = int((clipped != raw).sum())
        if n_clip:
            log["actions"].append(f"{col} 越界值 {n_clip} 处 → 修正至 [{lo}, {hi or '∞'}]")
        df[col] = clipped

    for col in ("reviews", "sellers", "bsr", "launch_months"):
        df[col] = df[col].round().astype(int)

    # 4) 去重（同 SKU 保留评论数最多的一条）
    dup = int(df.duplicated(subset=["sku"], keep=False).sum())
    if dup:
        df = df.sort_values("reviews", ascending=False).drop_duplicates(subset=["sku"], keep="first")
        log["actions"].append(f"SKU 重复记录 {dup} 条 → 保留评论数最多的一条")
    # ASIN 重复但 SKU 不同：保留首次出现
    dup_asin = int(df.duplicated(subset=["asin"]).sum())
    if dup_asin:
        df = df.drop_duplicates(subset=["asin"], keep="first")
        log["actions"].append(f"ASIN 重复记录 {dup_asin} 条 → 去重")

    df = df.reset_index(drop=True)
    log["rows_out"] = len(df)
    log["removed"] = log["rows_in"] - log["rows_out"]
    log["summary"] = (
        f"商品表清洗：{log['rows_in']} → {log['rows_out']} 行，"
        f"执行 {len(log['actions'])} 项修正" if log["actions"]
        else f"商品表清洗：{log['rows_in']} 行，无需修正"
    )
    return df, log


def clean_reviews(df):
    """清洗评论表，返回 (df, log)。"""
    log = {"actions": [], "rows_in": len(df)}
    df = _norm_columns(df)
    for col in ("asin", "segment", "polarity", "pain_tag", "text", "rating", "review_id"):
        if col not in df.columns:
            df[col] = np.nan
            log["actions"].append(f"补充缺失字段 {col}")

    df["text"] = df["text"].fillna("").astype(str).str.strip()
    empty = df["text"].isin(["", "nan", "None"])
    if empty.any():
        df = df[~empty].copy()
        log["actions"].append(f"剔除空评论 {int(empty.sum())} 条")

    for col in ("asin", "segment", "pain_tag"):
        df[col] = df[col].fillna("").astype(str).str.strip()
    bad = df["asin"].isin(["", "nan", "None"])
    if bad.any():
        df = df[~bad].copy()
        log["actions"].append(f"剔除缺少 ASIN 的评论 {int(bad.sum())} 条")
    df["pain_tag"] = df["pain_tag"].replace({"": "未分类", "nan": "未分类"})

    df["polarity"] = df["polarity"].fillna("").astype(str).str.strip().str.lower()
    unknown = ~df["polarity"].isin(["pos", "neg", "neutral"])
    if unknown.any():
        r = pd.to_numeric(df["rating"], errors="coerce")
        df.loc[unknown, "polarity"] = np.where(
            r[unknown] <= 2, "neg", np.where(r[unknown] >= 4, "pos", "neutral")
        )
        log["actions"].append(f"按评分补全情感标签 {int(unknown.sum())} 条")

    # 有 review_id 时按 (asin, review_id) 去重；否则用「文本+评分+情感+痛点」保守判定，
    # 避免把模板化但评级/痛点不同的真实评论误删
    key = ["asin", "review_id"] if "review_id" in df.columns and df["review_id"].astype(str).str.strip().ne("").any() \
        else ["asin", "text", "rating", "polarity", "pain_tag"]
    dup = int(df.duplicated(subset=key).sum())
    if dup:
        df = df.drop_duplicates(subset=key, keep="first")
        log["actions"].append(f"重复评论 {dup} 条 → 去重")

    df = df.reset_index(drop=True)
    log["rows_out"] = len(df)
    log["removed"] = log["rows_in"] - log["rows_out"]
    log["summary"] = (
        f"评论表清洗：{log['rows_in']} → {log['rows_out']} 行，"
        f"执行 {len(log['actions'])} 项修正" if log["actions"]
        else f"评论表清洗：{log['rows_in']} 行，无需修正"
    )
    return df, log


def load_cleaned(products_csv, reviews_csv):
    """读取两份 CSV 并清洗，返回 (products, reviews, clean_log)。"""
    products, p_log = clean_products(pd.read_csv(products_csv, encoding="utf-8-sig"))
    reviews, r_log = clean_reviews(pd.read_csv(reviews_csv, encoding="utf-8-sig"))
    return products, reviews, {
        "products": p_log,
        "reviews": r_log,
        "actions": p_log["actions"] + r_log["actions"],
        "summary": p_log["summary"] + "；" + r_log["summary"],
    }


if __name__ == "__main__":
    import config

    _, _, log = load_cleaned(config.PRODUCTS_CSV, config.REVIEWS_CSV)
    print("[clean]", log["summary"])
    for a in log["actions"]:
        print("   -", a)
