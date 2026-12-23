#!/usr/bin/env python3
"""90-day new product launch plan (新品推广计划).

Usage:
    python3 launch_plan.py --input product.csv --start-date 2026-12-17 --outdir out
    python3 launch_plan.py --input product.csv --keywords kw.csv --inspect

Outputs: launch_plan.xlsx, launch_plan.json, launch_plan.md
"""
import argparse
import datetime as dt
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "price": ["price", "售价", "价格"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "freight": ["freight", "头程", "头程费用"],
    "packaging": ["packaging", "包装", "包装费"],
    "fba_fee": ["fba_fee", "fba费用", "fba配送费", "配送费"],
    "referral_rate": ["referral_rate", "佣金率", "佣金比例"],
    "return_rate": ["return_rate", "退货率"],
    "cvr": ["cvr", "转化率"],
    "target_acos": ["target_acos", "目标acos", "目标acos比例"],
    "inventory_units": ["inventory_units", "库存", "可售库存", "首批库存", "fba_available", "fba可售"],
    "monthly_ad_budget": ["monthly_ad_budget", "月广告预算", "广告预算", "monthly_budget"],
    "target_daily_units": ["target_daily_units", "目标日均单量", "目标日均销量", "日均目标"],
    "lead_time_days": ["lead_time_days", "交期", "交期天数", "生产周期"],
    "launch_date": ["launch_date", "上架日期", "上线日期", "开始日期"],
    "keywords": ["keywords", "关键词", "核心关键词", "核心词"],
}

KW_ALIASES = {"keyword": ["keyword", "关键词", "term"], "search_volume": ["search_volume", "搜索量"]}

PHASES = [
    {"name": "冷启动", "start": 1, "end": 14, "unit_ratio": 0.30, "budget_share": 0.30,
     "focus": "Listing 完整 + 首评（Vine/站内）+ 自动/精准核心词/ASIN 防御",
     "reviews": 5, "rating": 4.0, "acos_mult": 2.0, "natural_share": 0.0,
     "layers": [("SP 自动", 0.30, "Auto-Discovery"), ("SP 手动精准", 0.50, "Exact-Core"), ("SP 商品投放-防御", 0.20, "ASIN-Defense")]},
    {"name": "爬坡", "start": 15, "end": 30, "unit_ratio": 0.60, "budget_share": 0.25,
     "focus": "加词组/广泛拓词；Coupon 5–10%；优化主图/价格",
     "reviews": 15, "rating": 4.2, "acos_mult": 1.5, "natural_share": 0.10,
     "layers": [("SP 自动", 0.20, "Auto-Discovery"), ("SP 手动精准", 0.40, "Exact-Core"),
                ("SP 词组/广泛", 0.20, "Phrase-Research"), ("SP 商品投放-防御", 0.10, "ASIN-Defense"),
                ("SP 商品投放-进攻", 0.10, "ASIN-Conquest")]},
    {"name": "放量", "start": 31, "end": 60, "unit_ratio": 0.90, "budget_share": 0.30,
     "focus": "精准放量 + ASIN 进攻 + 每周否词；冲排名",
     "reviews": 30, "rating": 4.3, "acos_mult": 1.3, "natural_share": 0.30,
     "layers": [("SP 自动", 0.15, "Auto-Discovery"), ("SP 手动精准", 0.40, "Exact-Core"),
                ("SP 词组/广泛", 0.15, "Phrase-Research"), ("SP 商品投放-防御", 0.15, "ASIN-Defense"),
                ("SP 商品投放-进攻", 0.15, "ASIN-Conquest")]},
    {"name": "稳定盈利", "start": 61, "end": 90, "unit_ratio": 1.00, "budget_share": 0.15,
     "focus": "砍低效词/活动、SB 品牌防守、提利润",
     "reviews": 50, "rating": 4.4, "acos_mult": 1.0, "natural_share": 0.40,
     "layers": [("SP 自动", 0.10, "Auto-Discovery"), ("SP 手动精准", 0.45, "Exact-Core"),
                ("SP 词组/广泛", 0.10, "Phrase-Research"), ("SP 商品投放-防御", 0.10, "ASIN-Defense"),
                ("SP 商品投放-进攻", 0.10, "ASIN-Conquest"), ("SB 品牌推广", 0.15, "SB-Brand")]},
]
BID_MULT = {"SP 自动": 0.8, "SP 手动精准": 1.0, "SP 词组/广泛": 0.75, "SP 商品投放-防御": 0.9,
            "SP 商品投放-进攻": 0.9, "SB 品牌推广": 1.1}


def split_list(v):
    if v is None:
        return []
    s = str(v).strip()
    for sep in ("；", ";", "|", "、", "\n"):
        s = s.replace(sep, ";")
    return [x.strip() for x in s.split(";") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--start-date", default="")
    ap.add_argument("--target-daily-units", type=float, default=10.0)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["price"] or not col["cogs"]:
        raise SystemExit("Need price and cogs columns. Run --inspect.")

    kw_pool = []
    if args.keywords:
        kh, krows = C.read_table(args.keywords)
        kcol = C.resolve_columns(kh, KW_ALIASES)
        if kcol["keyword"]:
            for r in krows:
                kw = str(C.col(r, kcol["keyword"], "")).strip()
                if kw:
                    kw_pool.append({"keyword": kw,
                                    "search_volume": C.to_num(C.col(r, kcol["search_volume"], 0), 0) if kcol["search_volume"] else 0})
            kw_pool.sort(key=lambda x: -x["search_volume"])

    plans = []
    warnings = []
    for r in raw_rows:
        sku = str(C.col(r, col["sku"], "")).strip()
        price = C.to_num(C.col(r, col["price"], None), None)
        cogs = C.to_num(C.col(r, col["cogs"], None), None)
        if not sku or price is None or price <= 0 or cogs is None:
            continue
        freight = C.to_num(C.col(r, col["freight"], 0), 0) if col["freight"] else 0
        packaging = C.to_num(C.col(r, col["packaging"], 0), 0) if col["packaging"] else 0
        fba = C.to_num(C.col(r, col["fba_fee"], 0), 0) if col["fba_fee"] else 0
        ref_rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        rr = C.to_rate(C.col(r, col["return_rate"], 0.05), 0.05) if col["return_rate"] else 0.05
        cvr = C.to_rate(C.col(r, col["cvr"], 0.10), 0.10) if col["cvr"] else 0.10
        referral = max(price * ref_rate, 0.30)
        return_loss = rr * (cogs + freight + fba)
        pre_ad = price - referral - cogs - freight - packaging - fba - return_loss
        break_even = pre_ad / price
        ta_in = C.to_rate(C.col(r, col["target_acos"], None), None) if col["target_acos"] else None
        target_acos = ta_in if ta_in is not None else max(0.0, break_even * 0.70)
        target_profit = pre_ad - price * target_acos
        max_cpc = target_acos * price * cvr
        inv = C.to_num(C.col(r, col["inventory_units"], 0), 0) if col["inventory_units"] else 0.0
        monthly_budget = C.to_num(C.col(r, col["monthly_ad_budget"], 0), 0) if col["monthly_ad_budget"] else 0.0
        tdu = C.to_num(C.col(r, col["target_daily_units"], None), None) if col["target_daily_units"] else None
        if tdu is None:
            tdu = args.target_daily_units
        lead = C.to_num(C.col(r, col["lead_time_days"], 45), 45) if col["lead_time_days"] else 45.0
        start = (C.parse_date(args.start_date) if args.start_date else None) or (
            C.parse_date(C.col(r, col["launch_date"], None)) if col["launch_date"] else None) or dt.date.today()
        kws = split_list(C.col(r, col["keywords"], "")) if col["keywords"] else []
        if not kws and kw_pool:
            kws = [k["keyword"] for k in kw_pool]
        if monthly_budget <= 0:
            warnings.append(f"{sku}: 未提供月广告预算，广告计划仅给竞价与结构、预算为 0。")
        if not inv:
            warnings.append(f"{sku}: 未提供 inventory_units，无法算补货节点。")

        ad_budget_90 = monthly_budget * 3.0
        phases = []
        milestones = []
        campaigns = []
        for ph in PHASES:
            days = ph["end"] - ph["start"] + 1
            daily_units = tdu * ph["unit_ratio"]
            ph_budget = ad_budget_90 * ph["budget_share"]
            daily_budget = ph_budget / days
            p_start = start + dt.timedelta(days=ph["start"] - 1)
            p_end = start + dt.timedelta(days=ph["end"] - 1)
            phases.append({
                "name": ph["name"], "start_day": ph["start"], "end_day": ph["end"], "days": days,
                "start_date": p_start.isoformat(), "end_date": p_end.isoformat(),
                "daily_units_target": round(daily_units, 1),
                "ad_budget": round(ph_budget, 2), "daily_ad_budget": round(daily_budget, 2),
                "budget_share": ph["budget_share"], "focus": ph["focus"],
            })
            milestones.append({
                "phase": ph["name"], "reviews_target": ph["reviews"], "rating_target": ph["rating"],
                "acos_target": round(target_acos * ph["acos_mult"], 4),
                "natural_share_target": ph["natural_share"],
                "daily_units_target": round(daily_units, 1),
            })
            for layer, share, suffix in ph["layers"]:
                lay_budget = ph_budget * share
                lay_daily = lay_budget / days
                bid = round(max_cpc * BID_MULT[layer], 2)
                if layer == "SP 手动精准":
                    kw_text = "；".join(kws[:3]) or "(核心词待补)"
                elif layer == "SP 词组/广泛":
                    kw_text = "；".join(kws[3:8]) or "(由自动广告搜词补充)"
                elif layer == "SP 自动":
                    kw_text = "4 组自动投放"
                elif layer == "SP 商品投放-防御":
                    kw_text = "自家 ASIN / 变体"
                elif layer == "SP 商品投放-进攻":
                    kw_text = "竞品 ASIN"
                else:
                    kw_text = "品牌词 + 核心词"
                campaigns.append({
                    "phase": ph["name"], "start_day": ph["start"], "campaign_name": f"{layer.split(' ')[0]}-{suffix}-{sku}",
                    "layer": layer, "match": suffix, "bid": bid, "daily_budget": round(lay_daily, 2),
                    "phase_budget": round(lay_budget, 2), "keywords": kw_text,
                })

        forecast_90 = sum(tdu * ph["unit_ratio"] * (ph["end"] - ph["start"] + 1) for ph in PHASES)
        safety = 14.0 * tdu
        total_need = forecast_90 + safety
        gap = max(0.0, total_need - inv)
        days_supply = inv / tdu if tdu > 0 else 0.0
        if days_supply <= lead:
            reorder_date = start
            reorder_urgent = True
        else:
            reorder_date = start + dt.timedelta(days=int(days_supply - lead))
            reorder_urgent = False
        reorder_qty = int(math.ceil(gap / 10.0) * 10) if gap > 0 else 0
        reorder_cost = reorder_qty * cogs

        plans.append({
            "sku": sku, "product_name": str(C.col(r, col["product_name"], "")).strip(),
            "start_date": start.isoformat(), "price": price, "cogs": cogs,
            "referral": round(referral, 4), "return_loss": round(return_loss, 4),
            "pre_ad_profit": round(pre_ad, 4), "break_even_acos": round(break_even, 4),
            "target_acos": round(target_acos, 4), "target_profit": round(target_profit, 4),
            "max_cpc": round(max_cpc, 4), "cvr": cvr, "target_daily_units": tdu,
            "monthly_ad_budget": monthly_budget, "ad_budget_90d": round(ad_budget_90, 2),
            "inventory_units": inv, "lead_time_days": lead,
            "days_of_supply": round(days_supply, 1), "forecast_units_90": round(forecast_90, 1),
            "safety_units": round(safety, 1), "total_need": round(total_need, 1),
            "inventory_gap": round(gap, 1), "reorder_qty": reorder_qty, "reorder_cost": round(reorder_cost, 2),
            "reorder_date": reorder_date.isoformat(), "reorder_urgent": reorder_urgent,
            "keywords": kws, "phases": phases, "milestones": milestones, "campaigns": campaigns,
        })
    if not plans:
        raise SystemExit("No valid product rows (need sku, price, cogs).")

    p0 = plans[0]
    summary = {
        "plan_count": len(plans), "sku": p0["sku"],
        "start_date": p0["start_date"], "price": p0["price"],
        "pre_ad_profit": p0["pre_ad_profit"], "break_even_acos": p0["break_even_acos"],
        "target_acos": p0["target_acos"], "target_profit": p0["target_profit"], "max_cpc": p0["max_cpc"],
        "target_daily_units": p0["target_daily_units"],
        "ad_budget_90d": p0["ad_budget_90d"], "forecast_units_90": p0["forecast_units_90"],
        "inventory_units": p0["inventory_units"], "days_of_supply": p0["days_of_supply"],
        "inventory_gap": p0["inventory_gap"], "reorder_date": p0["reorder_date"],
        "reorder_qty": p0["reorder_qty"], "reorder_cost": p0["reorder_cost"],
        "reorder_urgent": p0["reorder_urgent"],
        "phase_names": [ph["name"] for ph in p0["phases"]],
        "campaign_count": sum(len(p["campaigns"]) for p in plans),
        "warnings": warnings,
    }
    payload = {"summary": summary, "plans": plans}

    route_rows = [[ph["name"], f"D{ph['start_day']}–D{ph['end_day']}", ph["start_date"], ph["end_date"],
                   ph["daily_units_target"], ph["ad_budget"], ph["daily_ad_budget"], ph["focus"]] for ph in p0["phases"]]
    camp_rows = [[c["phase"], c["start_day"], c["campaign_name"], c["layer"], c["match"], c["bid"], c["daily_budget"],
                  c["phase_budget"], c["keywords"]] for c in p0["campaigns"]]
    budget_rows = [[ph["name"], ph["days"], ph["budget_share"], ph["ad_budget"], ph["daily_ad_budget"],
                    ph["daily_units_target"], round(ph["daily_units_target"] * ph["days"], 1),
                    round(ph["daily_units_target"] * ph["days"] * p0["price"], 2)] for ph in p0["phases"]]
    budget_rows.append(["合计", 90, 1.0, p0["ad_budget_90d"], round(p0["ad_budget_90d"] / 90, 2),
                        p0["target_daily_units"], p0["forecast_units_90"],
                        round(p0["forecast_units_90"] * p0["price"], 2)])
    kw_rows = [[i + 1, k, "精准（核心）" if i < 3 else "词组/广泛", round(p0["max_cpc"] if i < 3 else p0["max_cpc"] * 0.8, 2)] for i, k in enumerate(p0["keywords"])] \
        or [[1, "(待补充核心关键词)", "精准（核心）", round(p0["max_cpc"], 2)]]
    inv_rows = [
        ["开始日期", p0["start_date"]], ["目标日均单量（稳定期）", p0["target_daily_units"]],
        ["90 天预估销量（含爬坡）", p0["forecast_units_90"]], ["安全库存（14 天）", p0["safety_units"]],
        ["总需求", p0["total_need"]], ["现有库存", p0["inventory_units"]],
        ["库存可售天数", p0["days_of_supply"]], ["交期（天）", p0["lead_time_days"]],
        ["建议下单日期", p0["reorder_date"] + ("（需立即下单）" if p0["reorder_urgent"] else "")],
        ["建议补货数量", p0["reorder_qty"]], ["补货金额（采购成本）", p0["reorder_cost"]],
        ["备货缺口", p0["inventory_gap"]],
    ]
    mile_rows = [[m["phase"], m["daily_units_target"], m["reviews_target"], m["rating_target"], m["acos_target"], m["natural_share_target"]]
                 for m in p0["milestones"]]

    sheets = [
        {"name": "01-90天路线图", "headers": ["阶段", "天数", "开始日期", "结束日期", "日均单量目标", "阶段广告预算", "日均广告预算", "阶段重点"],
         "rows": route_rows, "formats": {5: C.FMT_1, 6: C.FMT_MONEY, 7: C.FMT_MONEY}, "widths": [10, 10, 11, 11, 11, 12, 12, 50]},
        {"name": "02-广告投放计划", "headers": ["阶段", "启动日", "活动名称", "层级", "匹配", "初始竞价", "日预算", "阶段预算", "投放词/ASIN"],
         "rows": camp_rows, "formats": {6: C.FMT_2, 7: C.FMT_MONEY, 8: C.FMT_MONEY}, "widths": [10, 7, 28, 16, 16, 9, 9, 10, 34]},
        {"name": "03-预算与目标", "headers": ["阶段", "天数", "预算占比", "广告预算", "日均广告预算", "日均单量目标", "销量", "销售额"],
         "rows": budget_rows, "formats": {3: C.FMT_PCT, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_1, 7: C.FMT_1, 8: C.FMT_MONEY},
         "widths": [10, 7, 9, 11, 11, 11, 9, 12]},
        {"name": "04-关键词与竞价", "headers": ["序号", "关键词", "建议匹配", "出价上限"],
         "rows": kw_rows, "formats": {4: C.FMT_2}, "widths": [6, 32, 14, 10]},
        {"name": "05-库存与补货节点", "headers": ["项目", "数值"], "rows": inv_rows, "widths": [24, 40]},
        {"name": "06-里程碑与复盘指标", "headers": ["阶段", "日均单量", "评价数目标", "评分目标", "ACOS 容忍上限", "自然单占比目标"],
         "rows": mile_rows, "formats": {2: C.FMT_1, 3: C.FMT_INT, 4: C.FMT_2, 5: C.FMT_PCT, 6: C.FMT_PCT},
         "widths": [10, 10, 10, 9, 12, 13]},
        {"name": "07-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["盈亏平衡 ACOS", p0["break_even_acos"]],
            ["目标 ACOS", p0["target_acos"]],
            ["最高 CPC", p0["max_cpc"]],
            ["自动化程度", "上传分析：只输出计划，不自动建活动/下单"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 新品 90 天推广计划", "",
          f"**一句话结论**：{p0['sku']} {p0['product_name']} 从 {p0['start_date']} 起用 90 天四阶段推进："
          f"冷启动 → 爬坡 → 放量 → 稳定盈利；目标 ACOS {C.fmt_pct(p0['target_acos'])}、最高 CPC {C.fmt_money(p0['max_cpc'])}；"
          f"90 天广告预算 {C.fmt_money(p0['ad_budget_90d'])}；"
          f"{'需立即补货 ' + str(p0['reorder_qty']) + ' 件（' + C.fmt_money(p0['reorder_cost']) + '）' if p0['reorder_qty'] > 0 else '库存可覆盖 90 天所需'}。", "",
          "## 90 天路线图", ""]
    md += C.md_table(["阶段", "天数", "日均单量目标", "广告预算", "重点"],
                     [[ph["name"], f"D{ph['start_day']}–D{ph['end_day']}", ph["daily_units_target"],
                       C.fmt_money(ph["ad_budget"]), ph["focus"]] for ph in p0["phases"]],
                     ["l", "l", "r", "r", "l"])
    md += ["", "## 库存与补货", ""]
    md += C.md_table(["项目", "数值"], [[k, v] for k, v in inv_rows[1:]], ["l", "r"])
    md += ["", "## 里程碑", ""]
    md += C.md_table(["阶段", "评价≥", "评分≥", "ACOS≤", "自然单占比≥"],
                     [[m["phase"], m["reviews_target"], m["rating_target"], C.fmt_pct(m["acos_target"]),
                       C.fmt_pct(m["natural_share_target"])] for m in p0["milestones"]],
                     ["l", "r", "r", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 90 天到期后接 `amazon-launch-review` 复盘；广告搭建细节接 `amazon-ads-architecture`。"]

    C.write_outputs(args.outdir, "launch_plan", sheets, payload, md, title="新品 90 天推广计划")
    print(f"Launch plan: {p0['sku']} start={p0['start_date']} target_acos={p0['target_acos']:.2%} max_cpc={p0['max_cpc']:.2f} "
          f"forecast90={p0['forecast_units_90']:.0f} gap={p0['inventory_gap']:.0f} reorder_date={p0['reorder_date']} reorder_qty={p0['reorder_qty']}")
    print("Wrote:", os.path.join(args.outdir, "launch_plan.xlsx"), "| launch_plan.md | launch_plan.json")


if __name__ == "__main__":
    main()
