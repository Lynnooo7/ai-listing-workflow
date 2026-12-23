# -*- coding: utf-8 -*-
"""全局配置：路径、当前类目、LLM 开关。

切换类目：config.set_category("kitchen")，数据、价格带、名称随之切换。
"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.path.join(BASE_DIR, "data")
OUT_ROOT = os.path.join(BASE_DIR, "output")
ASSET_DIR = os.path.join(BASE_DIR, "assets")

CURRENCY = "$"

ACTIVE = os.environ.get("WORKFLOW_CATEGORY", "pet_supplies")
DATA_DIR = os.path.join(DATA_ROOT, ACTIVE)
OUT_DIR = os.path.join(OUT_ROOT, ACTIVE)
PRODUCTS_CSV = os.path.join(DATA_DIR, "products.csv")
REVIEWS_CSV = os.path.join(DATA_DIR, "reviews.csv")
CATEGORY_NAME = "宠物用品 Pet Supplies"
PRICE_BANDS = []

# LLM：设置环境变量即自动启用真实大模型改写文案，未设置则走内置模板引擎
LLM_API_KEY = (
    os.environ.get("DASHSCOPE_API_KEY")
    or os.environ.get("DEEPSEEK_API_KEY")
    or os.environ.get("OPENAI_API_KEY")
    or ""
)
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen-plus")


def set_category(key: str):
    """切换当前类目：路径、名称、价格带全部跟随。"""
    global ACTIVE, DATA_DIR, OUT_DIR, PRODUCTS_CSV, REVIEWS_CSV, CATEGORY_NAME, PRICE_BANDS
    import categories

    c = categories.get(key)
    ACTIVE = c["key"]
    DATA_DIR = os.path.join(DATA_ROOT, ACTIVE)
    OUT_DIR = os.path.join(OUT_ROOT, ACTIVE)
    PRODUCTS_CSV = os.path.join(DATA_DIR, "products.csv")
    REVIEWS_CSV = os.path.join(DATA_DIR, "reviews.csv")
    CATEGORY_NAME = c["name"]
    PRICE_BANDS = list(c["price_bands"])
    return c


def ensure_dirs():
    for d in (DATA_DIR, OUT_DIR, ASSET_DIR, os.path.dirname(PRODUCTS_CSV)):
        os.makedirs(d, exist_ok=True)


set_category(ACTIVE)