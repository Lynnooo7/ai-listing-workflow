# -*- coding: utf-8 -*-
"""生成可离线打开、可投屏演示的选品分析看板（单文件 HTML，无外部依赖）。"""
import datetime
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import config

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#f4f6f9;color:#1f2a37;font-family:"Microsoft YaHei","PingFang SC",system-ui,-apple-system,"Segoe UI",sans-serif;
     -webkit-font-smoothing:antialiased;padding:28px 32px 48px}
.wrap{max-width:1180px;margin:0 auto}
.top{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:6px}
.eyebrow{font-size:12px;letter-spacing:.14em;color:#7b8794;font-weight:700}
h1{font-size:26px;letter-spacing:-.3px;margin-top:6px}
h1 span{color:#1a5c8a}
.meta{font-size:12px;color:#7b8794;text-align:right;line-height:1.8}
.meta b{color:#1f2a37}
.rule{height:3px;background:linear-gradient(90deg,#1a5c8a,#3d8fbf 40%,transparent);margin:14px 0 22px;border-radius:2px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px}
.kpi{background:#fff;border:1px solid #e3e8ef;border-radius:12px;padding:16px 18px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.kpi .k{font-size:12px;color:#7b8794;margin-bottom:8px}
.kpi .v{font-size:27px;font-weight:700;letter-spacing:-.5px}
.kpi .v small{font-size:13px;font-weight:500;color:#7b8794;margin-left:4px}
.kpi .s{font-size:12px;color:#5b6673;margin-top:6px}
.tag{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;font-weight:700}
.tag.warn{background:#fdecec;color:#c0392b}
.tag.mid{background:#fff4e5;color:#b26a00}
.tag.ok{background:#e7f6ee;color:#1d7a50}
.card{background:#fff;border:1px solid #e3e8ef;border-radius:12px;padding:20px 22px;box-shadow:0 1px 2px rgba(16,24,40,.04);margin-bottom:18px}
.card h2{font-size:15px;margin-bottom:4px}
.card .hint{font-size:12px;color:#8a94a1;margin-bottom:14px}
.concl{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.concl div{background:#f8fafc;border-left:3px solid #1a5c8a;border-radius:6px;padding:12px 14px;font-size:13px;line-height:1.7}
.two{display:grid;grid-template-columns:1.05fr .95fr;gap:18px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;font-weight:700;color:#5b6673;font-size:11.5px;padding:8px 8px;border-bottom:2px solid #e3e8ef;white-space:nowrap}
td{padding:9px 8px;border-bottom:1px solid #eef1f5}
tr:hover td{background:#f8fafc}
.num{text-align:right;font-variant-numeric:tabular-nums}
.bar{height:7px;border-radius:4px;background:#eef1f5;overflow:hidden;min-width:60px}
.bar i{display:block;height:100%;border-radius:4px;background:#1a5c8a}
.pl{display:flex;align-items:center;gap:10px}
.pl .n{flex:1;font-size:12.5px;white-space:nowrap}
.pl .w{width:44%;height:9px;background:#eef1f5;border-radius:5px;overflow:hidden}
.pl .w i{display:block;height:100%;background:linear-gradient(90deg,#e8833a,#d9534f);border-radius:5px}
.pl .p{width:44px;text-align:right;font-size:12px;color:#5b6673;font-variant-numeric:tabular-nums}
.painrow{display:grid;grid-template-columns:168px 210px 104px 1fr;align-items:center;gap:14px;
         padding:9px 0;border-bottom:1px dashed #eef1f5}
.painrow:last-child{border-bottom:none}
.painrow .lab{font-size:12.5px;font-weight:600;line-height:1.4}
.painrow .w{height:9px;background:#eef1f5;border-radius:5px;overflow:hidden}
.painrow .w i{display:block;height:100%;border-radius:5px;background:linear-gradient(90deg,#e8833a,#d9534f)}
.painrow .cnt{text-align:right;font-size:11.5px;color:#8a94a1;font-variant-numeric:tabular-nums;white-space:nowrap}
.painrow .adv{font-size:12px;color:#5b6673;line-height:1.55}
.foot{margin-top:8px;font-size:11.5px;color:#8a94a1;line-height:1.8}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:11.5px;color:#5b6673;margin-top:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
@media (max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}.concl{grid-template-columns:1fr}}
"""

PALETTE = ["#1a5c8a", "#2f9e6e", "#e8833a", "#8e6bbf", "#c0392b", "#3d8fbf", "#b26a00", "#5b6673"]


def esc(s):
    return html.escape(str(s))


def _nice_axis(vmax, ticks=4):
    """坐标轴上限取整到 1/2/2.5/5×10^n 的刻度，返回 (axis_max, step)。"""
    import math

    raw = max(1.0, vmax / ticks)
    mag = 10 ** math.floor(math.log10(raw))
    step = mag * 10
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            step = m * mag
            break
    return step * ticks, step


def _svg_price_bands(bands):
    W, H = 780, 300
    pl, pr, pt, pb = 56, 16, 26, 62
    iw, ih = W - pl - pr, H - pt - pb
    maxv, step = _nice_axis(max(b["est_sales"] for b in bands) * 1.12, 4)
    slot = iw / len(bands)
    bw = slot * 0.46

    def y(v):
        return pt + ih - (v / maxv) * ih

    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="价格带预估月销">']
    for i in range(5):
        gv = step * i
        gy = y(gv)
        parts.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{W-pr}" y2="{gy:.1f}" stroke="#eef1f5" stroke-width="1"/>')
        parts.append(f'<text x="{pl-10}" y="{gy+4:.1f}" font-size="10.5" fill="#9aa4b1" text-anchor="end">{int(gv):,}</text>')
    for i, b in enumerate(bands):
        cx = pl + slot * i + slot / 2
        bx = cx - bw / 2
        by = y(b["est_sales"])
        color = "#1a5c8a" if i % 2 == 0 else "#3d8fbf"
        parts.append(
            f'<g><title>{esc(b["label"])}：预估月销 {b["est_sales"]:,} 件 · {b["sku"]} 个 SKU · 竞争 {b["competition"]}/100</title>'
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{pt+ih-by:.1f}" rx="4" fill="{color}"/>'
            f'<text x="{cx:.1f}" y="{by-8:.1f}" font-size="11.5" font-weight="700" fill="#1f2a37" text-anchor="middle">{b["est_sales"]:,}</text>'
            f'<text x="{cx:.1f}" y="{pt+ih+18}" font-size="11.5" fill="#1f2a37" text-anchor="middle">{esc(b["label"])}</text>'
            f'<text x="{cx:.1f}" y="{pt+ih+34}" font-size="10.5" fill="#8a94a1" text-anchor="middle">{b["sku"]} SKU</text>'
            f'<text x="{cx:.1f}" y="{pt+ih+49}" font-size="10.5" fill="#8a94a1" text-anchor="middle">竞争 {b["competition"]}</text></g>'
        )
    parts.append(f'<line x1="{pl}" y1="{pt+ih}" x2="{W-pr}" y2="{pt+ih}" stroke="#d5dbe3" stroke-width="1"/>')
    parts.append("</svg>")
    return "".join(parts)


def _svg_segment_bubble(segments):
    W, H = 780, 330
    pl, pr, pt, pb = 60, 30, 20, 56
    iw, ih = W - pl - pr, H - pt - pb
    comps = [s["competition"] for s in segments]
    xmin, xmax = max(0, min(comps) - 14), max(comps) + 14
    maxs, mstep = _nice_axis(max(s["est_sales"] for s in segments) * 1.18, 4)

    def X(v):
        return pl + (v - xmin) / (xmax - xmin) * iw

    def Y(v):
        return pt + ih - (v / maxs) * ih

    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="细分机会气泡图">']
    for i in range(5):
        gv = mstep * i
        parts.append(f'<line x1="{pl}" y1="{Y(gv):.1f}" x2="{W-pr}" y2="{Y(gv):.1f}" stroke="#eef1f5"/>')
        parts.append(f'<text x="{pl-8}" y="{Y(gv)+4:.1f}" font-size="10.5" fill="#9aa4b1" text-anchor="end">{int(gv):,}</text>')
    parts.append(f'<line x1="{pl}" y1="{pt+ih}" x2="{W-pr}" y2="{pt+ih}" stroke="#d5dbe3"/>')
    parts.append(f'<text x="{pl+iw/2}" y="{H-16}" font-size="11" fill="#8a94a1" text-anchor="middle">竞争强度（越右越卷）→</text>')
    parts.append(f'<text x="16" y="{pt+ih/2}" font-size="11" fill="#8a94a1" text-anchor="middle" transform="rotate(-90 16 {pt+ih/2})">预估月销（件）</text>')

    ranked = sorted(segments, key=lambda s: -s["opportunity"])
    pts = []
    for i, s in enumerate(ranked):
        cx, cy = X(s["competition"]), Y(s["est_sales"])
        r = 10 + min(10, s["sku"] * 1.25)
        pts.append((i, s, cx, cy, r, PALETTE[i % len(PALETTE)]))

    for i, s, cx, cy, r, color in pts:
        op = s["opportunity"]
        parts.append(
            f'<g><title>{esc(s["segment_cn"])}：机会分 {op}/100 · 竞争 {s["competition"]} · 预估月销 {s["est_sales"]:,}</title>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{color}" fill-opacity=".26" stroke="{color}" stroke-width="1.6"/>'
            f'<text x="{cx:.1f}" y="{cy+4:.1f}" font-size="10.5" font-weight="700" fill="{color}" text-anchor="middle">{op:.0f}</text></g>'
        )

    # 标签避让：依次尝试 下 / 上 / 右 / 左，避开已有标签与其它气泡
    placed = []
    for i, s, cx, cy, r, color in sorted(pts, key=lambda t: t[2]):
        label = s["segment_cn"].split(" /")[0].replace("宠物", "")
        w = len(label) * 11.5 + 6
        hgt = 15
        cands = [(0, r + 14, "middle"), (0, -r - 8, "middle"),
                 (r + 8, 5, "start"), (-r - 8, 5, "end"),
                 (r * 0.75, -r * 0.75 - 4, "start"), (-r * 0.75, -r * 0.75 - 4, "end")]
        pick = None
        for dx, dy, anc in cands:
            x0 = cx + dx - (w / 2 if anc == "middle" else (0 if anc == "start" else w))
            y0 = cy + dy - hgt / 2 - 4
            box = (x0, y0, x0 + w, y0 + hgt)
            if box[0] < pl - 6 or box[2] > W - 8 or box[1] < 6 or box[3] > pt + ih + 6:
                continue
            clash = any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed)
            if not clash:
                for _, _, cx2, cy2, r2, _c in pts:
                    if not (box[2] < cx2 - r2 or box[0] > cx2 + r2 or box[3] < cy2 - r2 or box[1] > cy2 + r2):
                        clash = True
                        break
            if not clash:
                pick = (x0, y0, anc)
                break
        if pick is None:
            dx, dy, anc = 0, r + 14, "middle"
            pick = (cx - w / 2, cy + dy - hgt / 2 - 4, anc)
        x0, y0, anc = pick
        placed.append((x0, y0, x0 + w, y0 + hgt))
        tx = x0 if anc == "start" else (x0 + w / 2 if anc == "middle" else x0 + w)
        parts.append(
            f'<text x="{tx:.1f}" y="{y0+11.5:.1f}" font-size="11" fill="#1f2a37" text-anchor="{anc}">{esc(label)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _band_table(bands):
    rows = []
    for b in bands:
        lvl = "warn" if b["competition"] >= 60 else "mid" if b["competition"] >= 45 else "ok"
        rows.append(
            f"<tr><td><b>{esc(b['label'])}</b></td><td class='num'>{b['sku']}</td>"
            f"<td class='num'>${b['avg_price']}</td><td class='num'>{b['avg_rating']}</td>"
            f"<td class='num'>{b['median_reviews']:,}</td><td class='num'>{b['est_sales']:,}</td>"
            f"<td class='num'>{b['avg_return']}%</td>"
            f"<td><span class='tag {lvl}'>{b['competition']}</span></td></tr>"
        )
    return (
        "<table><thead><tr><th>价格带</th><th class='num'>SKU</th><th class='num'>均价</th>"
        "<th class='num'>平均评分</th><th class='num'>评论中位数</th><th class='num'>预估月销</th>"
        "<th class='num'>退货率</th><th>竞争强度</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table>"
    )


def _seg_table(segments):
    rows = []
    for s in segments:
        op = s["opportunity"]
        lvl = "ok" if op >= 60 else "mid" if op >= 45 else "warn"
        rows.append(
            f"<tr><td><b>{esc(s['segment_cn'])}</b><br><span style='color:#8a94a1;font-size:11px'>{esc(s['segment'])}</span></td>"
            f"<td class='num'>{s['sku']}</td><td class='num'>${s['avg_price']}</td>"
            f"<td class='num'>{s['avg_rating']}</td><td class='num'>{s['avg_sellers']}</td>"
            f"<td class='num'>{s['est_sales']:,}</td><td class='num'>{s['competition']}</td>"
            f"<td><div class='pl'><div class='bar'><i style='width:{min(100, op):.0f}%;background:#1a5c8a'></i></div>"
            f"<span class='tag {lvl}'>{op:.0f}</span></div></td></tr>"
        )
    return (
        "<table><thead><tr><th>细分品类</th><th class='num'>SKU</th><th class='num'>均价</th>"
        "<th class='num'>评分</th><th class='num'>卖家数</th><th class='num'>预估月销</th>"
        "<th class='num'>竞争</th><th style='width:150px'>机会分</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table>"
    )


def _pain_rows(pains, top=8):
    mx = max(p["mentions"] for p in pains) or 1
    out = []
    for p in pains[:top]:
        out.append(
            f"<div class='painrow'><div class='lab'>{esc(p['label'])}</div>"
            f"<div class='w'><i style='width:{p['mentions']/mx*100:.0f}%'></i></div>"
            f"<div class='cnt'>{p['mentions']} 条 · {p['share']}%</div>"
            f"<div class='adv'>→ {esc(p['improvement'])}</div></div>"
        )
    return "".join(out)


def build(result, path=None):
    s = result["summary"]
    bands, segs, pains = result["bands"], result["segments"], result["pains"]
    path = path or os.path.join(config.OUT_DIR, "dashboard.html")

    comp = s["competition"]
    comp_cls = "warn" if comp >= 60 else "mid" if comp >= 40 else "ok"
    top_pain = pains[0]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    h = []
    h.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>")
    h.append(f"<title>{esc(s['category'])} · AI 选品分析看板</title>")
    h.append(f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body><div class='wrap'>")

    # 顶栏
    h.append("<div class='top'><div>")
    h.append("<div class='eyebrow'>AI PRODUCT RESEARCH DASHBOARD</div>")
    h.append(f"<h1><span>{esc(s['category'])}</span> 选品分析看板</h1>")
    h.append("</div><div class='meta'>")
    h.append(f"分析样本：<b>{s['sku_count']} 个 SKU</b> · <b>{s['review_sample']} 条评论</b><br>")
    h.append(f"数据口径：类目 Top 榜单 + 评论样本　|　生成时间 {now}<br>")
    h.append("分析引擎 v1.0 · 全流程自动生成")
    h.append("</div></div><div class='rule'></div>")

    # KPI
    h.append("<div class='kpis'>")
    h.append(f"<div class='kpi'><div class='k'>类目 SKU 样本</div><div class='v'>{s['sku_count']}<small>个</small></div>"
             f"<div class='s'>中位价 ${s['median_price']} · 预估月销 {s['est_sales']:,} 件</div></div>")
    h.append(f"<div class='kpi'><div class='k'>市场竞争强度</div><div class='v'>{comp}<small>/100</small></div>"
             f"<div class='s'><span class='tag {comp_cls}'>{s['competition_level']}</span> 头部集中 + 卖家密度</div></div>")
    h.append(f"<div class='kpi'><div class='k'>平均评分 / 退货率</div><div class='v'>{s['avg_rating']}"
             f"<small>★</small></div><div class='s'>退货率 {s['avg_return']}%（估算）</div></div>")
    h.append(f"<div class='kpi'><div class='k'>首要用户痛点</div><div class='v' style='font-size:20px'>{esc(top_pain['label'])}</div>"
             f"<div class='s'>{top_pain['mentions']} 条提及 · 影响 {top_pain['sku_affected']} 个 SKU</div></div>")
    h.append("</div>")

    # 结论
    h.append("<div class='card'><h2>选品结论</h2><div class='hint'>由价格带、细分机会分与痛点分布自动生成，可直接用于立项讨论</div><div class='concl'>")
    for c in result["conclusions"]:
        h.append(f"<div>{esc(c)}</div>")
    h.append("</div></div>")

    # 图表区
    h.append("<div class='two'>")
    h.append("<div class='card'><h2>价格带需求分布</h2><div class='hint'>柱高 = 该价格带预估月销合计；下方标注 SKU 数与竞争强度</div>")
    h.append(_svg_price_bands(bands))
    h.append("</div>")
    h.append("<div class='card'><h2>细分赛道机会地图</h2><div class='hint'>横轴竞争强度，纵轴需求，气泡大小 = SKU 数，圈内数字 = 机会分</div>")
    h.append(_svg_segment_bubble(segs))
    leg = "".join(
        f"<span><i style='background:{PALETTE[i % len(PALETTE)]}'></i>{esc(x['segment_cn'].split(' /')[0])}</span>"
        for i, x in enumerate(sorted(segs, key=lambda v: -v["opportunity"])[:8])
    )
    h.append(f"<div class='legend'>{leg}</div>")
    h.append("</div></div>")

    # 痛点
    h.append("<div class='card'><h2>用户痛点 TOP 8 与改进对策</h2>"
             "<div class='hint'>基于负面评论样本聚类，右侧为对应可落地的产品/Listing 改进动作</div>")
    h.append(_pain_rows(pains))
    h.append("</div>")

    # 两张表
    h.append("<div class='card'><h2>价格带明细</h2><div class='hint'>预估月销为 BSR 经验模型换算，用于横向比较，非平台官方数据</div>")
    h.append(_band_table(bands))
    h.append("</div>")

    h.append("<div class='card'><h2>细分品类对比</h2><div class='hint'>机会分 = 需求 40% + 低竞争 35% + 痛点可解度 25%，并按退货率扣减</div>")
    h.append(_seg_table(segs))
    h.append("</div>")

    clean_note = result.get("clean_log", {}).get("summary", "")
    h.append("<div class='foot'>数据说明：本看板由本地流水线自动生成，数据集为结构化演示数据（固定随机种子），"
             "字段与真实类目抓取结果一致，替换 data/products.csv 与 data/reviews.csv 即可跑真实数据。<br>"
             f"清洗记录：{clean_note}（详见 Excel「数据清洗」页）。<br>"
             "预估销量、竞争强度为自建评分模型，仅用于选品横向比较。</div>")
    h.append("</div></body></html>")

    html_str = "".join(h)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_str)
    return path


if __name__ == "__main__":
    from analyze import analyze

    r = analyze()
    p = build(r)
    print("[dashboard]", p)