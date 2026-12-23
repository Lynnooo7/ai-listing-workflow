# -*- coding: utf-8 -*-
"""导出 Excel 分析报告（类目概览 / 价格带 / 细分机会 / 痛点 / SKU 明细）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import config

NAVY = "1A5C8A"
LIGHT = "EEF3F8"
GREY = "5B6673"

HEAD_FONT = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
BODY_FONT = Font(name="微软雅黑", size=10)
TITLE_FONT = Font(name="微软雅黑", size=14, bold=True, color="1F2A37")
SUB_FONT = Font(name="微软雅黑", size=9, color=GREY)
THIN = Side(style="thin", color="DDE3EA")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _sheet_title(ws, title, subtitle, ncols):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c = ws.cell(row=1, column=1, value=title)
    c.font = TITLE_FONT
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c = ws.cell(row=2, column=1, value=subtitle)
    c.font = SUB_FONT
    ws.row_dimensions[2].height = 18


def _table(ws, start_row, headers, rows, widths=None, num_cols=()):
    for j, h in enumerate(headers, start=1):
        c = ws.cell(row=start_row, column=j, value=h)
        c.font = HEAD_FONT
        c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = BORDER
    ws.row_dimensions[start_row].height = 22
    for i, row in enumerate(rows, start=start_row + 1):
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.font = BODY_FONT
            c.border = BORDER
            if j in num_cols:
                c.alignment = Alignment(horizontal="right")
        if (i - start_row) % 2 == 0:
            for j in range(1, len(headers) + 1):
                ws.cell(row=i, column=j).fill = PatternFill("solid", fgColor=LIGHT)
    if widths:
        for j, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(j)].width = w


def build(result, path=None):
    s = result["summary"]
    path = path or os.path.join(config.OUT_DIR, "选品分析报告.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)

    wb = Workbook()

    # ---------- 1 类目概览 ----------
    ws = wb.active
    ws.title = "类目概览"
    _sheet_title(ws, f"{s['category']} · 选品分析报告",
                 f"样本 {s['sku_count']} 个 SKU / {s['review_sample']} 条评论 · 由自动化流水线生成", 4)
    metrics = [
        ("类目 SKU 样本数", s["sku_count"], "个"),
        ("评论样本数", s["review_sample"], "条（负面 %d 条）" % s["neg_sample"]),
        ("价格中位数", s["median_price"], "USD"),
        ("预估月销合计", s["est_sales"], "件（BSR 经验模型）"),
        ("平均评分", s["avg_rating"], "★"),
        ("平均退货率", s["avg_return"], "%"),
        ("竞争强度", f"{s['competition']} / 100", f"（{s['competition_level']}）"),
    ]
    r = 4
    for k, v, unit in metrics:
        ws.cell(row=r, column=1, value=k).font = Font(name="微软雅黑", size=10, bold=True)
        c = ws.cell(row=r, column=2, value=v)
        c.font = Font(name="微软雅黑", size=12, bold=True, color=NAVY)
        ws.cell(row=r, column=3, value=unit).font = SUB_FONT
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="选品结论").font = Font(name="微软雅黑", size=11, bold=True, color=NAVY)
    r += 1
    for c in result["conclusions"]:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        cell = ws.cell(row=r, column=1, value="• " + c)
        cell.font = BODY_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 32
        r += 1
    for j, w in enumerate([24, 16, 34, 12, 12, 12], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w

    # ---------- 2 价格带 ----------
    ws2 = wb.create_sheet("价格带")
    _sheet_title(ws2, "价格带分布与竞争情况", "预估月销为 BSR 经验模型换算，仅用于横向比较", 8)
    headers = ["价格带", "SKU 数", "占比 %", "均价 $", "平均评分", "评论中位数", "预估月销", "退货率 %", "竞争强度"]
    rows = [[b["label"], b["sku"], b["share"], b["avg_price"], b["avg_rating"],
             b["median_reviews"], b["est_sales"], b["avg_return"], b["competition"]] for b in result["bands"]]
    _table(ws2, 4, headers, rows, widths=[14, 9, 9, 10, 10, 12, 12, 10, 11], num_cols=(2, 3, 4, 5, 6, 7, 8, 9))

    chart = BarChart()
    chart.title = "各价格带预估月销"
    chart.y_axis.title = "预估月销（件）"
    chart.x_axis.title = "价格带"
    chart.height, chart.width = 8.5, 16
    data = Reference(ws2, min_col=7, min_row=4, max_row=4 + len(rows))
    cats = Reference(ws2, min_col=1, min_row=5, max_row=4 + len(rows))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    ws2.add_chart(chart, "A15")

    # ---------- 3 细分机会 ----------
    ws3 = wb.create_sheet("细分机会")
    _sheet_title(ws3, "细分品类机会对比", "机会分 = 需求 40% + 低竞争 35% + 痛点可解度 25%，按退货率扣减", 9)
    h3 = ["细分品类", "英文名", "SKU", "均价 $", "评分", "卖家数", "预估月销", "竞争强度", "机会分"]
    r3 = [[x["segment_cn"], x["segment"], x["sku"], x["avg_price"], x["avg_rating"],
           x["avg_sellers"], x["est_sales"], x["competition"], x["opportunity"]] for x in result["segments"]]
    _table(ws3, 4, h3, r3, widths=[20, 24, 8, 10, 8, 10, 12, 11, 10], num_cols=(3, 4, 5, 6, 7, 8, 9))

    # ---------- 4 痛点 ----------
    ws4 = wb.create_sheet("用户痛点")
    _sheet_title(ws4, "用户痛点排行与改进对策", "来自负面评论样本聚类，对策可直接落到产品改良或 Listing 文案", 7)
    h4 = ["排名", "痛点", "提及数", "占比 %", "涉及 SKU", "相关退货率 %", "改进对策 / Listing 动作"]
    r4 = [[i + 1, p["label"], p["mentions"], p["share"], p["sku_affected"], p["avg_return"], p["improvement"]]
          for i, p in enumerate(result["pains"])]
    _table(ws4, 4, h4, r4, widths=[6, 22, 9, 9, 10, 13, 62], num_cols=(3, 4, 5, 6))
    for row in ws4.iter_rows(min_row=5, max_row=4 + len(r4), min_col=7, max_col=7):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="center")

    # ---------- 5 SKU 明细 ----------
    ws5 = wb.create_sheet("SKU明细")
    df = result["products"].copy()
    df = df.sort_values("est_monthly_sales", ascending=False)
    cols = ["sku", "asin", "brand", "title", "segment_cn", "price", "rating", "reviews",
            "sellers", "bsr", "est_monthly_sales", "return_rate", "launch_months", "has_video"]
    cn = ["SKU", "ASIN", "品牌", "标题", "细分品类", "价格 $", "评分", "评论数",
          "卖家数", "BSR", "预估月销", "退货率 %", "上架月数", "有视频"]
    _sheet_title(ws5, "SKU 明细（按预估月销排序）", f"共 {len(df)} 条", len(cols))
    rows5 = df[cols].values.tolist()
    _table(ws5, 4, cn, rows5, widths=[16, 12, 12, 52, 16, 9, 7, 9, 8, 10, 11, 9, 9, 8],
           num_cols=(6, 7, 8, 9, 10, 11, 12, 13))
    ws5.freeze_panes = "A5"

    # ---------- 6 数据清洗 ----------
    ws6 = wb.create_sheet("数据清洗")
    log = result.get("clean_log", {"actions": [], "summary": "无清洗记录", "products": {}, "reviews": {}})
    _sheet_title(ws6, "数据清洗日志", log.get("summary", ""), 4)
    p_log, r_log = log.get("products", {}), log.get("reviews", {})
    rows6 = [
        ["商品表", "输入行数", p_log.get("rows_in", 0)],
        ["商品表", "输出行数", p_log.get("rows_out", 0)],
        ["商品表", "剔除行数", p_log.get("removed", 0)],
        ["评论表", "输入行数", r_log.get("rows_in", 0)],
        ["评论表", "输出行数", r_log.get("rows_out", 0)],
        ["评论表", "剔除行数", r_log.get("removed", 0)],
    ]
    for i, action in enumerate(log.get("actions", []), 1):
        rows6.append([f"修正 {i:02d}", "自动处理", action])
    _table(ws6, 4, ["对象", "项目", "说明 / 数值"], rows6, widths=[14, 14, 86])
    for row in ws6.iter_rows(min_row=5, max_row=10, min_col=3, max_col=3):
        row[0].alignment = Alignment(horizontal="right")
    for row in ws6.iter_rows(min_row=11, max_row=4 + len(rows6), min_col=3, max_col=3):
        row[0].alignment = Alignment(wrap_text=True, vertical="center")

    for sh in wb.worksheets:
        sh.sheet_view.showGridLines = False

    wb.save(path)
    return path


if __name__ == "__main__":
    from analyze import analyze

    r = analyze()
    print("[report]", build(r))