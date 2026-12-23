# -*- coding: utf-8 -*-
"""素材生成流（文案侧）：输入一个 SKU，输出可上架的多语言标题 + 五点描述 + 场景图文案。

默认走内置多语言模板引擎（离线可用、质量稳定）；
若配置了 LLM_API_KEY，会对英文五点做一次 AI 润色（失败自动回退）。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import categories
import config

LANGS = ["en", "de", "fr", "es", "ja", "zh"]
LANG_LABEL = {"en": "English", "de": "Deutsch", "fr": "Français",
              "es": "Español", "ja": "日本語", "zh": "中文"}


def _segment_keys():
    """细分英文名 → 内部 key，直接读类目配置，新增类目无需改这里。"""
    return {s["en"]: s["key"] for s in categories.get(config.ACTIVE)["segments"]}

SEG_I18N = {
    "dog_bed": {"en": "Dog Bed", "de": "Hundebett", "fr": "Lit pour chien",
                "es": "Cama para perros", "ja": "犬用ベッド", "zh": "狗窝"},
    "brush": {"en": "Pet Grooming Brush", "de": "Tierpflegebürste", "fr": "Brosse de toilettage",
              "es": "Cepillo para mascotas", "ja": "ペット用ブラシ", "zh": "宠物梳毛刷"},
    "bowl": {"en": "Slow Feeder Bowl", "de": "Anti-Schling-Napf", "fr": "Gamelle anti-glouton",
             "es": "Comedero antiansiedad", "ja": "早食い防止ボウル", "zh": "慢食盆"},
    "litter_mat": {"en": "Cat Litter Mat", "de": "Katzenstreu-Matte", "fr": "Tapis pour litière",
                   "es": "Alfombrilla para arena", "ja": "猫砂マット", "zh": "猫砂垫"},
    "fountain": {"en": "Pet Water Fountain", "de": "Trinkbrunnen", "fr": "Fontaine à eau",
                 "es": "Fuente de agua", "ja": "給水器", "zh": "自动饮水机"},
    "leash": {"en": "Dog Leash", "de": "Hundeleine", "fr": "Laisse pour chien",
              "es": "Correa para perro", "ja": "犬用リード", "zh": "牵引绳"},
    "carrier": {"en": "Pet Carrier Backpack", "de": "Tiertransport-Rucksack", "fr": "Sac de transport",
                "es": "Mochila transportadora", "ja": "ペットキャリーバッグ", "zh": "宠物背包"},
    "chew_toy": {"en": "Chew Toy", "de": "Kauspielzeug", "fr": "Jouet à mâcher",
                 "es": "Juguete mordedor", "ja": "噛み噛みおもちゃ", "zh": "磨牙玩具"},
    # ---- 厨房小工具 ----
    "veg_chopper": {"en": "Vegetable Chopper", "de": "Gemüseschneider", "fr": "Coupe-légumes",
                    "es": "Cortador de verduras", "ja": "野菜カッター", "zh": "多功能切菜器"},
    "baking_mat": {"en": "Silicone Baking Mat", "de": "Silikon-Backmatte", "fr": "Tapis de cuisson en silicone",
                   "es": "Tapete de silicona para hornear", "ja": "シリコン製ベーキングマット", "zh": "硅胶烘焙垫"},
    "knife_sharpener": {"en": "Knife Sharpener", "de": "Messerschärfer", "fr": "Aiguiseur de couteaux",
                        "es": "Afilador de cuchillos", "ja": "包丁研ぎ器", "zh": "磨刀器"},
    "spice_grinder": {"en": "Spice Grinder", "de": "Gewürzmühle", "fr": "Moulin à épices",
                      "es": "Molinillo de especias", "ja": "スパイスグラインダー", "zh": "香料研磨器"},
    "measuring_set": {"en": "Measuring Cup Set", "de": "Messbecher-Set", "fr": "Jeu de tasses à mesurer",
                      "es": "Set de tazas medidoras", "ja": "計量カップセット", "zh": "量杯量勺套装"},
    "oil_sprayer": {"en": "Oil Sprayer", "de": "Ölsprüher", "fr": "Vaporisateur d'huile",
                    "es": "Rociador de aceite", "ja": "オイルスプレー", "zh": "喷油壶"},
    "garlic_press": {"en": "Garlic Press", "de": "Knoblauchpresse", "fr": "Presse-ail",
                     "es": "Prensa de ajos", "ja": "ニンニククラッシャー", "zh": "蒜泥压"},
}

MATERIAL_I18N = {
    "memory foam": {"de": "Memory-Schaum", "fr": "mousse à mémoire de forme", "es": "espuma viscoelástica", "ja": "低反発フォーム", "zh": "记忆棉"},
    "oxford fabric": {"de": "Oxford-Gewebe", "fr": "tissu Oxford", "es": "tejido Oxford", "ja": "オックスフォード生地", "zh": "牛津布"},
    "plush fleece": {"de": "Plüsch-Fleece", "fr": "polaire pelucheuse", "es": "polar suave", "ja": "プラッシュフリース", "zh": "毛绒抓绒"},
    "waterproof canvas": {"de": "wasserdichtes Canvas", "fr": "toile imperméable", "es": "lona impermeable", "ja": "防水キャンバス", "zh": "防水帆布"},
    "ABS plastic": {"de": "ABS-Kunststoff", "fr": "plastique ABS", "es": "plástico ABS", "ja": "ABS樹脂", "zh": "ABS 塑料"},
    "stainless steel": {"de": "Edelstahl", "fr": "acier inoxydable", "es": "acero inoxidable", "ja": "ステンレス", "zh": "不锈钢"},
    "stainless steel pins": {"de": "Edelstahlnadeln", "fr": "picots en inox", "es": "púas de acero inoxidable", "ja": "ステンレスピン", "zh": "不锈钢针"},
    "silicone": {"de": "Silikon", "fr": "silicone", "es": "silicona", "ja": "シリコン", "zh": "硅胶"},
    "food-grade PP": {"de": "lebensmittelechtes PP", "fr": "PP alimentaire", "es": "PP grado alimenticio", "ja": "食品グレードPP", "zh": "食品级 PP"},
    "ceramic": {"de": "Keramik", "fr": "céramique", "es": "cerámica", "ja": "陶器", "zh": "陶瓷"},
    "EVA foam": {"de": "EVA-Schaum", "fr": "mousse EVA", "es": "espuma EVA", "ja": "EVAフォーム", "zh": "EVA 泡沫"},
    "waterproof PVC": {"de": "wasserdichtes PVC", "fr": "PVC imperméable", "es": "PVC impermeable", "ja": "防水PVC", "zh": "防水 PVC"},
    "honeycomb mesh": {"de": "Wabengitter", "fr": "maille nid d'abeille", "es": "malla de panal", "ja": "ハニカムメッシュ", "zh": "蜂窝网面"},
    "BPA-free plastic": {"de": "BPA-freier Kunststoff", "fr": "plastique sans BPA", "es": "plástico sin BPA", "ja": "BPAフリー樹脂", "zh": "不含 BPA 塑料"},
    "nylon webbing": {"de": "Nylongewebe", "fr": "sangle en nylon", "es": "cinta de nailon", "ja": "ナイロンウェビング", "zh": "尼龙织带"},
    "genuine leather": {"de": "echtes Leder", "fr": "cuir véritable", "es": "cuero genuino", "ja": "本革", "zh": "真皮"},
    "braided rope": {"de": "geflochtenes Seil", "fr": "corde tressée", "es": "cuerda trenzada", "ja": "編みロープ", "zh": "编织绳"},
    "mesh + EVA": {"de": "Mesh + EVA", "fr": "mesh + EVA", "es": "malla + EVA", "ja": "メッシュ＋EVA", "zh": "网布 + EVA"},
    "nylon": {"de": "Nylon", "fr": "nylon", "es": "nailon", "ja": "ナイロン", "zh": "尼龙"},
    "natural rubber": {"de": "Naturkautschuk", "fr": "caoutchouc naturel", "es": "caucho natural", "ja": "天然ゴム", "zh": "天然橡胶"},
    "TPR": {"de": "TPR", "fr": "TPR", "es": "TPR", "ja": "TPR", "zh": "TPR"},
    "cotton rope": {"de": "Baumwollseil", "fr": "corde en coton", "es": "cuerda de algodón", "ja": "コットンロープ", "zh": "棉绳"},
    # ---- 厨房小工具材质 ----
    "stainless steel blade": {"de": "Edelstahlklinge", "fr": "lame en inox", "es": "cuchilla de acero inoxidable", "ja": "ステンレス刃", "zh": "不锈钢刀片"},
    "food-grade silicone": {"de": "lebensmittelechtes Silikon", "fr": "silicone alimentaire", "es": "silicona grado alimenticio", "ja": "食品グレードシリコン", "zh": "食品级硅胶"},
    "fiberglass core": {"de": "Glasfaserkern", "fr": "âme en fibre de verre", "es": "núcleo de fibra de vidrio", "ja": "ガラス繊維コア", "zh": "玻璃纤维芯"},
    "tungsten carbide": {"de": "Wolframcarbid", "fr": "carbure de tungstène", "es": "carburo de tungsteno", "ja": "タングステンカーバイド", "zh": "钨钢"},
    "diamond steel": {"de": "Diamantstahl", "fr": "acier diamanté", "es": "acero de diamante", "ja": "ダイヤモンド鋼", "zh": "金刚石钢"},
    "ceramic burr": {"de": "Keramikmahlwerk", "fr": "meule céramique", "es": "muela de cerámica", "ja": "セラミック刃", "zh": "陶瓷磨芯"},
    "glass": {"de": "Glas", "fr": "verre", "es": "vidrio", "ja": "ガラス", "zh": "玻璃"},
    "zinc alloy": {"de": "Zinklegierung", "fr": "alliage de zinc", "es": "aleación de zinc", "ja": "亜鉛合金", "zh": "锌合金"},
}

PETS_I18N = {"en": "Dogs & Cats", "de": "Hunde & Katzen", "fr": "Chiens et chats",
             "es": "Perros y gatos", "ja": "犬と猫", "zh": "猫狗通用"}

# 个别细分的目标宠物不同，标题/五点里用更准确的说法
SEG_PETS = {
    "litter_mat": {"en": "Cats", "de": "Katzen", "fr": "Chats", "es": "Gatos", "ja": "猫", "zh": "猫咪"},
    "dog_bed": {"en": "Dogs", "de": "Hunde", "fr": "Chiens", "es": "Perros", "ja": "犬", "zh": "狗狗"},
    "leash": {"en": "Dogs", "de": "Hunde", "fr": "Chiens", "es": "Perros", "ja": "犬", "zh": "狗狗"},
    "carrier": {"en": "Small Pets", "de": "Kleintiere", "fr": "Petits animaux", "es": "Mascotas pequeñas", "ja": "小型ペット", "zh": "小型宠物"},
}

# 标题 "for {audience}" 的受众表述：按类目给，厨房类目不写宠物
AUDIENCE_I18N = {
    "pet_supplies": PETS_I18N,
    "kitchen": {"en": "the Kitchen", "de": "die Küche", "fr": "la Cuisine",
                "es": "la Cocina", "ja": "キッチン", "zh": "厨房专用"},
}

# 尺寸表述：容量 / 长度 / 尺寸，避免出现「3.0L 适合狗狗」这类错配
SIZE_WORD_I18N = {
    "size": {"en": "size", "de": "Größe", "fr": "taille", "es": "tamaño", "ja": "サイズ", "zh": "尺寸"},
    "capacity": {"en": "capacity", "de": "Fassungsvermögen", "fr": "capacité", "es": "capacidad", "ja": "容量", "zh": "容量"},
    "length": {"en": "length", "de": "Länge", "fr": "longueur", "es": "longitud", "ja": "長さ", "zh": "长度"},
}
SEG_SIZE_WORD = {
    "fountain": "capacity", "bowl": "capacity", "leash": "length",
    "oil_sprayer": "capacity", "spice_grinder": "capacity",
}


def _size_desc(seg_key, size, lang, size_word):
    """尺寸短语：容量/长度/尺寸，套装类按「件数」表述。"""
    if seg_key == "measuring_set":
        n = size.split("-")[0]
        return {"en": f"{size} Set", "de": f"{size} Set", "fr": f"Set de {n} pièces",
                "es": f"Set de {n} piezas", "ja": f"{n}点セット", "zh": f"{n}件套"}[lang]
    return f"{size} {size_word[lang]}"

BENEFIT_I18N = {
    "clean": {"en": "Easy to Clean", "de": "Leicht zu reinigen", "fr": "Facile à nettoyer",
              "es": "Fácil de limpiar", "ja": "お手入れ簡単", "zh": "易清洁"},
    "size": {"en": "True-to-Size Fit", "de": "Passgenaue Größe", "fr": "Taille fidèle",
             "es": "Talla real", "ja": "サイズ通りのフィット", "zh": "尺寸精准"},
    "build": {"en": "Built to Last", "de": "Robust verarbeitet", "fr": "Conçu pour durer",
              "es": "Construcción resistente", "ja": "耐久設計", "zh": "耐用结构"},
    "pack": {"en": "Ready to Use", "de": "Sofort einsatzbereit", "fr": "Prêt à l'emploi",
             "es": "Listo para usar", "ja": "すぐに使える", "zh": "开箱即用"},
}

PAIN_TO_THEME = {
    "size_too_small": "size", "color_mismatch": "size",
    "sheds_fur": "clean", "odor": "clean", "hard_to_clean": "clean",
    "leaking": "build", "fragile_parts": "build", "jams_food": "build", "noisy": "build",
    "battery": "build", "too_heavy": "build", "strap_breaks": "build",
    "zipper_stuck": "build", "straps_uncomfortable": "build",
    "packaging_damaged": "pack", "unclear_manual": "pack",
}

TITLE_TPL = {
    "en": "{brand} {seg} for {pets} – {benefit}, {material}, {size}",
    "de": "{brand} {seg} für {pets} – {benefit}, {material}, {size}",
    "fr": "{brand} {seg} pour {pets} – {benefit}, {material}, {size}",
    "es": "{brand} {seg} para {pets} – {benefit}, {material}, {size}",
    "ja": "{brand} {seg}（{pets}用）– {benefit}、{material}、{size}",
    "zh": "{brand} {seg} {pets} – {benefit}，{material}，{size}",
}

BULLETS_TPL = {
    "en": [
        "BUILT FOR DAILY USE – {material} construction handles daily wear and repeated cleaning, and still looks right after months.",
        "MEASURED, NOT GUESSED – {size_desc}; check the spec chart in image 3 and it fits right the first time.",
        "EASY TO CLEAN – wipe or rinse in seconds; no lingering smell and no dirt trapped in the corners.",
        "FITS YOUR ROUTINE – living room, crate, car or on the go; easy to move and easy to store.",
        "12-MONTH WARRANTY – if anything is off, message us and we will replace it within 24 hours.",
    ],
    "de": [
        "ROBUST IM ALLTAG – {material} hält täglicher Nutzung und häufigem Reinigen stand und sieht auch nach Monaten gut aus.",
        "RICHTIG GEMESSEN – {size_desc}; prüfen Sie die Maßtabelle in Bild 3, damit es beim ersten Mal passt.",
        "LEICHT ZU REINIGEN – in Sekunden abwischen oder abspülen; keine bleibenden Gerüche, kein Schmutz in den Ecken.",
        "PASST IN JEDEN ALLTAG – Wohnzimmer, Box, Auto oder unterwegs; leicht zu bewegen, leicht zu verstauen.",
        "12 MONATE GARANTIE – bei Problemen einfach schreiben, wir tauschen innerhalb von 24 Stunden aus.",
    ],
    "fr": [
        "PENSÉ POUR L'USAGE QUOTIDIEN – la fabrication en {material} résiste à l'usure quotidienne et aux nettoyages répétés, et reste impeccable après des mois.",
        "MESURÉ, PAS DEVINÉ – {size_desc} ; consultez le tableau des specs en image 3 pour que ce soit bon du premier coup.",
        "FACILE À NETTOYER – un coup d'éponge ou un rinçage suffit ; aucune odeur persistante, aucune saleté dans les recoins.",
        "S'ADAPTE À VOTRE QUOTIDIEN – salon, caisse, voiture ou déplacement ; facile à déplacer et à ranger.",
        "GARANTIE 12 MOIS – le moindre souci ? Écrivez-nous, nous remplaçons sous 24 heures.",
    ],
    "es": [
        "HECHO PARA EL USO DIARIO – fabricado en {material}, resiste el desgaste diario y las limpiezas repetidas, y sigue viéndose bien tras meses.",
        "MEDIDO, NO ADIVINADO – {size_desc}; consulta la tabla de la imagen 3 para acertar a la primera.",
        "FÁCIL DE LIMPIAR – se limpia o se enjuaga en segundos; sin olores persistentes ni suciedad en las esquinas.",
        "ENCAJA EN TU RUTINA – salón, transportín, coche o de viaje; fácil de mover y de guardar.",
        "GARANTÍA DE 12 MESES – si algo no encaja, escríbenos y lo sustituimos en 24 horas.",
    ],
    "ja": [
        "毎日の使用に耐える設計 – {material}製で、日々の使用と繰り返しのお手入れに強く、数か月使っても美しさを保ちます。",
        "測って選べる – {size_desc}。3枚目の仕様表でご確認ください。",
        "お手入れ簡単 – さっと拭くか洗い流すだけ。ニオイが残らず、隅に汚れが溜まりません。",
        "暮らしになじむ – リビング、ケージ、車内、外出先に。移動も収納も簡単です。",
        "12か月保証 – 不具合があればご連絡ください。24時間以内に交換いたします。",
    ],
    "zh": [
        "耐用结构 – {material}材质经得起日常磨损与反复清洁，用几个月依然体面。",
        "数据说话 – {size_desc}，下单前对照第 3 张图的规格表，一次买对。",
        "易清洁 – 一擦一冲即可，不残留异味，边角不积污。",
        "融入日常 – 客厅、笼内、车内或出行都能用，好挪好收。",
        "12 个月质保 – 有任何问题联系我们，24 小时内安排换新。",
    ],
}

SCENES = {
    "clean": ("EASY TO CLEAN", "Rinse in seconds · No lingering odor"),
    "size": ("TRUE-TO-SIZE FIT", "Measured against the spec chart"),
    "build": ("BUILT TO LAST", "Tested for daily use"),
    "pack": ("READY TO USE", "Out of the box, in seconds"),
}

# 第 4 条五点（使用场景）按类目换：宠物是客厅/笼内/车内，厨房是台面/收纳
BULLET_ROUTINE = {
    "kitchen": {
        "en": "FITS SMALL KITCHENS – compact footprint that stacks or hangs away; prep, cook and clean up without taking over the counter.",
        "de": "PASST IN JEDE KÜCHE – kompakte Bauform, lässt sich stapeln oder aufhängen; vorbereiten, kochen und aufräumen ohne Platzverlust.",
        "fr": "PENSÉ POUR LES PETITES CUISINES – encombrement réduit, se range empilé ou suspendu ; préparer, cuisiner et nettoyer sans encombrer le plan de travail.",
        "es": "IDEAL PARA COCINAS PEQUEÑAS – ocupa poco y se apila o se cuelga; prepara, cocina y limpia sin llenar la encimera.",
        "ja": "狭いキッチンにも – 省スペース設計で、重ねても吊るしても収納できます。調理から片付けまで場所を取りません。",
        "zh": "小厨房友好 – 占地小，可叠放或悬挂收纳，备菜、烹饪、收拾都不占台面。",
    },
}


def _size_cm(size_label: str) -> str:
    m = re.search(r"(\d+(?:\.\d+)?)\s*in", size_label)
    if not m:
        return size_label
    inch = float(m.group(1))
    return f"{size_label} / {inch * 2.54:.0f}cm"


def _material_i18n(material: str, lang: str) -> str:
    base = MATERIAL_I18N.get(material, {})
    return base.get(lang, material)


def _llm_polish(lines, target_lang="en"):
    """可选：调用兼容 OpenAI 的接口润色五点。失败返回 None。"""
    if not config.LLM_API_KEY:
        return None
    try:
        import requests

        prompt = (
            "You are an Amazon listing copywriter. Rewrite the following five bullet points "
            f"in {target_lang}. Keep the ALL-CAPS lead-in, keep all facts, max 200 characters each, "
            "return exactly five lines separated by newline, no numbering.\n\n" + "\n".join(lines)
        )
        resp = requests.post(
            config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"},
            json={"model": config.LLM_MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0.4},
            timeout=40,
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        out = [l.strip("-• ").strip() for l in text.splitlines() if l.strip()]
        return out[:5] if len(out) >= 5 else None
    except Exception as e:
        print(f"   [listing] LLM 润色失败，回退模板：{e}")
        return None


def _seg_label(seg_key, seg_en="", seg_cn=""):
    """细分名多语言：优先查表，查不到就用配置里的英文/中文兜底，避免串到别的产品。"""
    base = SEG_I18N.get(seg_key)
    if base:
        return base
    fb = {lang: seg_en for lang in LANGS}
    fb["zh"] = seg_cn or seg_en
    return fb


def _audience(seg_key, lang):
    """标题里的受众：宠物类目按细分换宠物，厨房类目固定厨房。"""
    if config.ACTIVE == "pet_supplies":
        return SEG_PETS.get(seg_key, PETS_I18N)[lang]
    return AUDIENCE_I18N.get(config.ACTIVE, PETS_I18N)[lang]


def build_listing(product: dict, top_pain: dict = None) -> dict:
    """product: products.csv 的一行；top_pain: 该细分的首要痛点（可选）。"""
    seg_key = _segment_keys().get(product["segment"], "")
    seg = _seg_label(seg_key, product["segment"], product.get("segment_cn", ""))
    material = product["material"]
    size = _size_cm(product["size_label"])
    tag = (top_pain or {}).get("tag", "")
    theme = categories.pain_meta(config.ACTIVE, tag).get("theme") or PAIN_TO_THEME.get(tag, "clean")

    titles, bullets = {}, {}
    size_word = SIZE_WORD_I18N[SEG_SIZE_WORD.get(seg_key, "size")]
    for lang in LANGS:
        titles[lang] = TITLE_TPL[lang].format(
            brand=product["brand"], seg=seg[lang], pets=_audience(seg_key, lang),
            benefit=BENEFIT_I18N[theme][lang], material=_material_i18n(material, lang), size=size,
        )
        size_desc = _size_desc(seg_key, size, lang, size_word)
        bullets[lang] = [
            t.format(material=_material_i18n(material, lang), size=size, size_desc=size_desc)
            for t in BULLETS_TPL[lang]
        ]
        routine = BULLET_ROUTINE.get(config.ACTIVE, {}).get(lang)
        if routine:
            bullets[lang][3] = routine

    # 可选 AI 润色（仅英文）
    polished = _llm_polish(bullets["en"])
    if polished:
        bullets["en"] = polished

    # 三张场景图：耐用卖点 → 痛点对应卖点 → 质保；痛点主题与耐用重复时换「尺寸/规格」
    theme2 = theme if theme != "build" else "size"
    scenes = [
        SCENES["build"],
        SCENES[theme2],
        ("12-MONTH WARRANTY", "Support that answers within 24 hours"),
    ]

    return {
        "sku": product["sku"],
        "asin": product["asin"],
        "segment": product["segment"],
        "segment_key": seg_key,
        "material": material,
        "size": size,
        "theme": theme,
        "titles": titles,
        "bullets": bullets,
        "scenes": scenes,
        "pain_focus": {
            "tag": (top_pain or {}).get("tag", ""),
            "label": (top_pain or {}).get("label", ""),
            "action": (top_pain or {}).get("improvement", ""),
        },
    }


if __name__ == "__main__":
    import pandas as pd

    from analyze import analyze

    _cat = sys.argv[1] if len(sys.argv) > 1 else None
    res = analyze(_cat)
    df = res["products"]
    row = df.sort_values("reviews", ascending=False).iloc[0].to_dict()
    # 取该细分自己的首要痛点，不要用类目全局第一
    seg_neg = res["reviews"][(res["reviews"]["segment"] == row["segment"]) & (res["reviews"]["polarity"] == "neg")]
    pain = None
    if len(seg_neg):
        top_tag = seg_neg["pain_tag"].value_counts().index[0]
        pain = next((p for p in res["pains"] if p["tag"] == top_tag), res["pains"][0])
    L = build_listing(row, pain)
    print("SKU:", L["sku"], "|", row["title"])
    for lang in LANGS:
        print(f"\n[{LANG_LABEL[lang]}] {L['titles'][lang]}")
        if lang in ("en", "de", "ja"):
            for b in L["bullets"][lang]:
                print("  -", b)
    print("\n场景图文案：", L["scenes"])
    print("痛点对策：", L["pain_focus"])