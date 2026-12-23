# 客诉退货分析 · SOP

## 1. 目的

定位“为什么退、退了多少钱、哪个 SKU 退货率高、买家原话是什么、怎么回复、怎么改”。

## 2. 输入字段

退货表 `--input`：

| 字段 | 必填 | 说明 |
|---|---|---|
| order_id | 建议 | 订单号 |
| sku / asin | 是其一 | 产品 |
| return_date | 建议 | 退货日期 |
| quantity | 否 | 退货件数（默认 1） |
| refund_amount | 否 | 退款金额 |
| reason | 是 | 退货原因（英文/中文均可） |
| condition | 否 | new / unsellable / defective |
| buyer_comment | 否 | 买家评论/退货备注 |

销量表 `--sales`：`sku`/`asin`、`units_sold`。
客诉表 `--complaints`：`sku`、`comment`/`text`。

## 3. 根因分类（关键词匹配）

| 根因 | 关键词 |
|---|---|
| 质量/做工 | quality, defect, broke, broken, tear, ripped, thin, cheap, 质量, 破, 薄 |
| 尺码不符 | too short, too long, size, smaller, larger, 尺寸, 太短, 太长 |
| 描述不符 | not as described, different, description, picture, 描述不符 |
| 损坏/瑕疵 | damaged, dirty, stain, scratch, missing part, 破损, 脏 |
| 物流/包装 | late, shipping, package, 物流, 包装破损 |
| 不喜欢/无需 | no longer needed, changed mind, don't like, 不喜欢, 不需要 |
| 发错/漏发 | wrong item, missing, not received, 发错, 漏发 |
| 其他 | — |

## 4. 公式

```
退货件数 = Σ quantity
退款总额 = Σ refund_amount
总损失 = 退款总额 + 退货件数 × return_shipping（默认 5/件）
原因占比 = 该原因退款金额 ÷ 退款总额
累计占比（帕累托）
SKU 退货率 = SKU 退货件数 ÷ SKU 销量
```

## 5. 客诉主题关键词

leak/leaks/water（漏水），mold/mildew（发霉），short/length/size（太短/尺寸），color/faded（颜色），hook/hooks/rings（挂钩），rip/torn（破），smell/odor（异味），damaged/broken（破损），missing（少件），wrong（错发），quality/thin/cheap（质量/薄），return/refund（退货）。

## 6. 回复话术模板（站内信合规：不索评、不站外引流、14 天内回复）

- 质量/损坏：道歉 + 立即补发/退款 + 收集批次信息 + 反馈质检。
- 尺码/描述不符：道歉 + 解释尺寸/确认需求 + 提供退换 + 列出正确尺寸图。
- 物流/包装：道歉 + 查询物流 + 重发/退款 + 改进包装。
- 喜好/无需：感谢 + 告知退货政策 + 欢迎反馈。

## 7. 常见坑

- 退货原因字段是买家自由文本：需映射到统一根因，避免几十个原因碎片化。
- 退款金额为 0 的退货（换货）也要计件数。
- 回复模板只是草稿：具体订单需核对后个性化发送。
