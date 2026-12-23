#!/usr/bin/env python3
"""Product launch assessment (产品立项评估).

Usage:
    python3 product_assessment.py --input candidates.csv --outdir out
    python3 product_assessment.py --input candidates.csv --inspect
    python3 product_assessment.py --input candidates.csv --min-score 60 --outdir out

Outputs: product_assessment.xlsx, product_assessment.json, product_assessment.md
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALIASES = {
    "candidate": ["candidate", "product", "product_name", "候选", "候选产品", "产品", "品名"],
    "price": ["price", "售价", "价格"],
    "cogs": ["cogs", "采购成本", "采购价", "成本"],
    "freight": ["freight", "头程", "头程费用"],
    "packaging": ["packaging", "包装", "包装费"],
    "fba_fee": ["fba_fee", "fba费用", "fba配送费", "配送费"],
    "referral_rate": ["referral_rate", "佣金率", "佣金比例"],
    "return_rate": ["return_rate", "退货率"],
    "target_acos": ["target_acos", "目标acos", "目标acos比例"],
    "cvr": ["cvr", "转化率"],
    "target_margin": ["target_margin", "目标利润率"],
    "search_volume": ["search_volume", "搜索量", "月搜索量"],
    "growth_rate": ["growth_rate", "增长率", "增长"],
    "cr3": ["cr3", "cr3集中度", "前三份额"],
    "reviews_avg": ["reviews_avg", "平均评论数", "评论数", "reviews"],
    "rating_avg": ["rating_avg", "平均评分", "评分", "rating"],
    "target_monthly_units": ["target_monthly_units", "目标月销量", "预计月销量", "月销量目标"],
    "moq": ["moq", "起订量", "最小起订量"],
    "lead_time_days": ["lead_time_days", "交期", "交期天数", "生产周期"],
    "launch_cost": ["launch_cost", "一次性投入", "上架费用", "拍摄费用", "launch_cost"],
    "ad_budget_first_month": ["ad_budget_first_month", "首月广告预算", "首月广告"],
    "ip_risk": ["ip_risk", "ip风险", "侵权风险", "专利风险"],
    "compliance_risk": ["compliance_risk", "合规风险", "认证风险"],
    "diff_score": ["diff_score", "差异化评分", "差异化", "差异化难度"],
}

RISK_MAP = {"低": 100.0, "low": 100.0, "l": 100.0, "1": 100.0,
            "中": 60.0, "medium": 60.0, "mid": 60.0, "2": 60.0, "3": 60.0,
            "高": 20.0, "high": 20.0, "h": 20.0, "4": 20.0, "5": 20.0}


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def risk_score(v):
    if v is None or str(v).strip() == "":
        return None
    s = str(v).strip().lower()
    if s in RISK_MAP:
        return RISK_MAP[s]
    num = C.to_num(v, None)
    if num is None:
        return None
    if num <= 5:
        # 1-5 scale: 1 low, 5 high
        return clamp(100.0 - (num - 1) * 20.0)
    return clamp(100.0 - num)  # 0-100 where 100 = very risky


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--min-score", type=float, default=60.0)
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    headers, raw_rows = C.read_table(args.input)
    col = C.resolve_columns(headers, ALIASES)
    if args.inspect:
        C.inspect_columns(col, headers)
        return
    if not col["candidate"] or not col["price"] or not col["cogs"]:
        raise SystemExit("Need candidate, price and cogs columns. Run --inspect.")

    warnings = []
    if not col["search_volume"]:
        warnings.append("缺少 search_volume：市场维度需求分记 50。")
    if not col["cr3"] and not col["reviews_avg"]:
        warnings.append("缺少 cr3/reviews_avg：竞争维度记 50。")
    if not col["lead_time_days"] and not col["moq"]:
        warnings.append("缺少 lead_time_days/moq：运营维度记 60。")
    if not col["ip_risk"] and not col["compliance_risk"] and not col["diff_score"]:
        warnings.append("缺少 ip_risk/compliance_risk/diff_score：风险维度记 60。")

    cands = []
    for r in raw_rows:
        name = str(C.col(r, col["candidate"], "")).strip()
        if not name:
            continue
        price = C.to_num(C.col(r, col["price"], None), None)
        cogs = C.to_num(C.col(r, col["cogs"], None), None)
        if price is None or price <= 0 or cogs is None:
            continue
        freight = C.to_num(C.col(r, col["freight"], 0), 0)
        packaging = C.to_num(C.col(r, col["packaging"], 0), 0)
        fba_fee = C.to_num(C.col(r, col["fba_fee"], 0), 0)
        referral_rate = C.to_rate(C.col(r, col["referral_rate"], 0.15), 0.15) if col["referral_rate"] else 0.15
        return_rate = C.to_rate(C.col(r, col["return_rate"], 0.05), 0.05) if col["return_rate"] else 0.05
        cvr = C.to_rate(C.col(r, col["cvr"], 0.10), 0.10) if col["cvr"] else 0.10
        referral = max(price * referral_rate, 0.30)
        return_loss = return_rate * (cogs + freight + fba_fee)
        pre_ad_profit = price - referral - cogs - freight - packaging - fba_fee - return_loss
        break_even_acos = pre_ad_profit / price if price > 0 else None
        target_acos_in = C.to_rate(C.col(r, col["target_acos"], None), None) if col["target_acos"] else None
        if target_acos_in is None:
            target_acos = max(0.0, break_even_acos * 0.70) if break_even_acos is not None else None
        else:
            target_acos = target_acos_in
        target_profit = pre_ad_profit - price * target_acos if target_acos is not None else None
        max_cpc = target_acos * price * cvr if target_acos is not None else None

        # market
        sv = C.to_num(C.col(r, col["search_volume"], None), None) if col["search_volume"] else None
        growth = C.to_rate(C.col(r, col["growth_rate"], None), None) if col["growth_rate"] else None
        if sv is not None:
            demand = clamp(math.log10(1.0 + max(0.0, sv)) / 5.0 * 100.0)
            growth_s = clamp(50.0 + growth * 250.0) if growth is not None else 50.0
            m_score = 0.7 * demand + 0.3 * growth_s
        elif growth is not None:
            m_score = clamp(50.0 + growth * 250.0)
        else:
            m_score = 50.0

        # competition
        cr3 = C.to_rate(C.col(r, col["cr3"], None), None) if col["cr3"] else None
        revs = C.to_num(C.col(r, col["reviews_avg"], None), None) if col["reviews_avg"] else None
        if cr3 is not None or revs is not None:
            pen_cr3 = clamp(cr3 * 100.0 / 0.8) if cr3 is not None else 50.0
            pen_rev = clamp(math.log10(1.0 + max(0.0, revs)) / 4.0 * 100.0) if revs is not None else 50.0
            c_score = 100.0 - (0.55 * pen_cr3 + 0.45 * pen_rev)
        else:
            c_score = 50.0

        # profit
        if pre_ad_profit <= 0:
            p_score = 0.0
        elif target_profit is None or target_profit <= 0:
            p_score = 0.0
        else:
            p_score = clamp((target_profit / price) / 0.25 * 100.0)

        # operations
        lead = C.to_num(C.col(r, col["lead_time_days"], None), None) if col["lead_time_days"] else None
        moq = C.to_num(C.col(r, col["moq"], None), None) if col["moq"] else None
        if lead is not None or moq is not None:
            lead_s = clamp(100.0 - (lead - 30.0) * 1.5) if lead is not None else 60.0
            if moq is not None:
                moq_cost = moq * cogs
                moq_s = clamp(100.0 - moq_cost / 20000.0 * 100.0)
            else:
                moq_s = 60.0
            o_score = 0.6 * lead_s + 0.4 * moq_s
        else:
            o_score = 60.0

        # risk
        ip = risk_score(C.col(r, col["ip_risk"], None)) if col["ip_risk"] else None
        comp = risk_score(C.col(r, col["compliance_risk"], None)) if col["compliance_risk"] else None
        diff_raw = C.to_num(C.col(r, col["diff_score"], None), None) if col["diff_score"] else None
        diff = clamp((diff_raw - 1.0) / 4.0 * 100.0) if diff_raw is not None else None
        risk_parts = [v for v in (ip, comp, diff) if v is not None]
        r_score = sum(risk_parts) / len(risk_parts) if risk_parts else 60.0

        total = 0.25 * m_score + 0.15 * c_score + 0.30 * p_score + 0.15 * o_score + 0.15 * r_score

        if pre_ad_profit <= 0:
            decision = "放弃"
        elif total >= args.min_score and target_profit is not None and target_profit > 0:
            decision = "立项"
        elif total >= args.min_score:
            decision = "观察（利润不达标）"
        elif total >= 50:
            decision = "观察"
        else:
            decision = "放弃"

        tmu = C.to_num(C.col(r, col["target_monthly_units"], None), None) if col["target_monthly_units"] else None
        launch_cost = C.to_num(C.col(r, col["launch_cost"], 0), 0) if col["launch_cost"] else 0
        ad_first = C.to_num(C.col(r, col["ad_budget_first_month"], 0), 0) if col["ad_budget_first_month"] else 0
        first_units = moq if moq is not None else (tmu * 2 if tmu else None)
        first_goods = first_units * (cogs + freight) if first_units is not None else None
        investment = (first_goods or 0) + launch_cost + ad_first if first_goods is not None else None
        monthly_profit = tmu * target_profit if (tmu is not None and target_profit is not None) else None
        payback = (investment / monthly_profit) if (investment and monthly_profit and monthly_profit > 0) else None

        cands.append({
            "candidate": name, "price": price, "cogs": cogs, "freight": freight, "packaging": packaging,
            "fba_fee": fba_fee, "referral": round(referral, 4), "return_loss": round(return_loss, 4),
            "pre_ad_profit": round(pre_ad_profit, 4), "break_even_acos": round(break_even_acos, 4) if break_even_acos is not None else None,
            "target_acos": round(target_acos, 4) if target_acos is not None else None,
            "target_profit": round(target_profit, 4) if target_profit is not None else None,
            "max_cpc": round(max_cpc, 4) if max_cpc is not None else None,
            "market_score": round(m_score, 1), "competition_score": round(c_score, 1),
            "profit_score": round(p_score, 1), "operations_score": round(o_score, 1), "risk_score": round(r_score, 1),
            "total_score": round(total, 1),
            "decision": decision,
            "target_monthly_units": tmu, "moq": moq, "lead_time_days": lead,
            "first_units": first_units, "first_goods": round(first_goods, 2) if first_goods is not None else None,
            "launch_cost": launch_cost, "ad_budget_first_month": ad_first,
            "investment": round(investment, 2) if investment is not None else None,
            "monthly_profit": round(monthly_profit, 2) if monthly_profit is not None else None,
            "payback_months": round(payback, 1) if payback is not None else None,
        })
    if not cands:
        raise SystemExit("No valid rows (need candidate, price, cogs).")

    cands.sort(key=lambda x: -x["total_score"])
    decisions = {d: [c["candidate"] for c in cands if c["decision"] == d] for d in sorted({c["decision"] for c in cands})}
    summary = {
        "candidate_count": len(cands),
        "go": [c["candidate"] for c in cands if c["decision"] == "立项"],
        "observe": [c["candidate"] for c in cands if c["decision"].startswith("观察")],
        "drop": [c["candidate"] for c in cands if c["decision"] == "放弃"],
        "top_candidate": cands[0]["candidate"],
        "decisions": decisions,
        "min_score": args.min_score,
        "warnings": warnings,
    }
    payload = {"summary": summary, "candidates": cands}

    score_rows = [[c["candidate"], c["market_score"], c["competition_score"], c["profit_score"],
                   c["operations_score"], c["risk_score"], c["total_score"], c["decision"]] for c in cands]
    econ_rows = [[c["candidate"], c["price"], c["cogs"], c["referral"], c["pre_ad_profit"], c["break_even_acos"],
                  c["target_acos"], c["target_profit"], c["max_cpc"]] for c in cands]
    invest_rows = [[c["candidate"], c["first_units"], c["first_goods"], c["launch_cost"], c["ad_budget_first_month"],
                    c["investment"], c["monthly_profit"], c["payback_months"]] for c in cands]
    sheets = [
        {"name": "01-立项决策总览", "headers": ["候选", "总分", "市场", "竞争", "利润", "运营", "风险", "决策", "首批投入", "回本月数"],
         "rows": [[c["candidate"], c["total_score"], c["market_score"], c["competition_score"], c["profit_score"],
                   c["operations_score"], c["risk_score"], c["decision"], c["investment"], c["payback_months"]] for c in cands],
         "formats": {2: C.FMT_1, 3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_1, 9: C.FMT_MONEY, 10: C.FMT_1},
         "widths": [24, 8, 8, 8, 8, 8, 8, 16, 12, 10]},
        {"name": "02-五维评分", "headers": ["候选", "市场(25%)", "竞争(15%)", "利润(30%)", "运营(15%)", "风险(15%)", "总分", "决策"],
         "rows": score_rows, "formats": {2: C.FMT_1, 3: C.FMT_1, 4: C.FMT_1, 5: C.FMT_1, 6: C.FMT_1, 7: C.FMT_1},
         "widths": [24, 11, 11, 11, 11, 11, 8, 16]},
        {"name": "03-单品经济模型", "headers": ["候选", "售价", "采购成本", "佣金", "广告前利润", "盈亏平衡ACOS", "目标ACOS", "目标单件利润", "最高CPC"],
         "rows": econ_rows, "formats": {2: C.FMT_2, 3: C.FMT_2, 4: C.FMT_2, 5: C.FMT_2, 6: C.FMT_PCT, 7: C.FMT_PCT, 8: C.FMT_2, 9: C.FMT_2},
         "widths": [24, 10, 10, 9, 12, 12, 10, 12, 10]},
        {"name": "04-首批投入与回本", "headers": ["候选", "首批数量", "首批货款", "一次性投入", "首月广告", "首批总投入", "月利润预估", "回本月数"],
         "rows": invest_rows, "formats": {2: C.FMT_INT, 3: C.FMT_MONEY, 4: C.FMT_MONEY, 5: C.FMT_MONEY, 6: C.FMT_MONEY, 7: C.FMT_MONEY, 8: C.FMT_1},
         "widths": [24, 10, 12, 12, 10, 12, 12, 10]},
        {"name": "05-口径说明", "headers": ["项目", "说明"], "rows": [
            ["数据来源", os.path.basename(args.input)],
            ["立项门槛", f"总分 ≥ {args.min_score:g} 且 广告前利润>0 且 目标单件利润>0"],
            ["目标 ACOS", "输入优先；否则 盈亏平衡 ACOS × 70%"],
            ["自动化程度", "上传分析：只输出建议，不下采购单"],
        ] + [["数据提示", w] for w in warnings], "widths": [16, 60]},
    ]

    md = ["# 产品立项评估", "",
          f"**一句话结论**：共评估 {len(cands)} 个候选；立项 {len(summary['go'])} 个、观察 {len(summary['observe'])} 个、放弃 {len(summary['drop'])} 个。"
          f"最高分：**{cands[0]['candidate']}**（{cands[0]['total_score']}，{cands[0]['decision']}）。", "",
          "## 立项决策表", ""]
    md += C.md_table(["候选", "总分", "决策", "目标单件利润", "盈亏平衡ACOS", "目标ACOS", "首批投入", "回本月数"],
                     [[c["candidate"], c["total_score"], c["decision"], C.fmt_money(c["target_profit"]),
                       C.fmt_pct(c["break_even_acos"]), C.fmt_pct(c["target_acos"]),
                       C.fmt_money(c["investment"]), c["payback_months"] if c["payback_months"] is not None else "—"] for c in cands],
                     ["l", "r", "l", "r", "r", "r", "r", "r"])
    md += ["", "## 五维评分", ""]
    md += C.md_table(["候选", "市场", "竞争", "利润", "运营", "风险"],
                     [[c["candidate"], c["market_score"], c["competition_score"], c["profit_score"],
                       c["operations_score"], c["risk_score"]] for c in cands],
                     ["l", "r", "r", "r", "r", "r"])
    if warnings:
        md += ["", "## 数据提示", ""] + [f"- {w}" for w in warnings]
    md += ["", "> 立项仅代表当前数据下建议；采购前请复核成本、认证与专利风险，并由老板拍板首批金额。"]

    C.write_outputs(args.outdir, "product_assessment", sheets, payload, md, title="产品立项评估")
    print(f"Assessment: {len(cands)} candidates; go={summary['go']} observe={summary['observe']} drop={summary['drop']}")
    print("Wrote:", os.path.join(args.outdir, "product_assessment.xlsx"), "| product_assessment.md | product_assessment.json")


if __name__ == "__main__":
    main()
