#!/usr/bin/env python3
"""Ads architecture planner (广告架构规划).

Usage:
    python3 ads_architecture.py --input products.csv --keywords kw.csv --monthly-budget 3000 --outdir out
    python3 ads_architecture.py --input products.csv --inspect

Outputs: ads_architecture.xlsx, ads_architecture.json, ads_architecture.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "sku": ["sku", "SKU", "msku"],
    "asin": ["asin", "ASIN"],
    "product_name": ["product_name", "product", "产品名称", "品名"],
    "price": ["price", "售价", "价格"],
    "cvr": ["cvr", "转化率", "conversion_rate"],
    "target_acos": ["target_acos", "目标acos", "目标acos比例"],
    "launch_stage": ["launch_stage", "产品阶段", "阶段", "生命周期", "stage"],
    "monthly_ad_budget": ["monthly_ad_budget", "月广告预算", "广告预算", "monthly_budget"],
    "keywords": ["keywords", "核心关键词", "关键词", "核心词"],
}

KW_ALIASES = {
    "keyword": ["keyword", "关键词", "term"],
    "search_volume": ["search_volume", "搜索量", "月搜索量"],
    "cvr": ["cvr", "转化率"],
    "relevance": ["relevance", "相关性"],
}

STAGE_SHARES = {
    "新品期": [("SP 自动", 0.25), ("SP 手动精准", 0.30), ("SP 词组/广泛", 0.25), ("SP 商品投放 ASIN", 0.20), ("SB 品牌推广", 0.0)],
    "成长期": [("SP 自动", 0.15), ("SP 手动精准", 0.40), ("SP 词组/广泛", 0.15), ("SP 商品投放 ASIN", 0.20), ("SB 品牌推广", 0.10)],
    "成熟期": [("SP 自动", 0.10), ("SP 手动精准", 0.45), ("SP 词组/广泛", 0.10), ("SP 商品投放 ASIN", 0.20), ("SB 品牌推广", 0.15)],
}

BID_MULT = {"SP 自动": 0.8, "SP 手动精准": 1.0, "SP 词组/广泛": 0.75, "SP 商品投放 ASIN": 0.9, "SB 品牌推广": 1.1}


def norm_stage(v):
    s = str(v or "").strip().lower()
    if not s:
        return "新品期"
    if any(k in s for k in ("新品", "新", "launch", "new", "导入")):
        return "新品期"
    if any(k in s for k in ("成长", "growth", "增长", "放量")):
        return "成长期"
    if any(k in s for k in ("成熟", "mature", "稳定", "老品")):
        return "成熟期"
    return "新品期"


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
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--monthly-budget", type=float, default=None)
    ap.add_argument("--exact-top", type=int, default=5)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        if args.keywords:
            kh, _ = C.read_table(args.keywords)
            print("KEYWORDS HEADERS:", kh)
        return
    if not col["price"]:
        raise SystemExit("Need price column. Run --inspect.")
    if not col["sku"] and not col["asin"]:
        raise SystemExit("Need sku or asin column. Run --inspect.")

    kw_by_sku = {}
    kw_pool = []
    if args.keywords:
        kh, krows = C.read_table(args.keywords)
        kcol = C.resolve_columns(kh, KW_ALIASES)
        if kcol["keyword"]:
            for r in krows:
                kw = str(C.col(r, kcol["keyword"], "")).strip()
                if not kw:
                    continue
                item = {"keyword": kw,
                        "search_volume": C.to_num(C.col(r, kcol["search_volume"], 0), 0) if kcol["search_volume"] else 0,
                        "cvr": C.to_rate(C.col(r, kcol["cvr"], None), None) if kcol["cvr"] else None,
                        "relevance": str(C.col(r, kcol["relevance"], "")).strip() if kcol["relevance"] else ""}
                sid = str(C.col(r, kcol.get("sku", "sku"), "")).strip() if kcol.get("sku") else ""
                if sid:
                    kw_by_sku.setdefault(sid, []).append(item)
                else:
                    kw_pool.append(item)

    products = []
    warnings = []
    for r in raw_rows:
        price = C.to_num(C.col(r, col["price"], None), None)
        if price is None or price <= 0:
            continue
        sku = str(C.col(r, col["sku"], "")).strip() or str(C.col(r, col["asin"], "")).strip()
        if not sku:
            continue
        cvr = C.to_rate(C.col(r, col["cvr"], 0.10), 0.10) if col["cvr"] else 0.10
        target_acos = C.to_rate(C.col(r, col["target_acos"], 0.20), 0.20) if col["target_acos"] else 0.20
        stage = norm_stage(C.col(r, col["launch_stage"], "")) if col["launch_stage"] else "新品期"
        budget = C.to_num(C.col(r, col["monthly_ad_budget"], None), None) if col["monthly_ad_budget"] else None
        if budget is None:
            budget = args.monthly_budget
        if budget is None or budget <= 0:
            warnings.append(f"{sku}: 未提供月预算（monthly_ad_budget / --monthly-budget），跳过预算分配。")
            budget = 0.0
        kws = split_list(C.col(r, col["keywords"], "")) if col["keywords"] else []
        if not kws and kw_by_sku.get(sku):
            kws = [k["keyword"] for k in sorted(kw_by_sku[sku], key=lambda x: -x["search_volume"])]
        if not kws and kw_pool:
            kws = [k["keyword"] for k in sorted(kw_pool, key=lambda x: -x["search_volume"])]
        target_cpc = target_acos * price * cvr
        products.append({"sku": sku, "product_name": str(C.col(r, col["product_name"], "")).strip(),
                         "price": price, "cvr": cvr, "target_acos": target_acos, "stage": stage,
                         "monthly_budget": budget, "daily_budget": budget / 30.0 if budget else 0.0,
                         "target_cpc": round(target_cpc, 4), "keywords": kws})

    if not products:
        raise SystemExit("No valid product rows (need sku/asin and price).")

    campaigns = []
    budget_rows = []
    for p in products:
        sku = p["sku"]
        shares = STAGE_SHARES[p["stage"]]
        for layer, share in shares:
            if share <= 0:
                continue
            monthly = p["monthly_budget"] * share
            daily = monthly / 30.0
            bid = round(p["target_cpc"] * BID_MULT[layer], 2)
            budget_rows.append([sku, p["stage"], layer, round(share, 2), round(monthly, 2), round(daily, 2), bid])
            if layer == "SP 自动":
                campaigns.append({"sku": sku, "campaign_name": f"SP-Auto-{sku}-Discovery", "type": "SP", "layer": layer,
                                  "match_type": "自动（紧密/宽泛/同类/关联）", "bid": bid, "daily_budget": round(daily, 2),
                                  "keywords": "4 组自动投放", "goal": "低成本的词/ASIN 发现，首周积累搜索词",
                                  "start_day": 1, "kpi": "CTR ≥ 0.3%，周否词一次"})
            elif layer == "SP 手动精准":
                top_kw = p["keywords"][:args.exact_top] or ["(待补充核心词)"]
                campaigns.append({"sku": sku, "campaign_name": f"SP-Exact-{sku}-Core", "type": "SP", "layer": layer,
                                  "match_type": "精准 Exact", "bid": bid, "daily_budget": round(daily, 2),
                                  "keywords": "；".join(top_kw), "goal": "核心词占位与稳定出单",
                                  "start_day": 1, "kpi": "ACOS ≤ 目标 ACOS；排名进首页"})
            elif layer == "SP 词组/广泛":
                rest_kw = p["keywords"][args.exact_top:] or ["(由自动广告搜词补充)"]
                campaigns.append({"sku": sku, "campaign_name": f"SP-Phrase-{sku}-Research", "type": "SP", "layer": layer,
                                  "match_type": "词组 Phrase / 广泛 Broad", "bid": bid, "daily_budget": round(daily, 2),
                                  "keywords": "；".join(rest_kw[:8]), "goal": "拓词与长尾测试，为精准输送词",
                                  "start_day": 3, "kpi": "每周从搜索词报告拓词"})
            elif layer == "SP 商品投放 ASIN":
                half = round(daily / 2.0, 2)
                campaigns.append({"sku": sku, "campaign_name": f"SP-ASIN-{sku}-Defense", "type": "SP", "layer": layer,
                                  "match_type": "商品投放（ASIN）", "bid": bid, "daily_budget": half,
                                  "keywords": "自家 ASIN / 变体", "goal": "防御：在自家详情页占位，防竞品截流",
                                  "start_day": 3, "kpi": "弱化对自己流量的重复计费"})
                campaigns.append({"sku": sku, "campaign_name": f"SP-ASIN-{sku}-Conquest", "type": "SP", "layer": layer,
                                  "match_type": "商品投放（ASIN）", "bid": bid, "daily_budget": half,
                                  "keywords": "竞品 ASIN（3–10 个）", "goal": "进攻：竞品详情页截流",
                                  "start_day": 5, "kpi": "ACOS ≤ 1.3× 目标 ACOS"})
            elif layer == "SB 品牌推广":
                campaigns.append({"sku": sku, "campaign_name": f"SB-Brand-{sku}", "type": "SB", "layer": layer,
                                  "match_type": "品牌推广（需品牌备案）", "bid": bid, "daily_budget": round(daily, 2),
                                  "keywords": "品牌词 + 核心词", "goal": "品牌曝光与防守品牌词",
                                  "start_day": 7, "kpi": "品牌搜索量提升；ACOS ≤ 目标 ACOS"})

    total_monthly = sum(p["monthly_budget"] for p in products)
    total_daily = total_monthly / 30.0
    summary = {
        "product_count": len(products),
        "total_monthly_budget": round(total_monthly, 2),
        "total_daily_budget": round(total_daily, 2),
        "campaign_count": len(campaigns),
        "avg_target_cpc": round(sum(p["target_cpc"] for p in products) / len(products), 4),
        "stages": {p["sku"]: p["stage"] for p in products},
        "top_campaign": campaigns[0]["campaign_name"] if campaigns else None,
        "warnings": warnings,
    }
    payload = {"summary": summary, "products": products, "campaigns": campaigns, "budget_plan": [
        {"sku": r[0], "stage": r[1], "layer": r[2], "share": r[3], "monthly": r[4], "daily": r[5], "bid": r[6]} for r in budget_rows]}

    camp_rows = [[c["sku"], c["campaign_name"], c["type"], c["match_type"], c["bid"], c["daily_budget"],
                  c["keywords"], c["goal"], c["start_day"], c["kpi"]] for c in campaigns]
    bid_rows = [[p["sku"], p["product_name"], p["stage"], p["price"], p["cvr"], p["target_acos"], p["target_cpc"],
                 round(p["target_cpc"] * 0.8, 2), round(p["target_cpc"], 2), round(p["target_cpc"] * 0.75, 2),
                 round(p["target_cpc"] * 0.9, 2)] for p in products]
    naming_rows = [["SP 自动", "SP-Auto-{SKU}-Discovery"], ["SP 手动精准", "SP-Exact-{SKU}-Core"],
                   ["SP 词组/广泛", "SP-Phrase-{SKU}-Research"], ["SP 商品投放-防御", "SP-ASIN-{SKU}-Defense"],
                   ["SP 商品投放-进攻", "SP-ASIN-{SKU}-Conquest"], ["SB 品牌推广", "SB-Brand-{SKU}"]]
    ramp_rows = [["D1", "创建活动，日预算按 70% 起投；确认审核通过"], ["D2–3", "观察曝光/点击，不调价；记录搜索词"],
                 ["D4", "首次否词（高点击 0 单词）；检查预算是否撞线"], ["D5–6", "精准词竞价微调 ±15%；自动广告否词"],
                 ["D7", "周复盘：ACOS / CTR / CVR 对比目标，决定加预算或降竞价"]]

    sheets = [
        {"name": "01-广告活动架构", "headers": ["SKU", "活动名称", "类型", "匹配方式", "初始竞价", "日预算", "投放词/ASIN", "目标", "启动日", "KPI/备注"],
         "rows": camp_rows, "formats": {5: C.FMT_2, 6: C.FMT_2}, "widths": [12, 30, 6, 22, 9, 9, 34, 34, 7, 26]},
        {"name": "02-预算分配", "headers": ["SKU", "阶段", "层级", "占比", "月预算", "日预算", "竞价基准"],
         "rows": budget_rows, "formats": {4: C.FMT_PCT, 5: C.FMT_MONEY, 6: C.FMT_MONEY, 7: C.FMT_2},
         "widths": [12, 9, 18, 8, 11, 10, 10]},
        {"name": "03-竞价基准", "headers": ["SKU", "产品", "阶段", "售价", "CVR", "目标ACOS", "目标CPC", "自动", "精准", "词组/广泛", "商品投放"],
         "rows": bid_rows, "formats": {4: C.FMT_2, 5: C.FMT_PCT, 6: C.FMT_PCT, 7: C.FMT_2, 8: C.FMT_2, 9: C.FMT_2, 10: C.FMT_2, 11: C.FMT_2},
         "widths": [12, 22, 9, 9, 8, 9, 9, 8, 8, 9, 9]},
        {"name": "04-命名规范", "headers": ["层级", "命名模板"], "rows": naming_rows, "widths": [18, 34]},
        {"name": "05-上线7天节奏", "headers": ["时间", "动作"], "rows": ramp_rows, "widths": [8, 70]},
        {"name": "06-说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input) + (f" + {os.path.basename(args.keywords)}" if args.keywords else "")],
            ["目标 CPC", "目标ACOS × 售价 × 转化率"],
            ["自动化程度", "上传分析：只输出搭建方案，不在后台创建/修改广告"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 70]},
    ]

    md = ["# 广告架构规划", "",
          f"**一句话结论**：{len(products)} 个产品共规划 {len(campaigns)} 个广告活动；月预算 {C.fmt_money(total_monthly)}（日预算 {C.fmt_money(total_daily)}）；"
          f"平均目标 CPC {C.fmt_money(summary['avg_target_cpc'])}。", "",
          "## 广告活动架构", ""]
    md += C.md_table(["活动名称", "匹配方式", "初始竞价", "日预算", "目标"],
                     [[c["campaign_name"], c["match_type"], C.fmt_money(c["bid"]), C.fmt_money(c["daily_budget"]), c["goal"]]
                      for c in campaigns], ["l", "l", "r", "r", "l"])
    md += ["", "## 预算分配", ""]
    md += C.md_table(["SKU", "层级", "占比", "月预算", "日预算"],
                     [[r[0], r[2], C.fmt_pct(r[3]), C.fmt_money(r[4]), C.fmt_money(r[5])] for r in budget_rows],
                     ["l", "l", "r", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 上线后：搜索词报告接 `amazon-ads-search-term-analysis`，调价接 `amazon-bid-optimizer`，否词接 `amazon-negative-targeting`。"]

    C.write_outputs(args.outdir, "ads_architecture", sheets, payload, md, title="广告架构规划")
    print(f"Ads architecture: products={len(products)} campaigns={len(campaigns)} monthly_budget={total_monthly:.2f} avg_target_cpc={summary['avg_target_cpc']}")
    print("Wrote:", os.path.join(args.outdir, "ads_architecture.xlsx"), "| ads_architecture.md | ads_architecture.json")


if __name__ == "__main__":
    main()
