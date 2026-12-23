# -*- coding: utf-8 -*-
"""演示数据集生成器（支持多类目）。

数据集为**结构化合成数据**（固定随机种子可复现），字段结构与 Amazon Best Sellers
抓取结果对齐；接入真实数据时保证同名列即可直接替换。
"""
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import categories
import config


def build_dataset(seed: int = 42, category: str = None):
    key = category or config.ACTIVE
    cfg = config.set_category(key)
    rnd = random.Random(seed)
    config.ensure_dirs()

    products, reviews = [], []
    asin_no = 1000000
    review_no = 0

    for seg in cfg["segments"]:
        for _ in range(seg["n"]):
            brand = rnd.choice(cfg["brands"])
            feature = rnd.choice(seg["features"])
            material = rnd.choice(seg["materials"])
            size = rnd.choice(seg["sizes"])
            price = round(rnd.triangular(seg["lo"], seg["hi"], (seg["lo"] + seg["hi"]) / 2), 2)
            reviews_n = int(min(9800, max(25, rnd.paretovariate(1.15) * 45)))
            rating = round(min(4.9, max(3.6, rnd.gauss(4.28, 0.3) + 0.08 * min(1, reviews_n / 3000))), 1)
            sellers = rnd.randint(2, 38)
            bsr = int(max(180, 260000 / (reviews_n ** 0.55) * rnd.uniform(0.7, 1.4)))
            launch_months = rnd.choice([1, 2, 3, 5, 8, 12, 18, 24, 36, 48])
            return_rate = round(max(0.8, min(14.0, 3.0 + (4.75 - rating) * 4 + rnd.uniform(-1, 1))), 1)
            asin_no += rnd.randint(7, 90)
            asin = "B0" + str(asin_no)

            products.append({
                "sku": f"{seg['key'].upper()}-{asin[-4:]}",
                "asin": asin,
                "brand": brand,
                "title": f"{brand} {feature} {seg['en']}, {material.title()}, {size}",
                "segment": seg["en"],
                "segment_cn": seg["cn"],
                "price": price,
                "rating": rating,
                "reviews": reviews_n,
                "sellers": sellers,
                "bsr": bsr,
                "launch_months": launch_months,
                "material": material,
                "size_label": size,
                "has_video": rnd.choice(["yes", "yes", "no"]),
                "return_rate": return_rate,
            })

            neg_share = min(0.62, max(0.12, (4.75 - rating) * 0.55 + 0.12))
            for _ in range(rnd.randint(5, 9)):
                review_no += 1
                if rnd.random() < neg_share:
                    tag = rnd.choice(seg["pains"])
                    reviews.append({
                        "review_id": f"R{review_no:05d}",
                        "asin": asin, "segment": seg["en"], "rating": rnd.choice([1, 1, 2, 2, 3]),
                        "polarity": "neg", "pain_tag": tag,
                        "text": cfg["pains"][tag]["tpl"],
                    })
                else:
                    reviews.append({
                        "review_id": f"R{review_no:05d}",
                        "asin": asin, "segment": seg["en"], "rating": rnd.choice([4, 5, 5]),
                        "polarity": "pos", "pain_tag": "",
                        "text": rnd.choice(cfg["positive"]),
                    })

    with open(config.PRODUCTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(products[0].keys()))
        w.writeheader()
        w.writerows(products)

    with open(config.REVIEWS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(reviews[0].keys()))
        w.writeheader()
        w.writerows(reviews)

    return products, reviews


def ensure_dataset(category: str = None) -> bool:
    """当前类目的 CSV 不存在时自动生成，返回是否发生了生成。"""
    if category:
        config.set_category(category)
    if os.path.exists(config.PRODUCTS_CSV) and os.path.exists(config.REVIEWS_CSV):
        return False
    build_dataset(category=config.ACTIVE)
    return True


if __name__ == "__main__":
    cat = sys.argv[1] if len(sys.argv) > 1 else config.ACTIVE
    p, r = build_dataset(category=cat)
    print(f"[dataset] {config.CATEGORY_NAME}：SKU {len(p)} 条，评论样本 {len(r)} 条")
    print(f"[dataset] 写入 {config.PRODUCTS_CSV}")