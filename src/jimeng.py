# -*- coding: utf-8 -*-
"""即梦（火山方舟 Seedream）生图适配器——可选增强模块。

接入方式（火山方舟 OpenAI 兼容接口，无需装额外 SDK）：
    1) 在 https://ark.volcengine.com/ 创建 API Key，并在「开通管理」开通 Seedream 图像模型；
    2) 设置环境变量 ARK_API_KEY（或 JIMENG_API_KEY）；
    3) 重跑 python src/pipeline.py，场景图自动切换为即梦生成，失败自动回退本地合成。

可选环境变量：
    ARK_IMAGE_MODEL  默认 doubao-seedream-5-0-pro-260628（可换 doubao-seedream-4-0-260415 等）
    ARK_BASE_URL     默认 https://ark.cn-beijing.volces.com/api/v3
    JIMENG_SIZE      默认 2048x2048（生成后由 images.py 统一缩放到 1600×1600）

注意：亚马逊主图必须纯白、无文字、无道具，绝不让生图模型改产品外观，
因此本模块只用于 3 张场景图，主图仍由本地抠底合成。
"""
import base64
import io
import json
import os
import urllib.error
import urllib.request

from PIL import Image

DEFAULT_MODEL = "doubao-seedream-5-0-pro-260628"
DEFAULT_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DEFAULT_SIZE = "2048x2048"


def api_key():
    return os.getenv("ARK_API_KEY") or os.getenv("JIMENG_API_KEY") or ""


def enabled():
    return bool(api_key())


def _data_url(path):
    """把本地白底图转成 data URL（≤10MB、长边 ≤2048 以符合接口输入限制）。"""
    im = Image.open(path).convert("RGB")
    im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + b64


def _post(payload, timeout=180):
    url = os.getenv("ARK_BASE_URL", DEFAULT_BASE_URL).rstrip("/") + "/images/generations"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key(),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_image(item):
    """从响应项里取图：优先 b64_json，其次下载 url（链接仅保留 24 小时）。"""
    if item.get("b64_json"):
        return Image.open(io.BytesIO(base64.b64decode(item["b64_json"]))).convert("RGB")
    url = item.get("url")
    if url:
        with urllib.request.urlopen(url, timeout=60) as resp:
            return Image.open(io.BytesIO(resp.read())).convert("RGB")
    return None


def generate_scene(white_image_path, headline, sub, size=None):
    """图生图：保留参考图产品外观，生成真实感使用场景图（不含文字）。

    成功返回 PIL.Image，未配置 Key 或调用失败返回 None（由调用方回退本地合成）。
    """
    if not enabled():
        return None
    prompt = (
        "Professional Amazon e-commerce lifestyle product photography. "
        "Keep the exact product from the reference image in the center: identical shape, color, "
        "material, proportions and brand details, no redesign, no extra accessories attached. "
        f"Scene concept: {headline} — {sub}. "
        "Natural soft daylight, clean realistic home setting, subtle natural shadow, sharp focus, "
        "high-end catalog quality, square 1:1 composition. "
        "NO text, NO letters, NO logos added, NO watermark, NO price tags."
    )
    payload = {
        "model": os.getenv("ARK_IMAGE_MODEL", DEFAULT_MODEL),
        "prompt": prompt,
        "size": size or os.getenv("JIMENG_SIZE", DEFAULT_SIZE),
        "output_format": "jpeg",
        "response_format": "b64_json",
        "watermark": False,
        "image": _data_url(white_image_path),
    }
    try:
        data = _post(payload)
        items = data.get("data") or []
        if not items:
            return None
        return _fetch_image(items[0])
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as e:
        print(f"   ⚠ 即梦生图失败（{e}），本张回退本地合成")
        return None
